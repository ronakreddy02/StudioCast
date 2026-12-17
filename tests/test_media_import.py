import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from domain.project import Project
from media.ffmpeg import FFmpegWrapper
from media.importer import MediaImportError, MediaImporter


def make_probe_result(streams=None, duration="12.5"):
    
    return SimpleNamespace(
        returncode=0,
        stdout=json.dumps(
            {
                "format": {"duration": duration},
                "streams": streams
                if streams is not None
                else [
                    {
                        "codec_type": "video",
                        "codec_name": "h264",
                        "width": 1920,
                        "height": 1080,
                        "avg_frame_rate": "30000/1001",
                    },
                    {
                        "codec_type": "audio",
                        "codec_name": "aac",
                        "channels": 2,
                        "sample_rate": "48000",
                    },
                ],
            }
        ),
        stderr="",
    )


def make_importer(tmp_path):
    ffprobe = tmp_path / "ffprobe.exe"
    ffprobe.touch()
    return MediaImporter(ffprobe)


# 1. Probe streams and add a media record to the project
def test_import_media_registers_stream_metadata(tmp_path, monkeypatch):
    media_file = tmp_path / "lesson.mp4"
    media_file.touch()
    monkeypatch.setattr(
        "media.importer.subprocess.run",
        lambda *args, **kwargs: make_probe_result(),
    )
    project = Project("Demo")

    asset = make_importer(tmp_path).import_media(media_file, project)

    assert project.media_assets == [asset]
    assert asset.duration == 12.5
    assert (asset.width, asset.height) == (1920, 1080)
    assert asset.frame_rate == pytest.approx(29.97002997)
    assert asset.video_codec == "h264"
    assert asset.audio_codec == "aac"
    assert asset.audio_channels == 2
    assert asset.audio_sample_rate == 48000
    assert asset.sync_offset_applied is True


def test_probe_media_returns_asset_without_project_registration(tmp_path, monkeypatch):
    media_file = tmp_path / "new_take.mp4"
    media_file.touch()
    monkeypatch.setattr(
        "media.importer.subprocess.run",
        lambda *args, **kwargs: make_probe_result(),
    )

    asset = make_importer(tmp_path).probe_media(media_file)

    assert asset.source_path == str(media_file.resolve())
    assert asset.sync_offset_applied is True


# 2. Apply a recording sidecar offset when it is present
def test_import_media_applies_sidecar_offset_once(tmp_path, monkeypatch):
    media_file = tmp_path / "webcam.mkv"
    media_file.touch()
    (tmp_path / "session.json").write_text(
        json.dumps({"sync_offsets": {"webcam.mkv": 1.25}}), encoding="utf-8"
    )
    probe_calls = []

    def probe(*args, **kwargs):
        probe_calls.append(args)
        return make_probe_result()

    monkeypatch.setattr("media.importer.subprocess.run", probe)
    project = Project("Demo")
    importer = make_importer(tmp_path)

    first = importer.import_media(media_file, project)
    second = importer.import_media(media_file, project)

    assert first is second
    assert first.sync_offset_seconds == 1.25
    assert first.sync_offset_applied is True
    assert len(probe_calls) == 1
    assert len(project.media_assets) == 1


# 3. Do not shift a final video that is already synchronized
def test_import_final_mp4_does_not_apply_a_second_offset(tmp_path, monkeypatch):
    media_file = tmp_path / "final.mp4"
    media_file.touch()
    (tmp_path / "session.json").write_text(
        json.dumps({"sync_offsets": {"final.mp4": 8.0}}), encoding="utf-8"
    )
    monkeypatch.setattr(
        "media.importer.subprocess.run",
        lambda *args, **kwargs: make_probe_result(),
    )

    asset = make_importer(tmp_path).import_media(media_file, Project("Demo"))

    assert asset.sync_offset_seconds == 0.0
    assert asset.sync_offset_applied is True


# 4. Read the normal recorder sidecar without inventing source offsets
def test_import_recorder_sidecar_without_offsets_uses_shared_zero_clock(
    tmp_path, monkeypatch
):
    media_file = tmp_path / "screen_002.mkv"
    media_file.touch()
    (tmp_path / "session.json").write_text(
        json.dumps(
            {
                "start_time": "2026-12-14T10:00:00",
                "duration": 12.5,
                "enabled_sources": ["screen"],
                "segments": [],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "media.importer.subprocess.run",
        lambda *args, **kwargs: make_probe_result(),
    )

    asset = make_importer(tmp_path).import_media(media_file, Project("Demo"))

    assert asset.sync_offset_seconds == 0.0
    assert asset.sync_offset_applied is True


# 5. Write source starts onto the recorder's active timeline
def test_recorder_sidecar_offsets_include_paused_time_once(monkeypatch):
    wrapper = FFmpegWrapper()
    start = datetime(2026, 1, 1)
    wrapper.session_end_time = start + timedelta(seconds=30)
    wrapper.segments = [
        {
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(seconds=10)).isoformat(),
        },
        {
            "start_time": (start + timedelta(seconds=20)).isoformat(),
            "end_time": (start + timedelta(seconds=30)).isoformat(),
        },
    ]
    wrapper.segment_files = {
        "screen": ["screen.mkv", "screen_001.mkv"],
        "webcam": ["webcam.mkv", "webcam_001.mkv"],
        "microphone": [],
        "system_audio": [],
    }
    source_starts = {
        "screen.mkv": start.timestamp() + 1.0,
        "webcam.mkv": start.timestamp(),
        "screen_001.mkv": start.timestamp() + 23.0,
        "webcam_001.mkv": start.timestamp() + 21.0,
    }
    monkeypatch.setattr(
        wrapper,
        "get_file_creation_time",
        lambda path: source_starts[path],
    )

    offsets = wrapper.get_session_sync_offsets()

    assert offsets == {
        "screen.mkv": 1.0,
        "webcam.mkv": 0.0,
        "screen_001.mkv": 13.0,
        "webcam_001.mkv": 11.0,
    }


# 6. Reject files that do not contain audio or video streams
def test_import_rejects_file_without_media_streams(tmp_path, monkeypatch):
    media_file = tmp_path / "empty.mkv"
    media_file.touch()
    monkeypatch.setattr(
        "media.importer.subprocess.run",
        lambda *args, **kwargs: make_probe_result(streams=[]),
    )

    with pytest.raises(MediaImportError, match="no audio or video"):
        make_importer(tmp_path).import_media(media_file, Project("Demo"))


# 7. Report a missing media path clearly
def test_import_reports_missing_file(tmp_path):
    importer = make_importer(tmp_path)

    with pytest.raises(FileNotFoundError, match="Media file was not found"):
        importer.import_media(tmp_path / "missing.mp4", Project("Demo"))


# 8. Reject invalid probe output
def test_import_rejects_invalid_probe_json(tmp_path, monkeypatch):
    media_file = tmp_path / "broken.mp4"
    media_file.touch()
    monkeypatch.setattr(
        "media.importer.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout="not json", stderr=""
        ),
    )

    with pytest.raises(MediaImportError, match="invalid JSON"):
        make_importer(tmp_path).import_media(media_file, Project("Demo"))
