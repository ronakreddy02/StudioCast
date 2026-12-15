from dataclasses import dataclass, field
from uuid import UUID, uuid4
from domain.track import Track
from domain.marker import Marker

@dataclass
class Timeline:


    tracks: list[Track] = field(default_factory=list)
    id: UUID = field(default_factory=uuid4)
    _markers: list[Marker] = field(default_factory=list, repr=False)

    @property
    def markers(self) -> tuple[Marker, ...]:
        """Return the timeline markers in position order."""
        return tuple(sorted(self._markers, key=lambda marker: marker.position))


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

    def add_marker(self, marker: Marker) -> None:

        if not isinstance(marker, Marker):
            raise TypeError("marker must be a Marker instance")

        if any(existing is marker for existing in self._markers):
            raise ValueError("Marker already exists in this Timeline")

        if any(existing.id == marker.id for existing in self._markers):
            raise ValueError("Marker with this ID already exists in this Timeline")

        marker_name = marker.name.strip().casefold()
        if any(
            existing.name.strip().casefold() == marker_name
            for existing in self._markers
        ):
            raise ValueError("Marker name already exists in this Timeline")

        self._markers.append(marker)

    def remove_marker(self, marker: Marker) -> bool:
        if not isinstance(marker, Marker):
            raise TypeError("argument should be a Marker object")

        item = next(
            (item for item in self._markers if item.id == marker.id),
            None,
        )

        if item is None:
            return False

        self._markers.remove(item)
        return True
