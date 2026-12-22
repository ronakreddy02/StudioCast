from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPainter, QColor


class TimelineCanvas(QWidget):

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        # Keep the editing area large enough for track rows
        self.setMinimumHeight(300)
        self.setMouseTracking(True)

    def set_view(self, pixels_per_second: float, scroll_offset: float) -> None:
        # Use the view settings shared with the ruler
        self.pixels_per_second = pixels_per_second
        self.scroll_offset = scroll_offset

        self.update()


    def paintEvent(self, event) -> None:
        # Fill the canvas with the timeline background
        painter = QPainter(self)

        # Timeline background
        painter.fillRect(self.rect(), QColor("#252526"))

        painter.end()
