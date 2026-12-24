
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout
)

from domain.timeline import Timeline

from app.ui.timeline.time_ruler import TimeRuler
from app.ui.timeline.track_headers import TrackHeaders
from app.ui.timeline.timeline_canvas import TimelineCanvas


class TimelineWidget(QWidget):
    """Main container for the StudioCast timeline editor."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        # Shared timeline view settings
        self.pixels_per_second = 100.0
        self.scroll_offset = 0.0

        # Main layout
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(6)

        # Ruler container
        self.ruler_container = QWidget(self)
        self.ruler_layout = QHBoxLayout(self.ruler_container)
        self.ruler_layout.setContentsMargins(0, 0, 0, 0)
        self.ruler_layout.setSpacing(0)

        # Ruler spacer and TimeRuler
        self.ruler_spacer = QWidget(self.ruler_container)
        self.ruler_spacer.setFixedWidth(240)

        self.time_ruler = TimeRuler(self.ruler_container)

        self.ruler_layout.addWidget(self.ruler_spacer)
        self.ruler_layout.addWidget(self.time_ruler, 1)

        # Timeline workspace
        self.workspace = QWidget(self)
        self.workspace_layout = QHBoxLayout(self.workspace)
        self.workspace_layout.setContentsMargins(0, 0, 0, 0)
        self.workspace_layout.setSpacing(0)

        # Child widgets
        self.track_headers = TrackHeaders(self.workspace)
        self.timeline_canvas = TimelineCanvas(self.workspace)

        self.workspace_layout.addWidget(self.track_headers, 1)
        self.workspace_layout.addWidget(self.timeline_canvas, 5)

        # Main layout composition
        self.main_layout.addWidget(self.ruler_container)
        self.main_layout.addWidget(self.workspace, 1)

        # Synchronise view settings
        self._update_view()

    def set_timeline(self, timeline: Timeline) -> None:
        """Connect the active Timeline to its child widgets."""

        # Send Timeline data to the canvas for Clip rendering
        self.timeline_canvas.set_timeline(timeline)

        # Send Track data to the headers for displaying Track names
        self.track_headers.set_tracks(timeline.tracks)

    def _update_view(self) -> None:
        # Update the ruler using shared zoom and scroll settings
        self.time_ruler.set_view(
            self.pixels_per_second,
            self.scroll_offset
        )

        # Update the canvas using the same view settings
        self.timeline_canvas.set_view(
            self.pixels_per_second,
            self.scroll_offset
        )
