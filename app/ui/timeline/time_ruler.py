from math import floor

from PySide6.QtGui import QPainter, QColor, QPen
from PySide6.QtWidgets import QWidget


class TimeRuler(QWidget):

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setMinimumHeight(45)
        self.pixels_per_second = 100.0
        self.scroll_offset = 0.0

    def set_view(self, pixels_per_second: float, scroll_offset: float) -> None:
        self.pixels_per_second = pixels_per_second
        self.scroll_offset = scroll_offset
        self.update()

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
            x = (tick_time * self.pixels_per_second) - self.scroll_offset

            painter.drawLine(int(x), 20, int(x), 30)

            minutes = int(tick_time // 60)
            seconds = int(tick_time % 60)

            label = f"{minutes:02d}:{seconds:02d}"

            label_x = int(x) if x < 15 else int(x) - 15

            painter.drawText(label_x, 15, label)
            
            tick_time += tick_interval

        painter.end()