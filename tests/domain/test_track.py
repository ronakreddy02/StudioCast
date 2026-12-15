
import pytest

from domain.track import Track
from domain.clip import Clip
from domain.media_asset import MediaAsset


# Fixtures

@pytest.fixture
def media_asset():
    return MediaAsset(
        name="sample.mp4",
        source_path="videos/sample.mp4",
        duration=120.0
    )


@pytest.fixture
def clip(media_asset):
    return Clip(
        media_asset=media_asset,
        timeline_position=0.0,
        source_in=0.0,
        source_out=10.0
    )


@pytest.fixture
def track():
    return Track("Video 1")


# Track Name Validation Tests

# 1. Reject non-string name
def test_track_rejects_non_string_name():

    with pytest.raises(TypeError):
        Track(123)


# 2. Reject empty name
def test_track_rejects_empty_name():

    with pytest.raises(ValueError):
        Track("")


# 3. Reject whitespace name
def test_track_rejects_whitespace_name():

    with pytest.raises(ValueError):
        Track("   ")


# Add Clip Tests

# 4. Add a clip to the track
def test_add_clip(track, clip):

    track.add_clip(clip)

    assert len(track.clips) == 1
    assert track.clips[0] is clip


# 5. Reject an invalid clip
def test_add_invalid_clip(track):

    with pytest.raises(TypeError):
        track.add_clip("sample.mp4")


# 6. Reject a duplicate clip ID
def test_add_duplicate_clip(track, clip):

    track.add_clip(clip)

    duplicate = Clip(
        media_asset=clip.media_asset,
        timeline_position=10.0,
        source_in=10.0,
        source_out=20.0,
        id=clip.id
    )

    with pytest.raises(ValueError):
        track.add_clip(duplicate)


# Remove Clip Tests

# 7. Remove a clip from the track
def test_remove_clip(track, clip):

    track.add_clip(clip)

    result = track.remove_clip(clip)

    assert result is True
    assert len(track.clips) == 0
    assert clip not in track.clips


# 8. Leave the track unchanged for a missing clip
def test_remove_nonexisting_clip(track, clip):

    result = track.remove_clip(clip)

    assert result is False
    assert len(track.clips) == 0


# 9. Keep the media asset after removing a clip
def test_remove_clip_preserves_media_asset(track, clip):

    track.add_clip(clip)

    media_asset = clip.media_asset

    track.remove_clip(clip)

    assert clip not in track.clips
    assert media_asset is clip.media_asset
    assert media_asset.name == "sample.mp4"
