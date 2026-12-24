import sys

from PySide6.QtWidgets import QApplication, QMainWindow

from app.ui.timeline.timeline_widget import TimelineWidget
from domain.track import Track


# Start the Qt application for the timeline preview
app = QApplication(sys.argv)

# Set up a window to display the timeline widget
window = QMainWindow()
window.setWindowTitle("StudioCast - Timeline Editor")
window.resize(1100, 400)

# Create the timeline and add sample tracks
timeline_widget = TimelineWidget()

tracks = [
    Track("Video 1"),
    Track("Audio 1"),
    Track("Audio 2"),
]

timeline_widget.track_headers.set_tracks(tracks)

# Show the timeline preview
window.setCentralWidget(timeline_widget)
window.show()

sys.exit(app.exec())
