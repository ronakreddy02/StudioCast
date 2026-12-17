import json
import struct
from io import StringIO
from pathlib import Path

import pytest

from domain.media_asset import MediaAsset
from media.background_jobs import MediaJob, MediaJobType
from media.media_processing import MediaProcessingService


class FakeFFmpegProcess:
    def __init__(self, command):
        self.stdout = StringIO(
            "out_time_us=500000\nprogress=continue\n"
            "out_time_us=1000000\nprogress=end\n"
        )
        self.stderr = StringIO("")
        self.returncode = 0

        output_path = Path(command[-1])
        if output_path.suffix == ".f32le":
            output_path.write_bytes(struct.pack("<3f", 0.1, 0.8, 0.3))
        elif "%05d" in str(output_path):
            frame_path = Path(str(output_path).replace("%05d", "00001"))
            frame_path.write_bytes(b"jpeg data")
        else:
            output_path.write_bytes(b"processed media")

    def wait(self, timeout=None):
        return 0

    def poll(self):
        return 0

    def terminate(self):
        self.returncode = 0

    def kill(self):
        self.returncode = -9


def make_asset(tmp_path):
    source = tmp_path / "lesson.mp4"
    source.touch()
    return MediaAsset(
        "Lesson",
        str(source),
        1.0,
        width=1920,
        height=1080,
        video_codec="h264",
        audio_codec="aac",
    )


def run_job(service, asset, job_type, output_path, monkeypatch):
    commands = []

    def start_process(command, **kwargs):
        commands.append(command)
        return FakeFFmpegProcess(command)

    monkeypatch.setattr("media.media_processing.subprocess.Popen", start_process)
    job = MediaJob(asset, job_type, output_path)
    progress = []
    result = service.process(job, progress.append, job._set_process)
    return result, commands[0], progress


# 1. Generate a proxy with a lower video resolution
def test_media_processor_creates_proxy(tmp_path, monkeypatch):
    ffmpeg_path = tmp_path / "ffmpeg.exe"
    ffmpeg_path.touch()
    service = MediaProcessingService(ffmpeg_path)
    output = tmp_path / "proxy.mp4"

    result, command, progress = run_job(
        service,
        make_asset(tmp_path),
        MediaJobType.PROXY,
        output,
        monkeypatch,
    )

    assert result == output
    assert output.read_bytes() == b"processed media"
    assert "h264_qsv" in command
    assert progress[-1] == 100


# 2. Store bounded waveform peaks in a small JSON sidecar
def test_media_processor_creates_waveform_peaks(tmp_path, monkeypatch):
    ffmpeg_path = tmp_path / "ffmpeg.exe"
    ffmpeg_path.touch()
    service = MediaProcessingService(ffmpeg_path)
    output = tmp_path / "waveform.json"

    result, command, progress = run_job(
        service,
        make_asset(tmp_path),
        MediaJobType.WAVEFORM,
        output,
        monkeypatch,
    )

    data = json.loads(output.read_text(encoding="utf-8"))
    assert result == output
    assert data["sample_rate"] == 8000
    assert data["bucket_size"] == 1024
    assert data["peaks"] == pytest.approx([0.8])
    assert "f32le" in command
    assert progress[-1] >= 80


# 3. Generate filmstrip JPEGs in the cache directory
def test_media_processor_creates_filmstrip_frames(tmp_path, monkeypatch):
    ffmpeg_path = tmp_path / "ffmpeg.exe"
    ffmpeg_path.touch()
    service = MediaProcessingService(ffmpeg_path)
    output = tmp_path / "frames"

    result, command, progress = run_job(
        service,
        make_asset(tmp_path),
        MediaJobType.FILMSTRIP,
        output,
        monkeypatch,
    )

    assert result == output
    assert (output / "frame_00001.jpg").read_bytes() == b"jpeg data"
    assert "fps=1/10,scale=160:-2:flags=fast_bilinear,format=yuvj420p" in command
    assert progress[-1] == 100
