"""Reversible commands for common timeline edits."""

from math import isfinite

from domain.clip import Clip
from domain.effect import Effect
from domain.track import Track
from editing.edit_command import EditCommand


def _clip_index(track: Track, clip: Clip) -> int:
    if not isinstance(track, Track):
        raise TypeError("track must be a Track instance")
    if not isinstance(clip, Clip):
        raise TypeError("clip must be a Clip instance")

    for index, existing in enumerate(track.clips):
        if existing is clip:
            return index
    raise ValueError("clip is not on this Track")


def _valid_time(name: str, value: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number of seconds")
    if not isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and non-negative")


class SplitClipCommand(EditCommand):
    """Replace one clip with two clips at a timeline position."""

    def __init__(self, track: Track, clip: Clip, split_position: float):
        self.track = track
        self.clip = clip
        self.split_position = split_position
        self._split_clips: tuple[Clip, Clip] | None = None

    def _make_split_clips(self) -> tuple[Clip, Clip]:
        split_time = self.split_position - self.clip.timeline_position
        source_split = self.clip.source_in + split_time
        left = Clip(
            self.clip.media_asset,
            self.clip.timeline_position,
            self.clip.source_in,
            source_split,
        )
        right = Clip(
            self.clip.media_asset,
            self.split_position,
            source_split,
            self.clip.source_out,
        )

        # Each new clip owns its own effect objects, like the original model.
        for effect in self.clip.effects:
            left.add_effect(
                Effect(effect.effect_type, dict(effect.parameters), effect.enabled)
            )
            right.add_effect(
                Effect(effect.effect_type, dict(effect.parameters), effect.enabled)
            )
        return left, right

    def execute(self) -> None:
        index = _clip_index(self.track, self.clip)
        if not self.clip.timeline_position < self.split_position < self.clip.timeline_end:
            raise ValueError("split position must be inside the clip")

        if self._split_clips is None:
            self._split_clips = self._make_split_clips()

        self.track.clips[index:index + 1] = list(self._split_clips)

    def undo(self) -> None:
        if self._split_clips is None:
            raise ValueError("clip has not been split")

        left, right = self._split_clips
        left_index = _clip_index(self.track, left)
        right_index = _clip_index(self.track, right)
        if right_index != left_index + 1:
            raise ValueError("split clips are no longer next to each other")
        self.track.clips[left_index:right_index + 1] = [self.clip]


class TrimClipCommand(EditCommand):
    """Change a clip's source range while keeping its right edge fixed."""

    def __init__(
        self,
        track: Track,
        clip: Clip,
        source_in: float | None = None,
        source_out: float | None = None,
    ):
        if source_in is None and source_out is None:
            raise ValueError("provide a new source_in or source_out")

        self.track = track
        self.clip = clip
        self.source_in = clip.source_in if source_in is None else source_in
        self.source_out = clip.source_out if source_out is None else source_out

        _valid_time("source_in", self.source_in)
        _valid_time("source_out", self.source_out)
        if self.source_out <= self.source_in:
            raise ValueError("source_out must be greater than source_in")
        if self.source_out > clip.media_asset.duration:
            raise ValueError("source_out cannot exceed media asset duration")

        self.timeline_position = clip.timeline_position + (
            self.source_in - clip.source_in
        )
        _valid_time("timeline_position", self.timeline_position)
        self._old_values = (
            clip.timeline_position,
            clip.source_in,
            clip.source_out,
        )

    def execute(self) -> None:
        _clip_index(self.track, self.clip)
        self.clip.timeline_position = self.timeline_position
        self.clip.source_in = self.source_in
        self.clip.source_out = self.source_out

    def undo(self) -> None:
        _clip_index(self.track, self.clip)
        (
            self.clip.timeline_position,
            self.clip.source_in,
            self.clip.source_out,
        ) = self._old_values


class MoveClipCommand(EditCommand):
    """Move a clip without changing its source range."""

    def __init__(self, track: Track, clip: Clip, new_position: float):
        _valid_time("new_position", new_position)
        self.track = track
        self.clip = clip
        self.new_position = new_position
        self.old_position = clip.timeline_position

    def execute(self) -> None:
        _clip_index(self.track, self.clip)
        self.clip.timeline_position = self.new_position

    def undo(self) -> None:
        _clip_index(self.track, self.clip)
        self.clip.timeline_position = self.old_position


class RippleDeleteCommand(EditCommand):
    """Remove a clip and close the gap before later clips on the same track."""

    def __init__(self, track: Track, clip: Clip):
        self.track = track
        self.clip = clip
        self._clip_index: int | None = None
        self._old_positions: list[tuple[Clip, float]] = []

    def execute(self) -> None:
        clip_index = _clip_index(self.track, self.clip)
        deleted_end = self.clip.timeline_end
        duration = self.clip.duration
        later_clips = [
            item
            for item in self.track.clips
            if item is not self.clip and item.timeline_position >= deleted_end
        ]
        old_positions = [(item, item.timeline_position) for item in later_clips]

        self._clip_index = clip_index
        self._old_positions = old_positions
        self.track.clips.remove(self.clip)
        for item, old_position in old_positions:
            item.timeline_position = old_position - duration

    def undo(self) -> None:
        if self._clip_index is None:
            raise ValueError("clip has not been ripple deleted")
        if any(item is self.clip for item in self.track.clips):
            raise ValueError("clip is already on this Track")

        for item, old_position in self._old_positions:
            item.timeline_position = old_position
        self.track.clips.insert(self._clip_index, self.clip)


def find_overlaps(track: Track) -> tuple[tuple[Clip, Clip], ...]:
    """Return overlapping clip pairs on one track; touching edges are not overlaps."""
    if not isinstance(track, Track):
        raise TypeError("track must be a Track instance")

    clips = sorted(track.clips, key=lambda clip: clip.timeline_position)
    overlaps = []
    for index, first in enumerate(clips):
        for second in clips[index + 1:]:
            if second.timeline_position >= first.timeline_end:
                break
            if max(first.timeline_position, second.timeline_position) < min(
                first.timeline_end, second.timeline_end
            ):
                overlaps.append((first, second))
    return tuple(overlaps)
