"""Timeline clip model and its source-time validation."""

from dataclasses import dataclass, field
from math import isfinite
from uuid import UUID, uuid4


@dataclass
class Clip:
    """A uniquely identified use of a source range at a timeline position.

    Times are measured in seconds. This first domain slice deliberately does
    not inspect the source file or depend on Qt or FFmpeg.
    """

    source_path: str
    timeline_position: float
    source_in: float
    source_out: float
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self):
        if not self.source_path or not self.source_path.strip():
            raise ValueError("source_path must not be empty.")

        self._validate_time("timeline_position", self.timeline_position)
        self._validate_time("source_in", self.source_in)
        self._validate_time("source_out", self.source_out)

        if self.source_out <= self.source_in:
            raise ValueError("source_out must be greater than source_in.")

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
    
