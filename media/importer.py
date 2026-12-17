"""Probe media files and register them in a project."""

import json
import subprocess
from fractions import Fraction
from pathlib import Path
from typing import Any

from domain.media_asset import MediaAsset
from domain.project import Project


class MediaImportError(ValueError):
    """Raised when a media file cannot be inspected or imported."""


class MediaImporter:
    """Use FFprobe to build project media records without blocking domain code."""

    def __init__(self, ffprobe_path: str | Path | None = None) -> None:
        self.ffprobe_path = (
            Path(ffprobe_path)
            if ffprobe_path is not None
            else Path(__file__).resolve().parent.parent
            / "vendor"
            / "ffmpeg"
            / "ffprobe.exe"
        )

    def import_media(self, file_path: str | Path, project: Project) -> MediaAsset:
        """Probe a file, apply its sidecar clock offset once, and register it."""

        if not isinstance(project, Project):
            raise TypeError("project must be a Project instance")

        path = Path(file_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Media file was not found: {path}")

        existing = self._find_registered_asset(path, project)

        if existing is not None:
            return existing

        asset = self.probe_media(path)
        project.add_media_asset(asset)
        return asset

    def probe_media(self, file_path: str | Path) -> MediaAsset:
        """Read media metadata without registering it with a project."""
        path = Path(file_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Media file was not found: {path}")
        asset = self._make_asset(path, self._probe(path))
        asset.sync_offset_seconds = self._read_sync_offset(path)
        asset.sync_offset_applied = True
        return asset

    def _probe(self, path: Path) -> dict[str, Any]:

        if not self.ffprobe_path.is_file():
            raise FileNotFoundError(f"FFprobe was not found: {self.ffprobe_path}")

        command = [
            str(self.ffprobe_path),
            "-v",
            "error",
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            str(path),
        ]
        try:

            result = subprocess.run(

                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=30,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,

            )

        except (OSError, subprocess.TimeoutExpired) as error:

            raise MediaImportError(f"Could not probe media file: {error}") from error

        if result.returncode != 0:

            message = result.stderr.strip() or "FFprobe could not read the file."
            raise MediaImportError(message)

        try:

            data = json.loads(result.stdout)

        except json.JSONDecodeError as error:

            raise MediaImportError("FFprobe returned invalid JSON.") from error


        if not isinstance(data, dict) or not isinstance(data.get("streams"), list):

            raise MediaImportError("FFprobe returned incomplete stream data.")
        return data



    @staticmethod
    def _make_asset(path: Path, probe: dict[str, Any]) -> MediaAsset:

        streams = probe["streams"]

        video = next(
            (stream for stream in streams if stream.get("codec_type") == "video"),
            None,
        )

        audio = next(
            (stream for stream in streams if stream.get("codec_type") == "audio"),
            None,
        )


        if video is None and audio is None:
            raise MediaImportError("The file has no audio or video streams.")

        format_data = probe.get("format") or {}

        duration_value = format_data.get("duration")

        if duration_value is None:

            stream_durations = [
                _positive_float(stream.get("duration")) for stream in streams
            ]

            durations = [value for value in stream_durations if value is not None]
            duration = max(durations, default=None)

        else:

            duration = _positive_float(duration_value)


        if duration is None:
            raise MediaImportError("FFprobe did not report a valid media duration.")

        frame_rate = None

        if video is not None:

            frame_rate = _parse_frame_rate(
                video.get("avg_frame_rate") or video.get("r_frame_rate")
            )

        return MediaAsset(

            name=path.stem,
            source_path=str(path),
            duration=duration,

            width=_positive_int(video.get("width")) if video else None,
            height=_positive_int(video.get("height")) if video else None,

            frame_rate=frame_rate,

            video_codec=_optional_text(video.get("codec_name")) if video else None,
            audio_codec=_optional_text(audio.get("codec_name")) if audio else None,

            audio_channels=_positive_int(audio.get("channels")) if audio else None,

            audio_sample_rate=(
                _positive_int(audio.get("sample_rate")) if audio else None

            ),

        )

    @staticmethod
    def _find_registered_asset(path: Path, project: Project) -> MediaAsset | None:

        normalized_path = _normalized_path(path)

        return next(
            (
                asset
                for asset in project.media_assets
                if _normalized_path(Path(asset.source_path)) == normalized_path
            ),

            None,

        )

    @staticmethod
    def _read_sync_offset(path: Path) -> float:

        # StudioCast's final.mp4 has already been composed on the shared clock.
        if path.name.casefold() == "final.mp4":
            return 0.0

        sidecar = path.parent / "session.json"

        if not sidecar.is_file():
            return 0.0
        
        try:
            data = json.loads(sidecar.read_text(encoding="utf-8"))

        except (OSError, json.JSONDecodeError) as error:

            raise MediaImportError(f"Could not read sync sidecar: {error}") from error

        offsets = data.get("sync_offsets", {}) if isinstance(data, dict) else {}

        if not isinstance(offsets, dict):

            raise MediaImportError("session.json sync_offsets must be an object.")
        value = offsets.get(path.name)

        if value is None:
            return 0.0
        
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise MediaImportError("The media sync offset must be numeric.")
        
        if value != value or value in (float("inf"), float("-inf")):
            raise MediaImportError("The media sync offset must be finite.")
        
        return float(value)


def _positive_float(value: object) -> float | None:

    try:
        number = float(value)  # type: ignore[arg-type]

    except (TypeError, ValueError):

        return None
    
    return number if number > 0 and number < float("inf") else None


def _positive_int(value: object) -> int | None:

    try:
        number = int(value)  # type: ignore[arg-type]

    except (TypeError, ValueError):

        return None
    
    return number if number > 0 else None


def _parse_frame_rate(value: object) -> float | None:

    if not isinstance(value, str) or not value:
        return None
    
    try:
        rate = float(Fraction(value))

    except (ValueError, ZeroDivisionError):
        return None
    
    return rate if rate > 0 and rate < float("inf") else None


def _optional_text(value: object) -> str | None:

    if isinstance(value, str) and value.strip():
        return value
    
    return None


def _normalized_path(path: Path) -> str:
    
    return str(path.expanduser().resolve()).casefold()
