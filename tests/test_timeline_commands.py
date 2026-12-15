import pytest

from domain.clip import Clip
from domain.effect import Effect, EffectType
from domain.media_asset import MediaAsset
from domain.track import Track
from editing import (
    CommandHistory,
    MoveClipCommand,
    RippleDeleteCommand,
    SplitClipCommand,
    TrimClipCommand,
    find_overlaps,
)


@pytest.fixture
def asset():
    return MediaAsset("Lesson", "lesson.mp4", 100.0)


# 1. Split a clip and preserve its media and effects
def test_split_clip_keeps_media_and_effects(asset):
    track = Track("Video 1")
    clip = Clip(asset, 10.0, 5.0, 25.0)
    clip.add_effect(Effect(EffectType.BRIGHTNESS, {"amount": 10}))
    track.add_clip(clip)
    history = CommandHistory()

    history.execute(SplitClipCommand(track, clip, 18.0))

    left, right = track.clips
    assert left.media_asset is asset
    assert right.media_asset is asset
    assert (left.timeline_position, left.source_in, left.source_out) == (10.0, 5.0, 13.0)
    assert (right.timeline_position, right.source_in, right.source_out) == (18.0, 13.0, 25.0)
    assert left.effects[0].parameters == {"amount": 10}
    assert right.effects[0].parameters == {"amount": 10}
    assert left.effects[0].id != right.effects[0].id

    history.undo()
    assert track.clips == [clip]

    history.redo()
    assert track.clips == [left, right]


# 2. Reject a split at the clip boundary
def test_split_clip_rejects_boundary_position(asset):
    track = Track("Video 1")
    clip = Clip(asset, 10.0, 5.0, 25.0)
    track.add_clip(clip)
    history = CommandHistory()

    with pytest.raises(ValueError, match="inside the clip"):
        history.execute(SplitClipCommand(track, clip, 10.0))

    assert track.clips == [clip]
    assert history.can_undo is False


# 3. Trim a clip and keep the right edge fixed
def test_trim_clip_keeps_right_edge_and_can_undo_redo(asset):
    track = Track("Video 1")
    clip = Clip(asset, 10.0, 5.0, 25.0)
    track.add_clip(clip)
    history = CommandHistory()

    history.execute(TrimClipCommand(track, clip, source_in=8.0))

    assert (clip.timeline_position, clip.source_in, clip.source_out) == (13.0, 8.0, 25.0)
    assert clip.timeline_end == 30.0
    history.undo()
    assert (clip.timeline_position, clip.source_in, clip.source_out) == (10.0, 5.0, 25.0)
    history.redo()
    assert (clip.timeline_position, clip.source_in, clip.source_out) == (13.0, 8.0, 25.0)


# 4. Reject invalid trim ranges
def test_trim_clip_rejects_invalid_range(asset):
    track = Track("Video 1")
    clip = Clip(asset, 10.0, 5.0, 25.0)
    track.add_clip(clip)

    with pytest.raises(ValueError, match="greater than source_in"):
        TrimClipCommand(track, clip, source_in=25.0)

    with pytest.raises(ValueError, match="media asset duration"):
        TrimClipCommand(track, clip, source_out=101.0)


# 5. Move a clip without changing its source range
def test_move_clip_can_undo_and_redo(asset):
    track = Track("Video 1")
    clip = Clip(asset, 10.0, 5.0, 25.0)
    track.add_clip(clip)
    history = CommandHistory()

    history.execute(MoveClipCommand(track, clip, 40.0))
    assert clip.timeline_position == 40.0
    assert (clip.source_in, clip.source_out) == (5.0, 25.0)

    history.undo()
    assert clip.timeline_position == 10.0
    history.redo()
    assert clip.timeline_position == 40.0


# 6. Reject moving a clip to a negative position
def test_move_clip_rejects_negative_position(asset):
    track = Track("Video 1")
    clip = Clip(asset, 10.0, 5.0, 25.0)

    with pytest.raises(ValueError, match="non-negative"):
        MoveClipCommand(track, clip, -1.0)


# 7. Ripple delete later clips and restore them on undo
def test_ripple_delete_shifts_later_clips_and_can_undo_redo(asset):
    track = Track("Video 1")
    before = Clip(asset, 0.0, 0.0, 5.0)
    removed = Clip(asset, 10.0, 10.0, 15.0)
    after = Clip(asset, 15.0, 15.0, 20.0)
    much_later = Clip(asset, 30.0, 20.0, 25.0)
    for clip in (before, removed, after, much_later):
        track.add_clip(clip)
    history = CommandHistory()

    history.execute(RippleDeleteCommand(track, removed))
    assert track.clips == [before, after, much_later]
    assert (after.timeline_position, much_later.timeline_position) == (10.0, 25.0)

    history.undo()
    assert track.clips == [before, removed, after, much_later]
    assert (after.timeline_position, much_later.timeline_position) == (15.0, 30.0)

    history.redo()
    assert track.clips == [before, after, much_later]
    assert (after.timeline_position, much_later.timeline_position) == (10.0, 25.0)


# 8. Find overlapping clips but allow touching edges
def test_find_overlaps_on_same_track(asset):
    track = Track("Video 1")
    first = Clip(asset, 0.0, 0.0, 10.0)
    touching = Clip(asset, 10.0, 10.0, 20.0)
    overlapping = Clip(asset, 5.0, 20.0, 30.0)
    for clip in (first, touching, overlapping):
        track.add_clip(clip)

    assert find_overlaps(track) == ((first, overlapping), (overlapping, touching))


# 9. Reject overlap checks for an invalid track
def test_find_overlaps_rejects_invalid_track():
    with pytest.raises(TypeError, match="Track"):
        find_overlaps("Video 1")
