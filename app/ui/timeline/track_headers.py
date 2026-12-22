from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
)

from domain.track import Track


class TrackHeaders(QWidget):

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        # Keep track labels and controls in a fixed-width column
        self.setFixedWidth(240)

        # Main layout
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(2)

        # Container for track rows
        self.rows_container = QWidget(self)

        self.rows_layout = QVBoxLayout(self.rows_container)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(2)

        self.main_layout.addWidget(self.rows_container)
        self.main_layout.addStretch()

        self.track_rows: list[QWidget] = []

    def set_tracks(self, tracks: list[Track]) -> None:

        # Remove old rows before showing the current tracks
        for row in self.track_rows:
            self.rows_layout.removeWidget(row)
            row.deleteLater()

        self.track_rows.clear()

        # Create one header row for each track
        for track in tracks:
            row = self._create_track_row(track)
            self.rows_layout.addWidget(row)
            self.track_rows.append(row)

    def _create_track_row(self, track: Track) -> QWidget:

        # Build the label and controls for one track
        row = QWidget(self.rows_container)
        row_layout = QHBoxLayout(row)

        track_name = QLabel(track.name, row)

        mute_button = QPushButton("Mute", row)
        lock_button = QPushButton("Lock", row)

        row_layout.addWidget(track_name)
        row_layout.addWidget(mute_button)
        row_layout.addWidget(lock_button)

        return row
