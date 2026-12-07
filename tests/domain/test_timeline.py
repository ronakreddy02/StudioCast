import  pytest

from domain.timeline import Timeline
from domain.track import Track

@pytest.fixture
def track():
    return Track("video 1")

@pytest.fixture
def timeline():
    return Timeline([])

def test_add_track(timeline,track):

    timeline.add_track(track)

    assert len(timeline.tracks) == 1
    assert timeline.tracks[0] is track

def test_add_duplicate(timeline,track):

    timeline.add_track(track)

    duplicate = Track("video 2", id= track.id)


    with pytest.raises(ValueError):
        timeline.add_track(duplicate)

def test_reject_invalid_track_input(timeline):
    with pytest.raises(TypeError):
        timeline.add_track("vidoe 1")

def test_remove_track(timeline,track):

    timeline.add_track(track)
    res = timeline.remove_track(track)

    assert res is True
    assert len(timeline.tracks)==0
    assert track not in timeline.tracks

def test_remove_nonexisting_track(timeline):

    track = Track("video 1")
    res = timeline.remove_track(track)

    assert res is False
    assert len(timeline.tracks) == 0
    
def test_add_duplicate_track_name(timeline):

    track_a = Track("Video 1")
    track_b = Track("Video 1")

    timeline.add_track(track_a)

    with pytest.raises(ValueError):
        timeline.add_track(track_b)


def test_add_tracks_with_different_case_names(timeline):

    track_a = Track("Video 1")
    track_b = Track("video 1")

    timeline.add_track(track_a)
    timeline.add_track(track_b)

    assert len(timeline.tracks) == 2


def test_add_tracks_with_different_names(timeline):

    track_a = Track("Video 1")
    track_b = Track("Audio 1")

    timeline.add_track(track_a)
    timeline.add_track(track_b)

    assert len(timeline.tracks) == 2






