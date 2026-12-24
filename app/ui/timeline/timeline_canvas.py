
from PySide6.QtGui import QPainter, QColor, QPen
from PySide6.QtWidgets import QWidget

from domain.timeline import Timeline


class TimelineCanvas(QWidget):

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        # Set the minimum height of the timeline drawing area
        self.setMinimumHeight(300)

        # Enable mouse tracking even when no mouse button is pressed
        self.setMouseTracking(True)

        # Store the current timeline zoom and horizontal scroll position
        self.pixels_per_second = 100.0
        self.scroll_offset = 0.0

        # Store the active domain Timeline
        # Initially, no Timeline is connected to this canvas
        self.timeline: Timeline | None = None

    def set_view(self,pixels_per_second: float,scroll_offset: float) -> None:

        # Update the zoom level and horizontal scroll position
        self.pixels_per_second = pixels_per_second
        self.scroll_offset = scroll_offset

        # Request a repaint using the updated view settings
        self.update()

    def set_timeline(self, timeline: Timeline) -> None:

        # Receive and store the active Timeline from the parent/controller
        self.timeline = timeline

        # Request a repaint because the displayed timeline data has changed
        self.update()

    def paintEvent(self, event) -> None:

        # Create a painter to draw on the TimelineCanvas
        painter = QPainter(self)

        # Fill the canvas with its background colour
        painter.fillRect(self.rect(), QColor("#252526"))

        if self.timeline is  None:
            painter.end()
            return
        #Define the height of each track row
        track_height = 60

        #Define spacing between tracks
        track_spacing = 2

        #Set the clip outline
        painter.setPen(QPen(QColor("#4A90E4"),1))

        #Draw every Track ANd its Clips
        for track_index, track in enumerate(self.timeline.tracks):

            #Calculate the vertical position of this track
            track_y = track_index * (track_height + track_spacing)

            #Draw each clip belonging to this Track
            for clip in track.clips:

                clip_x = (
                    clip.timeline_position * self.pixels_per_second
                ) - self.scroll_offset

                #Calculate the clip width using its duration
                clip_width = clip.duration * self.pixels_per_second

                #Draw clip rectangle
                painter.fillRect(
                    int(clip_x),
                    track_y,
                    int(clip_width),
                    track_height,
                    QColor("dodgerblue")
                )

                #Draw the Clip outline
                painter.drawRect(
                    int(clip_x),
                    track_y,
                    int(clip_width),
                    track_height,
                )

        painter.end()


