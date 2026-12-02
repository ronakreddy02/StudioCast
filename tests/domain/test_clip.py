
import pytest

from domain.clip import Clip
from uuid import UUID

def test_clip_creation():

    clip = Clip("video.mp4",
                10.0,
                2.0,
                8.0)

    assert clip.source_path == "video.mp4"
    assert clip.timeline_position == 10.0
    assert clip.source_in == 2.0
    assert clip.source_out == 8.0
    assert isinstance(clip.id,UUID)

def test_clip_rejects_empty_source_path():

    with pytest.raises(ValueError):
        Clip("",10.0,2.0,8.0)
        
        
def test_clip_whitespace_only_path():

    with pytest.raises(ValueError):
        Clip(" ",10.0,2.0,8.0)

def test_clip_rejects_negative_timeline_position():

    with pytest.raises(ValueError):
        Clip("video.mp4",-10.0,2.0,8.0)

def test_clip_rejects_string_source_in():
    
    with pytest.raises(TypeError):
        Clip("video.mp4",10.0,"2",8.0)

def test_clip_rejects_string_source_out():

    with pytest.raises(TypeError):
        Clip("video.mp4",10.0,2.0,"8")

def test_clip_rejects_boolean_time():

    with pytest.raises(TypeError):
        Clip("video.mp4",True,2.0,8.0)

def test_clip_rejects_infinite_time():

    with pytest.raises(ValueError):
        Clip("video.mp4",float("inf"),2.0,8.0)

def test_clip_rejects_nan_time():

    with pytest.raises(ValueError):
        Clip("video.mp4",float("nan"),2.0,8.0)


def test_clip_duration():

    clip = Clip("video.mp4",10.0,2.0,8.0)
    clip_duration = clip.duration
    assert clip_duration == 6.0

def test_clip_timeline_end():

    clip = Clip("video.mp4",10.0,2.0,8.0)
    clip_timeline_end = clip.timeline_end
    assert clip_timeline_end == 16.0

def test_clip_with_zero_source_in():

    clip = Clip("video.mp4", 10.0, 0.0, 8.0)
    assert clip.source_in == 0.0


def test_clip_with_zero_timeline_position():

    clip = Clip("video.mp4", 0.0, 2.0, 8.0)
    assert clip.timeline_position == 0.0


def test_clip_with_very_small_duration():

    clip = Clip("video.mp4", 10.0, 2.0, 2.001)
    assert clip.duration == pytest.approx(0.001)

def test_clip_rejects_zero_duration():

    with pytest.raises(ValueError):
        Clip("video.mp4", 10.0, 5.0, 5.0)


def test_clip_rejects_reversed_source_range():

    with pytest.raises(ValueError):
        Clip("video.mp4", 10.0, 8.0, 2.0)