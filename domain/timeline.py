from dataclasses import dataclass, field
from uuid import UUID, uuid4
from domain.track import Track

@dataclass
class Timeline:


    tracks: list[Track] = field(default_factory=list)
    id: UUID = field(default_factory=uuid4)


    def add_track(self,track:Track) -> None:

        if not isinstance(track,Track):
            raise TypeError("track must be a Track Instance")

        
        if any(existing_track.id == track.id for existing_track in self.tracks ):
            raise ValueError("Track already exists in this Timeline")

        if any(existing_track.name == track.name for existing_track in self.tracks):
            raise ValueError("Track name already exists in this Timeline")

        self.tracks.append(track)

    def remove_track(self,track:Track) -> bool:

        if not isinstance(track,Track):
            raise TypeError("argument should be a Track object")

        item = next(
        (item for item in self.tracks if item.id == track.id ),None)

        if item is None:
            return False
        
        self.tracks.remove(item)
        return True