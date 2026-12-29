import pytest

from domain.clip import Clip
from domain.effect import Effect, EffectType
from domain.media_asset import MediaAsset
from domain.track import Track
from editing import (
    CommandGroup,
    CommandHistory,
    DeleteClipWithGapCommand,
    MoveClipCommand,
    MoveClipToTrackCommand,
    RippleDeleteCommand,
    SetTrackLockCommand,
    SetTrackMuteCommand,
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


def test_grouped_split_keeps_video_and_audio_aligned_through_undo_redo(asset):
    video_track = Track("Video 1")
    audio_track = Track("Audio 1")
    video_clip = Clip(asset, 0.0, 0.0, 20.0)
    audio_clip = Clip(asset, 0.0, 0.0, 20.0)
    video_track.add_clip(video_clip)
    audio_track.add_clip(audio_clip)
    history = CommandHistory()

    history.execute(CommandGroup([
        SplitClipCommand(video_track, video_clip, 8.0),
        SplitClipCommand(audio_track, audio_clip, 8.0),
    ]))

    assert [clip.timeline_position for clip in video_track.clips] == [0.0, 8.0]
    assert [clip.timeline_position for clip in audio_track.clips] == [0.0, 8.0]
    history.undo()
    assert video_track.clips == [video_clip]
    assert audio_track.clips == [audio_clip]
    history.redo()
    assert [clip.timeline_position for clip in video_track.clips] == [0.0, 8.0]
    assert [clip.timeline_position for clip in audio_track.clips] == [0.0, 8.0]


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


def test_move_clip_between_tracks_can_undo_and_redo(asset):
    source = Track("Video 1")
    target = Track("Video 2")
    clip = Clip(asset, 3.0, 0.0, 8.0)
    source.add_clip(clip)
    history = CommandHistory()

    history.execute(MoveClipToTrackCommand(source, target, clip, 12.0))
    assert source.clips == []
    assert target.clips == [clip]
    assert clip.timeline_position == 12.0

    history.undo()
    assert source.clips == [clip]
    assert target.clips == []
    assert clip.timeline_position == 3.0

    history.redo()
    assert source.clips == []
    assert target.clips == [clip]
    assert clip.timeline_position == 12.0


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


# 10. Change track mute state and restore it through undo and redo
def test_track_mute_state_can_be_undone_and_redone():
    track = Track("Audio 1")
    history = CommandHistory()

    history.execute(SetTrackMuteCommand(track, True))
    assert track.is_muted is True

    history.undo()
    assert track.is_muted is False

    history.redo()
    assert track.is_muted is True


# 11. Change track lock state and restore it through undo and redo
def test_track_lock_state_can_be_undone_and_redone():
    track = Track("Video 1")
    history = CommandHistory()

    history.execute(SetTrackLockCommand(track, True))
    assert track.is_locked is True

    history.undo()
    assert track.is_locked is False

    history.redo()
    assert track.is_locked is True


# 12. Reject clip edits while their track is locked
@pytest.mark.parametrize(
    "edit", ("split", "trim", "move", "ripple_delete", "delete_with_gap")
)
def test_locked_track_rejects_clip_edits(asset, edit):
    track = Track("Video 1", is_locked=True)
    clip = Clip(asset, 10.0, 5.0, 25.0)
    track.add_clip(clip)
    commands = {
        "split": SplitClipCommand(track, clip, 18.0),
        "trim": TrimClipCommand(track, clip, source_out=20.0),
        "move": MoveClipCommand(track, clip, 40.0),
        "ripple_delete": RippleDeleteCommand(track, clip),
        "delete_with_gap": DeleteClipWithGapCommand(track, clip),
    }

    with pytest.raises(PermissionError, match="locked Track"):
        commands[edit].execute()

    assert track.clips == [clip]
    assert (clip.timeline_position, clip.source_in, clip.source_out) == (
        10.0, 5.0, 25.0
    )


# 13. Delete a clip without shifting later clips
def test_delete_clip_with_gap_keeps_later_clip_positions(asset):
    track = Track("Video 1")
    removed = Clip(asset, 10.0, 5.0, 15.0)
    later = Clip(asset, 20.0, 20.0, 25.0)
    track.add_clip(removed)
    track.add_clip(later)
    history = CommandHistory()

    history.execute(DeleteClipWithGapCommand(track, removed))
    assert track.clips == [later]
    assert later.timeline_position == 20.0

    history.undo()
    assert track.clips == [removed, later]

    history.redo()
    assert track.clips == [later]
    assert later.timeline_position == 20.0
