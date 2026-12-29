
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollBar,
)
from PySide6.QtCore import Qt, Signal, QSignalBlocker
from PySide6.QtGui import QResizeEvent

from domain.timeline import Timeline

from app.ui.timeline.time_ruler import TimeRuler
from app.ui.timeline.track_headers import TrackHeaders
from app.ui.timeline.timeline_canvas import TimelineCanvas
from app.ui.timeline.timeline_coordinates import fit_pixels_per_second, max_scroll_offset


class TimelineWidget(QWidget):
    """Main container for the StudioCast timeline editor."""

    playhead_changed = Signal(float)
    clip_edit_requested = Signal(str, object, object, object, float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        # Shared timeline view settings
        self.pixels_per_second = 100.0
        self.scroll_offset = 0.0
        self.playhead_position = 0.0
        self.timeline: Timeline | None = None

        # Main layout
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(6)

        # Keep the editing view controls together above the ruler.
        view_controls = QHBoxLayout()
        self.zoom_out_button = QPushButton("−")
        self.zoom_out_button.setToolTip("Zoom out")
        self.zoom_in_button = QPushButton("+")
        self.zoom_in_button.setToolTip("Zoom in")
        self.zoom_level_label = QLabel("100 px/s")
        self.reset_view_button = QPushButton("Reset view")
        self.fit_timeline_button = QPushButton("Fit timeline")
        view_controls.addWidget(self.zoom_out_button)
        view_controls.addWidget(self.zoom_level_label)
        view_controls.addWidget(self.zoom_in_button)
        view_controls.addWidget(self.reset_view_button)
        view_controls.addWidget(self.fit_timeline_button)
        view_controls.addStretch(1)
        self.main_layout.addLayout(view_controls)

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
        self.timeline_canvas.setToolTip(
            "Scroll with the mouse wheel. Middle-drag anywhere to pan, or Shift-drag "
            "empty track space."
        )
        self.timeline_canvas.playhead_changed.connect(self._on_canvas_playhead_changed)
        self.timeline_canvas.clip_edit_requested.connect(self.clip_edit_requested)
        self.timeline_canvas.wheel_scroll_requested.connect(self._scroll_from_wheel)
        self.time_ruler.wheel_scroll_requested.connect(self._scroll_from_wheel)
        self.timeline_canvas.pan_requested.connect(self._scroll_from_mouse_drag)
        self.time_ruler.pan_requested.connect(self._scroll_from_mouse_drag)

        self.workspace_layout.addWidget(self.track_headers, 1)
        self.workspace_layout.addWidget(self.timeline_canvas, 5)

        # Main layout composition
        self.main_layout.addWidget(self.ruler_container)
        self.main_layout.addWidget(self.workspace, 1)

        # Scroll position is measured in pixels so it stays aligned with the ruler.
        scroll_row = QHBoxLayout()
        self.scroll_spacer = QWidget(self)
        self.scroll_spacer.setFixedWidth(240)
        self.horizontal_scroll = QScrollBar(Qt.Orientation.Horizontal, self)
        self.horizontal_scroll.setToolTip(
            "Drag to scroll the timeline. Middle-drag the timeline or ruler to pan."
        )
        scroll_row.addWidget(self.scroll_spacer)
        scroll_row.addWidget(self.horizontal_scroll, 1)
        self.main_layout.addLayout(scroll_row)

        self.zoom_in_button.clicked.connect(lambda: self._zoom(1.25))
        self.zoom_out_button.clicked.connect(lambda: self._zoom(1 / 1.25))
        self.reset_view_button.clicked.connect(self.reset_view)
        self.fit_timeline_button.clicked.connect(self.fit_timeline)
        self.horizontal_scroll.valueChanged.connect(self._on_scroll_changed)

        # Synchronise view settings
        self._update_view()

    def set_timeline(self, timeline: Timeline) -> None:
        """Connect the active Timeline to its child widgets."""

        self.timeline = timeline

        # Send Timeline data to the canvas for Clip rendering
        self.timeline_canvas.set_timeline(timeline)

        # Send Track data to the headers for displaying Track names
        self.track_headers.set_tracks(timeline.tracks)
        self._update_view()

    def refresh_timeline(self) -> None:
        """Redraw the active timeline after an EditCommand has changed it."""
        if self.timeline is not None:
            self.timeline_canvas.set_timeline(self.timeline)
            self.track_headers.set_tracks(self.timeline.tracks)
            self._update_view()

    def set_playhead_position(self, position: float) -> None:
        self.playhead_position = max(0.0, position)
        self.timeline_canvas.set_playhead_position(self.playhead_position)

    def _on_canvas_playhead_changed(self, position: float) -> None:
        self.set_playhead_position(position)
        self.playhead_changed.emit(self.playhead_position)

    def _zoom(self, factor: float) -> None:
        self.pixels_per_second = min(
            1000.0, max(10.0, self.pixels_per_second * factor)
        )
        self.zoom_level_label.setText(f"{self.pixels_per_second:.0f} px/s")
        self._update_view()

    def reset_view(self) -> None:
        self.pixels_per_second = 100.0
        self.scroll_offset = 0.0
        self.zoom_level_label.setText("100 px/s")
        self._update_view()

    def fit_timeline(self) -> None:
        duration = max((clip.timeline_end for track in self.timeline.tracks
                        for clip in track.clips), default=0.0) if self.timeline else 0.0
        self.pixels_per_second = fit_pixels_per_second(
            duration, float(self.timeline_canvas.width())
        )
        self.scroll_offset = 0.0
        self.zoom_level_label.setText(f"{self.pixels_per_second:.1f} px/s")
        self._update_view()

    def _on_scroll_changed(self, value: int) -> None:
        self.scroll_offset = float(value)
        self._update_view()

    def _scroll_from_wheel(self, delta: int) -> None:
        self.horizontal_scroll.setValue(self.horizontal_scroll.value() + delta)

    def _scroll_from_mouse_drag(self, delta: int) -> None:
        self.horizontal_scroll.setValue(self.horizontal_scroll.value() + delta)

    def _update_view(self) -> None:
        duration = 0.0
        if self.timeline is not None:
            duration = max(
                (
                    clip.timeline_end
                    for track in self.timeline.tracks
                    for clip in track.clips
                ),
                default=0.0,
            )
        visible_width = max(0, self.timeline_canvas.width())
        max_scroll = max_scroll_offset(
            duration, self.pixels_per_second, visible_width
        )
        self.scroll_offset = min(max(0.0, self.scroll_offset), float(max_scroll))
        self.horizontal_scroll.setPageStep(visible_width)
        self.horizontal_scroll.setRange(0, max_scroll)
        blocker = QSignalBlocker(self.horizontal_scroll)
        self.horizontal_scroll.setValue(int(self.scroll_offset))
        del blocker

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

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "timeline_canvas"):
            self._update_view()
