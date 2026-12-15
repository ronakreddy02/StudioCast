"""Save and load StudioCast project files."""

import json
from datetime import datetime
from pathlib import Path
from uuid import UUID

from domain.clip import Clip
from domain.effect import Effect, EffectType
from domain.marker import Marker
from domain.media_asset import MediaAsset
from domain.project import Project
from domain.timeline import Timeline
from domain.track import Track


SCHEMA_VERSION = 2
SUPPORTED_SCHEMA_VERSIONS = {1, SCHEMA_VERSION}


class ProjectFileError(ValueError):
    """Raised when a StudioCast project file cannot be read or built."""


def save_project(project: Project, file_path: str | Path) -> None:
    """Save a project as a versioned JSON .scproj file."""

    if not isinstance(project, Project):
        raise TypeError("project must be a Project instance")

    path = Path(file_path)
    _check_project_extension(path)
    temporary_path = path.with_name(path.name + ".tmp")
    project_data = _project_to_data(project)

    try:
        project_text = json.dumps(
            project_data,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        temporary_path.write_text(project_text, encoding="utf-8")
        temporary_path.replace(path)

    except (OSError, TypeError, ValueError) as error:

        temporary_path.unlink(missing_ok=True)
        raise ProjectFileError(f"Could not save project: {error}") from error


def load_project(file_path: str | Path) -> Project:
    """Load a project file and rebuild its domain objects."""
    
    path = Path(file_path)
    _check_project_extension(path)

    try:
        project_text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise ProjectFileError(f"Could not read project file: {error}") from error

    try:
        project_data = json.loads(project_text)
    except json.JSONDecodeError as error:
        raise ProjectFileError("Project file contains invalid JSON") from error

    if not isinstance(project_data, dict):
        raise ProjectFileError("Project file must contain a JSON object")

    schema_version = project_data.get("schema_version")
    if (
        isinstance(schema_version, bool)
        or not isinstance(schema_version, int)
        or schema_version not in SUPPORTED_SCHEMA_VERSIONS
    ):
        raise ProjectFileError(
            f"Unsupported project schema version: {schema_version}"
        )

    if "project" not in project_data:
        raise ProjectFileError("Project file is missing project data")

    try:
        return _project_from_data(project_data["project"])
    except ProjectFileError:
        raise
    except (KeyError, TypeError, ValueError) as error:
        raise ProjectFileError(f"Invalid project data: {error}") from error


def _check_project_extension(path: Path) -> None:
    if path.suffix.lower() != ".scproj":
        raise ProjectFileError("Project files must use the .scproj extension")


def _project_to_data(project: Project) -> dict:
    assets = {asset.id: asset for asset in project.media_assets}
    return {
        "schema_version": SCHEMA_VERSION,
        "project": {
            "id": str(project.id),
            "name": project.name,
            "created_at": project.created_at.isoformat(),
            "modified_at": project.modified_at.isoformat(),
            "media_assets": [
                {
                    "id": str(asset.id),
                    "name": asset.name,
                    "source_path": asset.source_path,
                    "duration": asset.duration,
                    "width": asset.width,
                    "height": asset.height,
                    "frame_rate": asset.frame_rate,
                    "video_codec": asset.video_codec,
                    "audio_codec": asset.audio_codec,
                    "audio_channels": asset.audio_channels,
                    "audio_sample_rate": asset.audio_sample_rate,
                    "sync_offset_seconds": asset.sync_offset_seconds,
                    "sync_offset_applied": asset.sync_offset_applied,
                }
                for asset in project.media_assets
            ],
            "timeline": _timeline_to_data(project.timeline, assets),
        },
    }


def _timeline_to_data(timeline: Timeline, assets: dict[UUID, MediaAsset]) -> dict:
    tracks = []
    for track in timeline.tracks:
        clips = []
        for clip in track.clips:
            if clip.media_asset.id not in assets:
                raise ProjectFileError(
                    f"Clip references an asset outside the project: {clip.media_asset.id}"
                )
            clips.append(
                {
                    "id": str(clip.id),
                    "media_asset_id": str(clip.media_asset.id),
                    "timeline_position": clip.timeline_position,
                    "source_in": clip.source_in,
                    "source_out": clip.source_out,
                    "effects": [
                        {
                            "id": str(effect.id),
                            "effect_type": effect.effect_type.value,
                            "parameters": dict(effect.parameters),
                            "enabled": effect.enabled,
                        }
                        for effect in clip.effects
                    ],
                }
            )
        tracks.append({"id": str(track.id), "name": track.name, "clips": clips})

    return {
        "id": str(timeline.id),
        "tracks": tracks,
        "markers": [
            {
                "id": str(marker.id),
                "name": marker.name,
                "position": marker.position,
                "color": marker.color,
                "description": marker.description,
            }
            for marker in timeline.markers
        ],
    }


def _project_from_data(data: dict) -> Project:
    project_data = _require_object(data, "project", {"id", "name", "created_at", "modified_at", "media_assets", "timeline"})
    project_id = _read_uuid(project_data["id"], "project ID")
    created_at = _read_datetime(project_data["created_at"], "created_at")
    modified_at = _read_datetime(project_data["modified_at"], "modified_at")

    project = Project(
        name=project_data["name"],
        created_at=created_at,
        id=project_id,
    )

    media_assets = _read_list(project_data["media_assets"], "media_assets")
    assets_by_id: dict[UUID, MediaAsset] = {}
    for item in media_assets:
        item = _require_object(item, "media asset", {"id", "name", "source_path", "duration"})
        asset = MediaAsset(
            name=item["name"],
            source_path=item["source_path"],
            duration=item["duration"],
            id=_read_uuid(item["id"], "media asset ID"),
            width=item.get("width"),
            height=item.get("height"),
            frame_rate=item.get("frame_rate"),
            video_codec=item.get("video_codec"),
            audio_codec=item.get("audio_codec"),
            audio_channels=item.get("audio_channels"),
            audio_sample_rate=item.get("audio_sample_rate"),
            sync_offset_seconds=item.get("sync_offset_seconds", 0.0),
            sync_offset_applied=item.get("sync_offset_applied", False),
        )
        project.add_media_asset(asset)
        assets_by_id[asset.id] = asset

    project.timeline = _timeline_from_data(project_data["timeline"], assets_by_id)
    project.modified_at = modified_at
    return project


def _timeline_from_data(data: object, assets: dict[UUID, MediaAsset]) -> Timeline:
    data = _require_object(data, "timeline", {"id", "tracks", "markers"})
    timeline = Timeline(id=_read_uuid(data["id"], "timeline ID"))

    for item in _read_list(data["tracks"], "tracks"):
        item = _require_object(item, "track", {"id", "name", "clips"})
        track = Track(
            name=item["name"],
            id=_read_uuid(item["id"], "track ID"),
        )
        for clip_data in _read_list(item["clips"], "clips"):
            clip_data = _require_object(
                clip_data,
                "clip",
                {"id", "media_asset_id", "timeline_position", "source_in", "source_out", "effects"},
            )
            asset_id = _read_uuid(clip_data["media_asset_id"], "clip media asset ID")
            if asset_id not in assets:
                raise ProjectFileError(f"Clip references missing media asset: {asset_id}")
            clip = Clip(
                media_asset=assets[asset_id],
                timeline_position=clip_data["timeline_position"],
                source_in=clip_data["source_in"],
                source_out=clip_data["source_out"],
                id=_read_uuid(clip_data["id"], "clip ID"),
            )
            for effect_data in _read_list(clip_data["effects"], "clip effects"):
                effect_data = _require_object(
                    effect_data,
                    "effect",
                    {"id", "effect_type", "parameters", "enabled"},
                )
                clip.add_effect(
                    Effect(
                        effect_type=EffectType(effect_data["effect_type"]),
                        parameters=effect_data["parameters"],
                        enabled=effect_data["enabled"],
                        id=_read_uuid(effect_data["id"], "effect ID"),
                    )
                )
            track.add_clip(clip)
        timeline.add_track(track)

    for item in _read_list(data["markers"], "markers"):
        item = _require_object(
            item,
            "marker",
            {"id", "name", "position", "color", "description"},
        )
        timeline.add_marker(
            Marker(
                name=item["name"],
                position=item["position"],
                color=item["color"],
                description=item["description"],
                id=_read_uuid(item["id"], "marker ID"),
            )
        )

    return timeline


def _require_object(value: object, name: str, fields: set[str]) -> dict:
    if not isinstance(value, dict):
        raise ProjectFileError(f"{name} must be a JSON object")
    missing_fields = fields - value.keys()
    if missing_fields:
        missing = ", ".join(sorted(missing_fields))
        raise ProjectFileError(f"{name} is missing required fields: {missing}")
    return value


def _read_list(value: object, name: str) -> list:
    if not isinstance(value, list):
        raise ProjectFileError(f"{name} must be a JSON array")
    return value


def _read_uuid(value: object, name: str) -> UUID:
    if not isinstance(value, str):
        raise ProjectFileError(f"{name} must be a UUID string")
    try:
        return UUID(value)
    except ValueError as error:
        raise ProjectFileError(f"Invalid {name}: {value}") from error


def _read_datetime(value: object, name: str) -> datetime:
    if not isinstance(value, str):
        raise ProjectFileError(f"{name} must be an ISO datetime string")
    try:
        return datetime.fromisoformat(value)
    except ValueError as error:
        raise ProjectFileError(f"Invalid {name}: {value}") from error
