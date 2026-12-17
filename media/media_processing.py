"""Generate proxy videos, waveform peaks, and filmstrip images with FFmpeg."""

import json
import subprocess
import tempfile
from pathlib import Path
from struct import iter_unpack
from typing import Callable

from domain.media_asset import MediaAsset
from media.background_jobs import JobCancelled, MediaJob, MediaJobType


class MediaProcessingError(RuntimeError):
    """Raised when FFmpeg cannot produce a derived media file."""


class MediaProcessingService:

    def __init__(self, ffmpeg_path: str | Path | None = None) -> None:

        self.ffmpeg_path = (

            Path(ffmpeg_path)
            if ffmpeg_path is not None

            else Path(__file__).resolve().parent.parent
            / "vendor"
            / "ffmpeg"
            / "ffmpeg.exe"
        )

    def output_path_for(
            
        self,
        media_asset: MediaAsset,
        job_type: MediaJobType,
    ) -> Path:
        source_path = Path(media_asset.source_path)
        cache_dir = source_path.parent / ".studiocast" / "cache"
        suffix = source_path.stem
        if job_type is MediaJobType.PROXY:

            return cache_dir / "proxies" / f"{suffix}.proxy.mp4"
        
        if job_type is MediaJobType.WAVEFORM:
            
            return cache_dir / "waveforms" / f"{suffix}.waveform.json"
        return cache_dir / "filmstrips" / suffix

    def process(
            
        self,
        job: MediaJob,
        report_progress: Callable[[int], None],
        set_process: Callable[[subprocess.Popen[str] | None], None],
    ) -> Path:
        
        if not self.ffmpeg_path.is_file():
            raise FileNotFoundError(f"FFmpeg was not found: {self.ffmpeg_path}")

        job.output_path.parent.mkdir(parents=True, exist_ok=True)

        if job.job_type is MediaJobType.PROXY:

            return self._make_proxy(job, report_progress, set_process)
        
        if job.job_type is MediaJobType.WAVEFORM:
            return self._make_waveform(job, report_progress, set_process)
        
        if job.job_type is MediaJobType.FILMSTRIP:
            return self._make_filmstrip(job, report_progress, set_process)
        
        raise ValueError(f"Unsupported media job type: {job.job_type}")
    

    def _make_proxy(
            
        self,
        job: MediaJob,
        report_progress: Callable[[int], None],
        set_process: Callable[[subprocess.Popen[str] | None], None],
    ) -> Path:
        
        asset = job.media_asset

        if asset.width is None or asset.height is None:
            raise MediaProcessingError("A video stream is required for a proxy.")
        
        temporary_path = _temporary_file_path(job.output_path)
        try:
            command = self._proxy_command(job, temporary_path, "h264_qsv")
            try:
                self._run_ffmpeg(job, command, report_progress, set_process)
            except MediaProcessingError:
                if job._cancel_event.is_set():
                    raise
                temporary_path.unlink(missing_ok=True)
                command = self._proxy_command(job, temporary_path, "libx264")
                self._run_ffmpeg(job, command, report_progress, set_process)

            temporary_path.replace(job.output_path)

        except Exception:
            temporary_path.unlink(missing_ok=True)

            raise
        return job.output_path

    def _proxy_command(
        self,
        job: MediaJob,
        temporary_path: Path,
        video_encoder: str,
    ) -> list[str]:
        command = self._base_command(job.media_asset, job.output_path)
        command.extend(
            [
                "-map", "0:v:0",
                "-map", "0:a?",
                "-vf", "scale='min(960,iw)':-2:flags=fast_bilinear",
                "-c:v", video_encoder,
            ]
        )
        if video_encoder == "h264_qsv":
            command.extend(["-b:v", "1500k"])
        else:
            command.extend(["-preset", "ultrafast", "-crf", "30"])
        command.extend(
            ["-c:a", "copy", "-movflags", "+faststart", str(temporary_path)]
        )
        return command

    def _make_waveform(
            
        self,
        job: MediaJob,
        report_progress: Callable[[int], None],
        set_process: Callable[[subprocess.Popen[str] | None], None],

    ) -> Path:
        if job.media_asset.audio_codec is None:
            raise MediaProcessingError("An audio stream is required for a waveform.")

        with tempfile.NamedTemporaryFile(
            prefix="studiocast_wave_", suffix=".f32le", delete=False

        ) as temporary_file:
            raw_path = Path(temporary_file.name)

        command = self._base_command(job.media_asset, job.output_path)
        command.extend(
            
            [
                "-map",
                "0:a:0",
                "-vn",
                "-ac",
                "1",
                "-ar",
                "8000",
                "-f",
                "f32le",
                str(raw_path),
            ]
        )
        try:
            self._run_ffmpeg(
                job,
                command,
                lambda value: report_progress(int(value * 0.8)),
                set_process,
            )
            peaks = self._read_waveform_peaks(
                raw_path,
                job,
                report_progress,
            )
            output_data = {
                "sample_rate": 8000,
                "bucket_size": 1024,
                "duration_seconds": job.media_asset.duration,
                "peaks": peaks,
            }
            temporary_json = _temporary_file_path(job.output_path)
            temporary_json.write_text(
                json.dumps(output_data, separators=(",", ":")),
                encoding="utf-8",
            )
            temporary_json.replace(job.output_path)
        except Exception:
            _temporary_file_path(job.output_path).unlink(missing_ok=True)
            raise
        finally:
            raw_path.unlink(missing_ok=True)
        return job.output_path

    def _make_filmstrip(
        self,
        job: MediaJob,
        report_progress: Callable[[int], None],
        set_process: Callable[[subprocess.Popen[str] | None], None],
    ) -> Path:
        asset = job.media_asset
        if asset.width is None or asset.height is None:
            raise MediaProcessingError("A video stream is required for a filmstrip.")

        temporary_dir = _temporary_dir_path(job.output_path)
        temporary_dir.mkdir(parents=True, exist_ok=True)
        frame_pattern = temporary_dir / "frame_%05d.jpg"
        command = self._base_command(asset, job.output_path)
        command.extend(
            [
                "-vf",
                "fps=1/10,scale=160:-2:flags=fast_bilinear,format=yuvj420p",
                "-q:v",
                "3",
                str(frame_pattern),
            ]
        )
        try:
            self._run_ffmpeg(job, command, report_progress, set_process)
            if job.output_path.exists():
                for existing_file in job.output_path.glob("frame_*.jpg"):
                    existing_file.unlink()
                job.output_path.rmdir()
            temporary_dir.replace(job.output_path)
        except Exception:
            for frame in temporary_dir.glob("frame_*.jpg"):
                frame.unlink(missing_ok=True)
            temporary_dir.rmdir()
            raise
        return job.output_path

    def _base_command(self, asset: MediaAsset, output_path: Path) -> list[str]:
        return [
            str(self.ffmpeg_path),
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostats",
            "-progress",
            "pipe:1",
            "-i",
            asset.source_path,
        ]

    def _run_ffmpeg(
        self,
        job: MediaJob,
        command: list[str],
        report_progress: Callable[[int], None],
        set_process: Callable[[subprocess.Popen[str] | None], None],
    ) -> None:
        if job._cancel_event.is_set():
            raise JobCancelled("Media processing was cancelled")
        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as error:
            raise MediaProcessingError(f"Could not start FFmpeg: {error}") from error

        set_process(process)
        last_seconds = 0.0
        try:
            if process.stdout is not None:
                for line in process.stdout:
                    if job._cancel_event.is_set():
                        process.terminate()
                        break
                    key, separator, value = line.strip().partition("=")
                    if separator and key in ("out_time_us", "out_time_ms"):
                        try:
                            last_seconds = max(last_seconds, float(value) / 1_000_000)
                        except ValueError:
                            continue
                        duration = max(job.media_asset.duration, 0.001)
                        percentage = int(min(99, last_seconds / duration * 100))
                        report_progress(percentage)

            try:
                return_code = process.wait(timeout=3 if job._cancel_event.is_set() else None)
            except subprocess.TimeoutExpired:
                process.kill()
                return_code = process.wait()
            error_output = process.stderr.read() if process.stderr is not None else ""
        finally:
            set_process(None)

        if job._cancel_event.is_set():
            raise JobCancelled("Media processing was cancelled")
        if return_code != 0:
            message = error_output.strip() or "FFmpeg could not process the media."
            raise MediaProcessingError(message)
        report_progress(100)

    @staticmethod
    def _read_waveform_peaks(
        raw_path: Path,
        job: MediaJob,
        report_progress: Callable[[int], None],
    ) -> list[float]:
        bucket_size = 1024
        peaks: list[float] = []
        pending_samples: list[float] = []
        processed_bytes = 0
        expected_bytes = max(1.0, job.media_asset.duration * 8000 * 4)

        with raw_path.open("rb") as raw_file:
            while True:
                chunk = raw_file.read(4096)
                if not chunk:
                    break
                if job._cancel_event.is_set():
                    raise JobCancelled("Media processing was cancelled")
                processed_bytes += len(chunk)
                usable_length = len(chunk) - (len(chunk) % 4)
                samples = [
                    abs(sample[0])
                    for sample in iter_unpack("<f", chunk[:usable_length])
                ]
                pending_samples.extend(samples)
                while len(pending_samples) >= bucket_size:
                    bucket = pending_samples[:bucket_size]
                    del pending_samples[:bucket_size]
                    peaks.append(max(bucket, default=0.0))
                percentage = 80 + int(min(19, processed_bytes / expected_bytes * 19))
                report_progress(percentage)

        if pending_samples:
            peaks.append(max(pending_samples))
        return peaks


def _temporary_file_path(output_path: Path) -> Path:
    return output_path.with_name(f"{output_path.stem}.tmp{output_path.suffix}")


def _temporary_dir_path(output_path: Path) -> Path:
    return output_path.with_name(f"{output_path.name}.tmp")
