from uuid import UUID

import pytest

from domain.marker import Marker
from domain.timeline import Timeline
from domain.track import Track


# 1. Add a marker to the timeline
def test_add_marker():
    timeline = Timeline()
    marker = Marker("Introduction", 10.0)

    timeline.add_marker(marker)

    assert timeline.markers == (marker,)


# 2. Reject an invalid marker
def test_reject_invalid_marker():
    timeline = Timeline()

    with pytest.raises(TypeError):
        timeline.add_marker("Introduction")


# 3. Reject adding the same marker twice
def test_reject_same_marker_twice():
    timeline = Timeline()
    marker = Marker("Introduction", 10.0)
    timeline.add_marker(marker)

    with pytest.raises(ValueError):
        timeline.add_marker(marker)


# 4. Reject a duplicate marker ID
def test_reject_duplicate_marker_id():
    timeline = Timeline()
    marker_id = UUID("12345678-1234-5678-1234-567812345678")
    timeline.add_marker(Marker("Introduction", 10.0, id=marker_id))

    with pytest.raises(ValueError):
        timeline.add_marker(Marker("Outro", 20.0, id=marker_id))


# 5. Reject marker names that only differ by case or spaces
def test_reject_duplicate_marker_name_after_normalizing():
    timeline = Timeline()
    timeline.add_marker(Marker("Introduction", 10.0))

    with pytest.raises(ValueError):
        timeline.add_marker(Marker("  introduction  ", 20.0))


# 6. Allow different markers at the same position
def test_allow_markers_at_the_same_position():
    timeline = Timeline()
    first = Marker("First", 10.0)
    second = Marker("Second", 10.0)

    timeline.add_marker(first)
    timeline.add_marker(second)

    assert timeline.markers == (first, second)


# 7. Return markers in position order
def test_markers_are_returned_in_position_order():
    timeline = Timeline()
    later = Marker("Later", 20.0)
    earlier = Marker("Earlier", 5.0)
    timeline.add_marker(later)
    timeline.add_marker(earlier)

    assert timeline.markers == (earlier, later)


# 8. Update the order when a marker position changes
def test_marker_position_change_updates_order():
    timeline = Timeline()
    first = Marker("First", 10.0)
    second = Marker("Second", 20.0)
    timeline.add_marker(first)
    timeline.add_marker(second)

    second.position = 5.0

    assert timeline.markers == (second, first)


# 9. Remove a marker without changing the marker object
def test_remove_marker_keeps_marker_object():
    timeline = Timeline()
    marker = Marker("Introduction", 10.0)
    timeline.add_marker(marker)

    assert timeline.remove_marker(marker) is True
    assert timeline.markers == ()
    assert marker.name == "Introduction"
    assert marker.position == 10.0


# 10. Return false when removing a marker that is not on the timeline
def test_remove_missing_marker():
    timeline = Timeline()

    assert timeline.remove_marker(Marker("Missing", 10.0)) is False


# 11. Reject removing an invalid marker
def test_reject_removing_invalid_marker():
    timeline = Timeline()

    with pytest.raises(TypeError):
        timeline.remove_marker("Introduction")


# 12. Keep markers when a track is removed
def test_removing_track_does_not_remove_markers():
    timeline = Timeline()
    track = Track("Video 1")
    marker = Marker("Introduction", 10.0)
    timeline.add_track(track)
    timeline.add_marker(marker)

    timeline.remove_track(track)

    assert timeline.markers == (marker,)


# 13. Keep the marker collection read-only
def test_markers_cannot_be_changed_through_the_property():
    timeline = Timeline()
    marker = Marker("Introduction", 10.0)
    timeline.add_marker(marker)

    with pytest.raises(AttributeError):
        timeline.markers.append(Marker("Outro", 20.0))
