from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout
)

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

        # Time ruler
        self.time_ruler = TimeRuler(self)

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

        self.main_layout.addWidget(self.time_ruler)
        self.main_layout.addWidget(self.workspace, 1)

        # Synchronise view settings
        self._update_view()

    def _update_view(self) -> None:
        self.time_ruler.set_view(
            self.pixels_per_second,
            self.scroll_offset
        )

        self.timeline_canvas.set_view(
            self.pixels_per_second,
            self.scroll_offset
        )