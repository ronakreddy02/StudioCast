
from dataclasses import dataclass, field
from uuid import UUID, uuid4
from domain.clip import Clip


@dataclass
class Track:

    name: str
    clips: list[Clip] = field(default_factory=list)
    id: UUID = field(default_factory=uuid4)
    is_muted : bool = False
    is_locked : bool = False

    def __post_init__(self) -> None:

        if not isinstance(self.name, str):
            raise TypeError("Track name must be a string")

        if not self.name.strip():
            raise ValueError("Track name must not be empty or whitespace")

    def add_clip(self, clip: Clip) -> None:

        if not isinstance(clip, Clip):
            raise TypeError("clip must be a Clip instance")

        if any(existing_clip.id == clip.id for existing_clip in self.clips):
            raise ValueError("Clip already exists in this Track")

        self.clips.append(clip)

    def remove_clip(self, clip: Clip) -> bool:

        if not isinstance(clip, Clip):
            raise TypeError("argument should be a Clip object")

        item = next(
            (item for item in self.clips if item.id == clip.id), None
        )

        if item is None:
            return False

        self.clips.remove(item)
        return True
