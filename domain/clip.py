"""Timeline clip model and its source-time validation."""

from dataclasses import dataclass, field
from math import isfinite
from uuid import UUID, uuid4

from domain.media_asset import MediaAsset
from domain.effect import Effect

@dataclass
class Clip:
    """A uniquely identified use of a source range at a timeline position.

    Times are measured in seconds. This first domain slice deliberately does
    not inspect the source file or depend on Qt or FFmpeg.
    """

    media_asset: MediaAsset
    timeline_position: float
    source_in: float
    source_out: float
    id: UUID = field(default_factory=uuid4)

    _effects : list[Effect]=field(
        default_factory=list,
        init=False,
        repr=False
    )

    def __post_init__(self):

        if not isinstance(self.media_asset,MediaAsset):
            raise TypeError("media_asset instance must be MediaAsset ")

        self._validate_time("timeline_position", self.timeline_position)
        self._validate_time("source_in", self.source_in)
        self._validate_time("source_out", self.source_out)

        if self.source_out <= self.source_in:
            raise ValueError("source_out must be greater than source_in.")

        if self.source_out > self.media_asset.duration:
            raise ValueError("source out should not exceed media asset duration")

    @staticmethod
    def _validate_time(name: str, value: float) -> None:

        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise TypeError(f"{name} must be a number of seconds.")
        
        if not isfinite(value) or value < 0:
            raise ValueError(f"{name} must be finite and non-negative.")

    @property
    def duration(self) -> float:
        """Return the selected source range's duration in seconds."""
        return self.source_out - self.source_in

    @property
    def timeline_end(self) -> float:
        """Return the time in seconds where this clip ends on the timeline."""
        return self.timeline_position + self.duration

    @property
    def effects(self) -> tuple[Effect,...]:
        return tuple(self._effects)

    def add_effect(self,effect: Effect) -> None:

        if not isinstance(effect,Effect):
            raise TypeError("effect must be and Effect instance")

        if any (existing_effect.id == effect.id for existing_effect in self._effects):
            raise ValueError("Effect with this ID already exists in the clip.")

        self._effects.append(effect)


    def remove_effect(self,effect: Effect)-> None:

        if not isinstance(effect,Effect):
            raise TypeError("effect must be and Effect instance")

        for index, existing_effect in enumerate(self._effects):

            if existing_effect.id == effect.id:
                del self._effects[index]
                return

        raise ValueError("Effect does not exists in the clip") 

    

        