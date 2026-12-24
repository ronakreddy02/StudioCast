
import sys

from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
)

from app.ui.timeline.timeline_widget import TimelineWidget
from domain.timeline import Timeline
from domain.track import Track
from domain.clip import Clip
from domain.media_asset import MediaAsset


def main() -> None:
    app = QApplication(sys.argv)

    window = QWidget()
    window.setWindowTitle("StudioCast Timeline Test")
    window.resize(1200, 600)

    main_layout = QVBoxLayout(window)

    # Create timeline widget
    timeline = TimelineWidget(window)

    # Create sample domain objects for testing
    media_asset = MediaAsset(
        name="Sample Video",
        source_path="sample.mp4",
        duration=20.0,
    )

    clip = Clip(
        media_asset=media_asset,
        timeline_position=2.0,
        source_in=0.0,
        source_out=5.0,
    )

    clip_1 = Clip(
        media_asset=media_asset,
        timeline_position=3.0,
        source_in=0.0,
        source_out=5.0
    )

    clip_2 = Clip(
        media_asset=media_asset,
        timeline_position=4.0,
        source_in=0.0,
        source_out=5.0
    )

    clip_3 = Clip(
        media_asset=media_asset,
        timeline_position=10.0,
        source_in=5.0,
        source_out=9.0
        )
    
    video_track = Track(name="Video 1")
    video_track.add_clip(clip)
    video_track.add_clip(clip_3)

    video_track_1 = Track(name="Video 2")
    video_track_1.add_clip(clip_1)

    video_track_2 = Track(name="Video 3")
    video_track_2.add_clip(clip_2)

    sample_timeline = Timeline()

    sample_timeline.add_track(video_track)
    sample_timeline.add_track(video_track_1)
    sample_timeline.add_track(video_track_2)

    # Connect sample Timeline to the canvas
    timeline.set_timeline(sample_timeline)

    # Create temporary test controls
    controls_layout = QHBoxLayout()

    zoom_in_button = QPushButton("Zoom In")
    zoom_out_button = QPushButton("Zoom Out")
    scroll_left_button = QPushButton("Scroll Left")
    scroll_right_button = QPushButton("Scroll Right")
    reset_button = QPushButton("Reset View")

    def zoom_in() -> None:
        timeline.pixels_per_second *= 1.25
        timeline._update_view()

    def zoom_out() -> None:
        timeline.pixels_per_second = max(
            10.0,
            timeline.pixels_per_second / 1.25
        )
        timeline._update_view()

    def scroll_left() -> None:
        timeline.scroll_offset = max(
            0.0,
            timeline.scroll_offset - 100
        )
        timeline._update_view()

    def scroll_right() -> None:
        timeline.scroll_offset += 100
        timeline._update_view()

    def reset_view() -> None:
        timeline.pixels_per_second = 100.0
        timeline.scroll_offset = 0.0
        timeline._update_view()

    zoom_in_button.clicked.connect(zoom_in)
    zoom_out_button.clicked.connect(zoom_out)
    scroll_left_button.clicked.connect(scroll_left)
    scroll_right_button.clicked.connect(scroll_right)
    reset_button.clicked.connect(reset_view)

    controls_layout.addWidget(zoom_in_button)
    controls_layout.addWidget(zoom_out_button)
    controls_layout.addWidget(scroll_left_button)
    controls_layout.addWidget(scroll_right_button)
    controls_layout.addWidget(reset_button)

    main_layout.addLayout(controls_layout)
    main_layout.addWidget(timeline)

    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
