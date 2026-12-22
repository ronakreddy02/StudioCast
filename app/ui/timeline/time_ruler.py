from PySide6.QtGui import QPainter, QColor, QPen
from PySide6.QtWidgets import QWidget


class TimeRuler(QWidget):

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        # Leave room for the time labels and tick marks
        self.setMinimumHeight(45)

    def set_view(self, pixels_per_second: float, scroll_offset: float) -> None:
        # Store the same zoom and scroll values as the timeline canvas
        self.pixels_per_second = pixels_per_second
        self.scroll_offset = scroll_offset
        self.update()


    def paintEvent(self, event) -> None:
        # Draw the ruler line, ticks, and sample time labels
        painter = QPainter(self)

        pen = QPen(QColor("white"))
        pen.setWidth(2)
        painter.setPen(pen)

        # Horizontal ruler line
        painter.drawLine(0, 30, 500, 30)

        # Vertical tick marks
        painter.drawLine(50, 20, 50, 30)
        painter.drawLine(100, 20, 100, 30)
        painter.drawLine(150, 20, 150, 30)

        # Time labels
        painter.drawText(40, 15, "00:05")
        painter.drawText(90, 15, "00:10")
        painter.drawText(140, 15, "00:15")

        painter.end()
