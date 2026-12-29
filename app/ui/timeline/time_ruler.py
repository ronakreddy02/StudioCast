from math import floor

from PySide6.QtGui import QMouseEvent, QPainter, QColor, QPen, QWheelEvent
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget
from app.ui.timeline.timeline_coordinates import time_to_pixel


class TimeRuler(QWidget):

    wheel_scroll_requested = Signal(int)
    pan_requested = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setMinimumHeight(45)
        self.pixels_per_second = 100.0
        self.scroll_offset = 0.0
        self._pan_last_x: float | None = None

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.MiddleButton:
            self._pan_last_x = event.position().x()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._pan_last_x is not None:
            current_x = event.position().x()
            self.pan_requested.emit(round(self._pan_last_x - current_x))
            self._pan_last_x = current_x
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._pan_last_x is not None and event.button() == Qt.MouseButton.MiddleButton:
            self._pan_last_x = None
            self.unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def set_view(self, pixels_per_second: float, scroll_offset: float) -> None:
        self.pixels_per_second = pixels_per_second
        self.scroll_offset = scroll_offset
        self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:
        # Keep ruler navigation aligned with the timeline canvas.
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta:
            self.wheel_scroll_requested.emit(-delta)
            event.accept()
            return
        super().wheelEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)

        pen = QPen(QColor("white"))
        pen.setWidth(1)
        painter.setPen(pen)

        # Draw horizontal ruler line
        painter.drawLine(0, 30, self.width(), 30)

        # Calculate visible timeline range
        visible_duration = self.width() / self.pixels_per_second

        # Use 5-second tick intervals
        tick_interval = 5

        first_tick = (
            floor(
                self.scroll_offset / self.pixels_per_second / tick_interval
                ) * tick_interval 
            )

        last_tick = (
            self.scroll_offset / self.pixels_per_second
        ) + visible_duration

        # Draw dynamic ticks and labels
        tick_time = first_tick

        while tick_time <= last_tick:
            x = time_to_pixel(
                tick_time, self.pixels_per_second, self.scroll_offset
            )

            painter.drawLine(int(x), 20, int(x), 30)

            minutes = int(tick_time // 60)
            seconds = int(tick_time % 60)

            label = f"{minutes:02d}:{seconds:02d}"

            label_x = int(x) if x < 15 else int(x) - 15

            painter.drawText(label_x, 15, label)
            
            tick_time += tick_interval

        painter.end()
