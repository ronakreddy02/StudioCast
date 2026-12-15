import json
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from domain.clip import Clip
from domain.effect import Effect, EffectType
from domain.marker import Marker
from domain.media_asset import MediaAsset
from domain.project import Project
from domain.track import Track
from storage.project_store import ProjectFileError, load_project, save_project


def make_project() -> Project:

    project = Project(
        "Demo project",
        created_at=datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc),
    )

    asset = MediaAsset(
        "Lesson",
        "recordings/lesson.mp4",
        60.0,
        width=1920,
        height=1080,
        frame_rate=29.97,
        video_codec="h264",
        audio_codec="aac",
        audio_channels=2,
        audio_sample_rate=48000,
        sync_offset_seconds=0.125,
        sync_offset_applied=True,
    )

    project.add_media_asset(asset)

    track = Track("Video 1")
    first_clip = Clip(asset, 0.0, 0.0, 15.0)
    first_clip.add_effect(
        Effect(EffectType.BRIGHTNESS, {"amount": 12}, enabled=False)

    )

    track.add_clip(first_clip)
    track.add_clip(Clip(asset, 20.0, 15.0, 30.0))

    project.timeline.add_track(track)
    project.timeline.add_marker(Marker("Intro", 5.0, description="Start here"))
    project.timeline.add_marker(Marker("Break", 17.5, color="#aabbcc"))
    project.modified_at = datetime(
        2026, 12, 14, 10, 5, tzinfo=timezone.utc
    )

    return project


@pytest.fixture
def project_file(tmp_path):

    path = tmp_path / "demo.scproj"
    save_project(make_project(), path)
    return path


# 1. Save and reopen a complete project
def test_project_round_trip_preserves_project_data(project_file):

    original = make_project()
    round_trip_path = project_file.with_name("round_trip.scproj")
    save_project(original, round_trip_path)
    loaded = load_project(round_trip_path)

    assert loaded.name == original.name
    assert loaded.id == original.id
    assert loaded.created_at == original.created_at
    assert loaded.modified_at == original.modified_at
    assert len(loaded.media_assets) == 1
    assert loaded.media_assets[0].id == original.media_assets[0].id
    assert loaded.media_assets[0].source_path == original.media_assets[0].source_path

    loaded_asset = loaded.media_assets[0]
    assert loaded_asset.width == 1920
    assert loaded_asset.height == 1080
    assert loaded_asset.frame_rate == 29.97
    assert loaded_asset.video_codec == "h264"
    assert loaded_asset.audio_codec == "aac"
    assert loaded_asset.audio_channels == 2
    assert loaded_asset.audio_sample_rate == 48000
    assert loaded_asset.sync_offset_seconds == 0.125
    assert loaded_asset.sync_offset_applied is True
    loaded_track = loaded.timeline.tracks[0]

    first_clip, second_clip = loaded_track.clips
    assert first_clip.media_asset is loaded_asset
    assert second_clip.media_asset is loaded_asset
    assert first_clip.id == original.timeline.tracks[0].clips[0].id
    assert first_clip.timeline_position == 0.0
    assert first_clip.source_in == 0.0
    assert first_clip.source_out == 15.0
    assert first_clip.effects[0].effect_type is EffectType.BRIGHTNESS
    assert first_clip.effects[0].parameters == {"amount": 12}
    assert first_clip.effects[0].enabled is False

    assert [marker.name for marker in loaded.timeline.markers] == ["Intro", "Break"]

    assert [marker.id for marker in loaded.timeline.markers] == [

        marker.id for marker in original.timeline.markers
    ]

    assert loaded.timeline.id == original.timeline.id
    assert loaded_track.id == original.timeline.tracks[0].id


# 2. Reject a project file with an unsupported schema version
def test_load_rejects_unsupported_schema_version(project_file):

    data = json.loads(project_file.read_text(encoding="utf-8"))
    data["schema_version"] = 3
    project_file.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ProjectFileError, match="Unsupported project schema"):
        load_project(project_file)


# 3. Load an older project without imported media metadata
def test_load_accepts_schema_version_one(project_file):
    data = json.loads(project_file.read_text(encoding="utf-8"))
    data["schema_version"] = 1
    asset = data["project"]["media_assets"][0]
    for key in (
        "width", "height", "frame_rate", "video_codec", "audio_codec",
        "audio_channels", "audio_sample_rate", "sync_offset_seconds",
        "sync_offset_applied",
    ):
        asset.pop(key, None)
    project_file.write_text(json.dumps(data), encoding="utf-8")

    loaded = load_project(project_file)

    assert loaded.media_assets[0].width is None
    assert loaded.media_assets[0].sync_offset_seconds == 0.0
    assert loaded.media_assets[0].sync_offset_applied is False


# 3. Reject a project file with a missing required field
def test_load_rejects_missing_project_field(project_file):

    data = json.loads(project_file.read_text(encoding="utf-8"))
    del data["project"]["name"]
    project_file.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ProjectFileError, match="missing required fields"):
        load_project(project_file)


# 4. Reject an invalid project UUID
def test_load_rejects_invalid_uuid(project_file):

    data = json.loads(project_file.read_text(encoding="utf-8"))
    data["project"]["id"] = "not-a-uuid"
    project_file.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ProjectFileError, match="Invalid project ID"):
        load_project(project_file)


# 5. Reject a clip that references a missing media asset
def test_load_rejects_broken_media_asset_reference(project_file):

    data = json.loads(project_file.read_text(encoding="utf-8"))
    clip = data["project"]["timeline"]["tracks"][0]["clips"][0]
    clip["media_asset_id"] = str(uuid4())
    project_file.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ProjectFileError, match="missing media asset"):
        load_project(project_file)


# 6. Reject corrupted JSON
def test_load_rejects_corrupted_json(project_file):

    project_file.write_text("{broken", encoding="utf-8")

    with pytest.raises(ProjectFileError, match="invalid JSON"):
        load_project(project_file)


# 7. Reject a project with invalid clip timing
def test_load_rejects_invalid_clip_range(project_file):

    data = json.loads(project_file.read_text(encoding="utf-8"))
    clip = data["project"]["timeline"]["tracks"][0]["clips"][0]
    clip["source_out"] = 100.0
    project_file.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ProjectFileError, match="source out"):
        load_project(project_file)


# 8. Require the project file extension
def test_save_rejects_other_file_extension(tmp_path):
    
    with pytest.raises(ProjectFileError, match=".scproj"):
        save_project(make_project(), tmp_path / "demo.json")
