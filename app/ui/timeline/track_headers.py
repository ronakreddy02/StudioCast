from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
)

from domain.track import Track


class TrackHeaders(QWidget):

    track_state_change_requested = Signal(object, str, bool)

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

        mute_button = QPushButton("Muted" if track.is_muted else "Mute", row)
        mute_button.setObjectName("trackMuteButton")
        mute_button.setCheckable(True)
        mute_button.setChecked(track.is_muted)
        mute_button.toggled.connect(
            lambda muted, selected_track=track: self._request_track_state(
                selected_track, "muted", muted
            )
        )

        lock_button = QPushButton("Locked" if track.is_locked else "Lock", row)
        lock_button.setObjectName("trackLockButton")
        lock_button.setCheckable(True)
        lock_button.setChecked(track.is_locked)
        lock_button.toggled.connect(
            lambda locked, selected_track=track: self._request_track_state(
                selected_track, "locked", locked
            )
        )

        row_layout.addWidget(track_name)
        row_layout.addWidget(mute_button)
        row_layout.addWidget(lock_button)

        return row

    def _request_track_state(
        self, track: Track, state_name: str, enabled: bool
    ) -> None:
        # Show the current choice while the controller records it in history.
        for row in self.track_rows:
            track_name = row.findChild(QLabel)
            if track_name is None or track_name.text() != track.name:
                continue
            buttons = row.findChildren(QPushButton)
            if state_name == "muted":
                buttons[0].setText("Muted" if enabled else "Mute")
            else:
                buttons[1].setText("Locked" if enabled else "Lock")
            break

        self.track_state_change_requested.emit(track, state_name, enabled)
