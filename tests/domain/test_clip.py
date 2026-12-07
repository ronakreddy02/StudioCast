
import pytest

from domain.clip import Clip
from domain.media_asset import MediaAsset
from uuid import UUID


@pytest.fixture
def media_asset():
    return MediaAsset("StudioCast", "video.mp4", 120.0)


def test_clip_creation(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    assert clip.media_asset == media_asset
    assert clip.timeline_position == 10.0
    assert clip.source_in == 2.0
    assert clip.source_out == 8.0
    assert isinstance(clip.id, UUID)


def test_clip_rejects_invalid_media_asset():

    with pytest.raises(TypeError):
        Clip("video.mp4", 10.0, 2.0, 8.0)


def test_clip_rejects_negative_timeline_position(media_asset):

    with pytest.raises(ValueError):
        Clip(media_asset, -10.0, 2.0, 8.0)


def test_clip_rejects_string_source_in(media_asset):

    with pytest.raises(TypeError):
        Clip(media_asset, 10.0, "2", 8.0)


def test_clip_rejects_string_source_out(media_asset):

    with pytest.raises(TypeError):
        Clip(media_asset, 10.0, 2.0, "8")


def test_clip_rejects_boolean_time(media_asset):

    with pytest.raises(TypeError):
        Clip(media_asset, True, 2.0, 8.0)


def test_clip_rejects_infinite_time(media_asset):

    with pytest.raises(ValueError):
        Clip(media_asset, float("inf"), 2.0, 8.0)


def test_clip_rejects_nan_time(media_asset):

    with pytest.raises(ValueError):
        Clip(media_asset, float("nan"), 2.0, 8.0)


def test_clip_duration(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    assert clip.duration == 6.0


def test_clip_timeline_end(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 8.0)

    assert clip.timeline_end == 16.0


def test_clip_with_zero_source_in(media_asset):

    clip = Clip(media_asset, 10.0, 0.0, 8.0)

    assert clip.source_in == 0.0


def test_clip_with_zero_timeline_position(media_asset):

    clip = Clip(media_asset, 0.0, 2.0, 8.0)

    assert clip.timeline_position == 0.0


def test_clip_with_very_small_duration(media_asset):

    clip = Clip(media_asset, 10.0, 2.0, 2.001)

    assert clip.duration == pytest.approx(0.001)


def test_clip_rejects_zero_duration(media_asset):

    with pytest.raises(ValueError):
        Clip(media_asset, 10.0, 5.0, 5.0)


def test_clip_rejects_reversed_source_range(media_asset):

    with pytest.raises(ValueError):
        Clip(media_asset, 10.0, 8.0, 2.0)


def test_clip_rejects_source_out_exceeding_media_duration(media_asset):

    with pytest.raises(ValueError):
        Clip(media_asset, 10.0, 2.0, 121.0)
