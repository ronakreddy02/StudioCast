import sys

from PySide6.QtWidgets import QApplication, QMainWindow

from app.ui.timeline.timeline_widget import TimelineWidget
from domain.track import Track


app = QApplication(sys.argv)

window = QMainWindow()
window.setWindowTitle("StudioCast - Timeline Editor")
window.resize(1100, 400)

timeline_widget = TimelineWidget()

tracks = [
    Track("Video 1"),
    Track("Audio 1"),
    Track("Audio 2"),
]

timeline_widget.track_headers.set_tracks(tracks)

window.setCentralWidget(timeline_widget)
window.show()

sys.exit(app.exec())