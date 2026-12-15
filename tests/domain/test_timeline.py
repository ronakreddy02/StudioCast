import  pytest

from domain.timeline import Timeline
from domain.track import Track

@pytest.fixture
def track():
    return Track("video 1")

@pytest.fixture
def timeline():
    return Timeline([])

# 1. Add a track to the timeline
def test_add_track(timeline,track):

    timeline.add_track(track)

    assert len(timeline.tracks) == 1
    assert timeline.tracks[0] is track

# 2. Reject a duplicate track ID
def test_add_duplicate(timeline,track):

    timeline.add_track(track)

    duplicate = Track("video 2", id= track.id)


    with pytest.raises(ValueError):
        timeline.add_track(duplicate)

# 3. Reject an invalid track
def test_reject_invalid_track_input(timeline):
    with pytest.raises(TypeError):
        timeline.add_track("vidoe 1")

# 4. Remove a track from the timeline
def test_remove_track(timeline,track):

    timeline.add_track(track)
    res = timeline.remove_track(track)

    assert res is True
    assert len(timeline.tracks)==0
    assert track not in timeline.tracks

# 5. Leave the timeline unchanged for a missing track
def test_remove_nonexisting_track(timeline):

    track = Track("video 1")
    res = timeline.remove_track(track)

    assert res is False
    assert len(timeline.tracks) == 0
    
# 6. Reject a duplicate track name
def test_add_duplicate_track_name(timeline):

    track_a = Track("Video 1")
    track_b = Track("Video 1")

    timeline.add_track(track_a)

    with pytest.raises(ValueError):
        timeline.add_track(track_b)


# 7. Allow track names with different letter case
def test_add_tracks_with_different_case_names(timeline):

    track_a = Track("Video 1")
    track_b = Track("video 1")

    timeline.add_track(track_a)
    timeline.add_track(track_b)

    assert len(timeline.tracks) == 2


# 8. Allow tracks with different names
def test_add_tracks_with_different_names(timeline):

    track_a = Track("Video 1")
    track_b = Track("Audio 1")

    timeline.add_track(track_a)
    timeline.add_track(track_b)

    assert len(timeline.tracks) == 2






