import pytest

from domain.media_asset import MediaAsset
from uuid import UUID

@pytest.fixture

def media_asset():
    return MediaAsset("StudioCast","recording/sample.mp4",120.0)

@pytest.fixture
def media_asset1():
    return MediaAsset("StudioCast","recording_sample.mp4",120.0)


# 1. Create a media asset
def test_media_asset(media_asset):

    assert media_asset.name == "StudioCast"
    assert media_asset.source_path == "recording/sample.mp4"
    assert media_asset.duration == 120.0

    assert isinstance(media_asset.id,UUID)

# 2. Give each media asset a unique ID
def test_media_asset_unniqueness(media_asset,media_asset1):

    assert media_asset.id != media_asset1.id

# 3. Reject empty name
def test_media_asset_rejects_empty_name():

    with pytest.raises(ValueError):
        MediaAsset("","recording/sample.mp4",120.0)


# 4. Reject whitespace name
def test_media_asset_rejects_whitespace_name():

    with pytest.raises(ValueError):
        MediaAsset("     ","recording/sample.mp4",120.0)

# 5. Reject empty source path
def test_media_asset_rejects_empty_source_path():

    with pytest.raises(ValueError):
        MediaAsset("","StudioCast",120.0)


# 6. Reject whitespace source path
def test_media_asset_rejects_whitespace_source_path():

    with pytest.raises(ValueError):
        MediaAsset("     ","StudioCast",120.0)


# 7. Reject string duration
def test_media_asset_rejects_string_duration():

    with pytest.raises(TypeError):
        MediaAsset("StudioCast","recording/sample.mp4","120.0")

# 8. Reject bool duration
def test_media_asset_rejects_bool_duration():

    with pytest.raises(TypeError):
        MediaAsset("StudioCast","recording/sample.mp4",True)

# 9. Reject negative duration
def test_media_asset_rejects_negative_duration():

    with pytest.raises(ValueError):
        MediaAsset("StudioCast","recording/sample.mp4",-120.0)

# 10. Reject infinite duration
def test_media_asset_rejects_infinite_duration():

    with pytest.raises(ValueError):
        MediaAsset("StudioCast","recording/sample.mp4",float("inf"))

# 11. Reject NaN duration
def test_media_asset_rejects_NaN_duration():

    with pytest.raises(ValueError):
        MediaAsset("Studiocast","recording/sample.mp4",float("nan"))


