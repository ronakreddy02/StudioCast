import ctypes
from app.controllers.hotkey_controller import HotkeyController
from app.ui.window_selector import WindowSelector
from app.ui.region_selector import RegionSelector
from app.controllers.recording_controller import RecordingController

from PySide6.QtCore import QTimer, Qt, Slot, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QMessageBox,
)


class SourceCard(QFrame):
    """Clickable wrapper that lets the whole source card toggle its checkbox."""

    def __init__(self, checkbox):
        super().__init__()
        self.checkbox = checkbox
        self.setObjectName("sourceCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def mousePressEvent(self, event):
        # Clicking the card surface is a shortcut for clicking its checkbox.
        if event.button() == Qt.MouseButton.LeftButton:
            self.checkbox.toggle()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        # Space and Enter make the card usable without a mouse.
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.checkbox.toggle()
            event.accept()
            return
        super().keyPressEvent(event)


class RecordingWindow(QWidget):

    def __init__(self):
        super().__init__()

        self.selected_region = None
        self.selected_window = None
        self.window_selector = None
        self.region_selector = None

        # Window
        self.setWindowTitle("StudioCast")
        self.resize(1180, 780)
        self.setMinimumSize(960, 680)
        self.setObjectName("recordingWindow")

        # Heading
        self.title = QLabel("StudioCast Capture Studio")
        self.title.setObjectName("pageTitle")
        self.title.setWordWrap(True)

        # Recording sources
        self.screen = QCheckBox("Screen")
        self.webcam = QCheckBox("Webcam")
        self.microphone = QCheckBox("Microphone")
        self.system_audio = QCheckBox("System Audio")

        # Recording area
        self.area = QComboBox()
        self.area.addItems(["Full Screen", "Selected Area", "Window"])
        self.area.setMinimumHeight(46)

        # Buttons
        self.record_video = QPushButton("Start Recording")
        self.stop_video = QPushButton("Stop")
        self.pause_button = QPushButton("Pause")
        self.resume_button = QPushButton("Resume")

        self.record_video.setObjectName("primaryButton")
        self.stop_video.setObjectName("stopButton")
        self.pause_button.setObjectName("secondaryButton")
        self.resume_button.setObjectName("secondaryButton")
        for button in (
            self.record_video,
            self.stop_video,
            self.pause_button,
            self.resume_button,
        ):
            button.setMinimumHeight(48)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self.stop_video.setEnabled(False)
        self.pause_button.setEnabled(False)
        self.resume_button.setEnabled(False)

        # Status
        self.status = QLabel("Ready")
        self.status.setObjectName("statusLabel")
        self.timer_label = QLabel("00:00:00")
        self.timer_label.setObjectName("timerLabel")
        self.timer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Variables
        self.is_recording = False
        self.elapsed_time = 0
        self.is_paused = False
        self._capture_failure = None 
        self._close_after_finalization = False
        self._allow_close = False
        self._capture_exclusion_active = False


        # Timers
        self.timer = QTimer(self)
        self.process_monitor_timer = QTimer(self)

        # Controller
        self.controller = RecordingController()

        # Qt Multimedia plays the finalized MP4 inside the studio monitor.
        self.media_player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.media_player.setAudioOutput(self.audio_output)
        self.live_preview_timer = QTimer(self)
        self.live_preview_timer.setInterval(200)

        # Global keyboard shortcuts
        self.hotkeys = HotkeyController()

        self.hotkeys.start_requested.connect(
            self.start_recording
        )

        self.hotkeys.stop_requested.connect(
            self.stop_recording
        )

        self.hotkeys.pause_requested.connect(
            self.pause_recording
        )

        self.hotkeys.resume_requested.connect(
            self.resume_recording
        )

        # Layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Editor-style top bar: compact brand area and a persistent session status.
        header = QHBoxLayout()
        header.setSpacing(14)
        brand_mark = QLabel("SC")
        brand_mark.setObjectName("brandMark")
        brand_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_mark.setFixedSize(44, 44)
        heading_stack = QVBoxLayout()
        heading_stack.setSpacing(2)
        heading_stack.addWidget(self.title)
        subtitle = QLabel("STUDIO  /  RECORDING SESSION")
        subtitle.setObjectName("subtitle")
        heading_stack.addWidget(subtitle)
        header.addWidget(brand_mark)
        header.addLayout(heading_stack, 1)
        header.addWidget(self.status, 0, Qt.AlignmentFlag.AlignRight)
        layout.addLayout(header)

        # Main workspace mirrors a video editor: source controls at left, monitor at right.
        workspace = QHBoxLayout()
        workspace.setSpacing(16)
        source_panel = QFrame()
        source_panel.setObjectName("panel")
        source_panel.setFixedWidth(270)
        source_panel_layout = QVBoxLayout(source_panel)
        source_panel_layout.setContentsMargins(16, 16, 16, 16)
        source_panel_layout.setSpacing(10)
        source_panel_layout.addWidget(self._section_heading(
            "INPUTS", "Choose session sources"
        ))

        source_cards = (
            self._source_card(self.screen, "▣", "Display capture"),
            self._source_card(self.webcam, "◉", "Camera input"),
            self._source_card(self.microphone, "♩", "Voice input"),
            self._source_card(self.system_audio, "♫", "Desktop audio"),
        )
        for card in source_cards:
            source_panel_layout.addWidget(card)

        area_card = QFrame()
        area_card.setObjectName("nestedPanel")
        area_layout = QVBoxLayout(area_card)
        area_layout.setContentsMargins(12, 12, 12, 12)
        area_layout.setSpacing(7)
        area_label = QLabel("CAPTURE AREA")
        area_label.setObjectName("fieldLabel")
        area_layout.addWidget(area_label)
        area_layout.addWidget(self.area)
        source_panel_layout.addWidget(area_card)

        # Webcam composition controls affect only the final screen-plus-camera mix.
        webcam_card = QFrame()
        webcam_card.setObjectName("nestedPanel")
        webcam_layout = QVBoxLayout(webcam_card)
        webcam_layout.setContentsMargins(12, 12, 12, 12)
        webcam_layout.setSpacing(7)
        webcam_heading = QLabel("WEBCAM OVERLAY")
        webcam_heading.setObjectName("fieldLabel")
        webcam_layout.addWidget(webcam_heading)
        self.webcam_size = QComboBox()
        self.webcam_size.addItem("Small · 160 × 120", (160, 120))
        self.webcam_size.addItem("Medium · 240 × 180", (240, 180))
        self.webcam_size.addItem("Large · 320 × 240", (320, 240))
        self.webcam_size.setCurrentIndex(1)
        self.webcam_position = QComboBox()
        self.webcam_position.addItem("Bottom right", "bottom-right")
        self.webcam_position.addItem("Bottom left", "bottom-left")
        self.webcam_position.addItem("Top right", "top-right")
        self.webcam_position.addItem("Top left", "top-left")
        webcam_layout.addWidget(self.webcam_size)
        webcam_layout.addWidget(self.webcam_position)
        source_panel_layout.addWidget(webcam_card)
        source_panel_layout.addStretch(1)
        workspace.addWidget(source_panel)

        monitor_column = QVBoxLayout()
        monitor_column.setSpacing(14)
        monitor_toolbar = QHBoxLayout()
        monitor_title = QLabel("PROGRAM MONITOR")
        monitor_title.setObjectName("sectionTitle")
        monitor_toolbar.addWidget(monitor_title)
        monitor_toolbar.addStretch(1)
        self.monitor_mode = QLabel("IDLE")
        self.monitor_mode.setObjectName("monitorBadge")
        monitor_toolbar.addWidget(self.monitor_mode)
        monitor_column.addLayout(monitor_toolbar)

        preview = QFrame()
        preview.setObjectName("previewCanvas")
        preview_layout = QVBoxLayout(preview)
        preview_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_icon = QLabel("▣")
        preview_icon.setObjectName("previewIcon")
        preview_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_title = QLabel("STUDIOCAST MONITOR")
        preview_title.setObjectName("previewTitle")
        preview_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_hint = QLabel("Live source preview will appear here when available.")
        preview_hint.setObjectName("previewHint")
        preview_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_layout.addWidget(preview_icon)
        preview_layout.addWidget(preview_title)
        preview_layout.addWidget(preview_hint)
        self.preview_stack = QStackedWidget()
        self.preview_stack.addWidget(preview)
        self.live_preview_label = QLabel("Waiting for screen capture…")
        self.live_preview_label.setObjectName("livePreview")
        self.live_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.live_preview_label.setMinimumSize(320, 220)
        self.preview_stack.addWidget(self.live_preview_label)
        self.video_widget = QVideoWidget()
        self.preview_stack.addWidget(self.video_widget)
        self.media_player.setVideoOutput(self.video_widget)
        monitor_column.addWidget(self.preview_stack, 1)

        playback_controls = QHBoxLayout()
        self.playback_button = QPushButton("▶  Play saved recording")
        self.playback_button.setObjectName("secondaryButton")
        self.playback_button.setEnabled(False)
        self.playback_position = QSlider(Qt.Orientation.Horizontal)
        self.playback_position.setRange(0, 0)
        playback_controls.addWidget(self.playback_button)
        playback_controls.addWidget(self.playback_position, 1)
        monitor_column.addLayout(playback_controls)

        # The monitor footer emphasizes timecode and active capture lanes like an editor.
        session_card = QFrame()
        session_card.setObjectName("sessionCard")
        session_layout = QHBoxLayout(session_card)
        session_layout.setContentsMargins(16, 12, 16, 12)
        session_layout.setSpacing(14)
        timer_caption = QLabel("SESSION")
        timer_caption.setObjectName("eyebrow")
        session_layout.addWidget(timer_caption)
        session_layout.addWidget(self.timer_label)
        session_layout.addStretch(1)
        self.active_sources_label = QLabel("NO INPUTS ARMED")
        self.active_sources_label.setObjectName("activeSources")
        session_layout.addWidget(self.active_sources_label)
        monitor_column.addWidget(session_card)
        workspace.addLayout(monitor_column, 1)
        layout.addLayout(workspace, 1)

        # Transport controls remain familiar, with Start as the clear primary action.
        controls = QHBoxLayout()
        controls.setSpacing(8)
        controls.addWidget(self.record_video, 2)
        controls.addWidget(self.pause_button, 1)
        controls.addWidget(self.resume_button, 1)
        controls.addWidget(self.stop_video, 1)
        layout.addLayout(controls)

        footer = QLabel("STUDIOCAST  •  Independent capture sources  •  Auto-save on stop")
        footer.setObjectName("footerText")
        layout.addWidget(footer, 0, Qt.AlignmentFlag.AlignRight)

        self.setStyleSheet(self._dashboard_styles())

        # Signal connections
        self.timer.timeout.connect(self.update_timer)

        self.process_monitor_timer.timeout.connect(
            self.controller.check_processes
        )

        self.record_video.clicked.connect(self.start_recording)
        self.stop_video.clicked.connect(self.stop_recording)
        self.pause_button.clicked.connect(self.pause_recording)
        self.resume_button.clicked.connect(self.resume_recording)

        self.controller.finalization_finished.connect(
            self.on_finalization_finished
        )
        self.controller.process_failed.connect(
            self.on_process_failed
        )

        # Keep the visible card highlight synchronized with each checkbox.
        for checkbox in (self.screen, self.webcam, self.microphone, self.system_audio):
            checkbox.toggled.connect(self._update_source_card)
        self.area.currentTextChanged.connect(self._on_area_changed)
        self.live_preview_timer.timeout.connect(self._update_live_preview)
        self.playback_button.clicked.connect(self._toggle_playback)
        self.media_player.playbackStateChanged.connect(self._on_playback_state_changed)
        self.media_player.positionChanged.connect(self.playback_position.setValue)
        self.media_player.durationChanged.connect(self._on_media_duration_changed)
        self.playback_position.sliderMoved.connect(self.media_player.setPosition)
        self.media_player.errorOccurred.connect(self._on_media_error)
        self._set_status("Ready", "ready")
        self._refresh_input_summary()
        self.webcam.toggled.connect(self._update_webcam_controls)
        self.webcam_size.currentIndexChanged.connect(self._apply_webcam_settings)
        self.webcam_position.currentIndexChanged.connect(self._apply_webcam_settings)
        self._update_webcam_controls(self.webcam.isChecked())
        self._apply_webcam_settings()

    @staticmethod
    def _section_heading(title, description):
        heading = QWidget()
        layout = QVBoxLayout(heading)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")
        description_label = QLabel(description)
        description_label.setObjectName("helperText")
        layout.addWidget(title_label)
        layout.addWidget(description_label)
        return heading

    @staticmethod
    def _source_card(checkbox, symbol, description):

        card = SourceCard(checkbox)
        card.setAccessibleName(f"{checkbox.text()} recording source")
        card.setAccessibleDescription(description)

        card.setMinimumHeight(72)

        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QHBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)
        icon = QLabel(symbol)
        icon.setObjectName("sourceIcon")
        icon.setFixedWidth(24)
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignVCenter)
        checkbox.setObjectName("sourceCheck")
        checkbox.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        checkbox.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        source_text = QVBoxLayout()
        source_text.setSpacing(2)
        source_text.addWidget(checkbox)
        helper = QLabel(description)
        helper.setObjectName("helperText")
        helper.setWordWrap(True)
        source_text.addWidget(helper)
        layout.addLayout(source_text, 1)

        # Store the checkbox on the card so selection changes can update its style.
        checkbox.setProperty("sourceCard", card)
        card.setProperty("selected", checkbox.isChecked())

        return card

    @Slot(bool)
    def _update_source_card(self, checked):
        checkbox = self.sender()
        if checkbox is None:
            return
        card = checkbox.property("sourceCard")
        if card is not None:
            card.setProperty("selected", checked)
            # Re-polish so Qt reapplies the stylesheet's selected-card rule.
            card.style().unpolish(card)
            card.style().polish(card)
        self._refresh_input_summary()

    def _refresh_input_summary(self):
        """Reflect armed recording sources in the monitor footer."""
        if not hasattr(self, "active_sources_label"):
            return
        active = [
            checkbox.text().upper()
            for checkbox in (self.screen, self.webcam, self.microphone, self.system_audio)
            if checkbox.isChecked()
        ]
        self.active_sources_label.setText("  /  ".join(active) if active else "NO INPUTS ARMED")
        current_state = self.status.property("state")
        if current_state == "recording":
            self.monitor_mode.setText("REC")
        elif current_state == "paused":
            self.monitor_mode.setText("PAUSED")
        else:
            self.monitor_mode.setText("ARMED" if active else "IDLE")

    @Slot(bool)
    def _update_webcam_controls(self, enabled):
        self.webcam_size.setEnabled(enabled)
        self.webcam_position.setEnabled(enabled)

    def _apply_webcam_settings(self, *_):
        # Store simple UI choices on the media wrapper for final FFmpeg composition.
        self.controller.wrapper.webcam_overlay_size = self.webcam_size.currentData()
        self.controller.wrapper.webcam_overlay_position = self.webcam_position.currentData()

    def _update_live_preview(self):
        # Windows capture affinity excludes this app from the sampled desktop without
        # hiding or flashing the StudioCast window.
        if not self.is_recording or not self.screen.isChecked():
            return
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        region = self.selected_region or self.selected_window
        if region:
            pixmap = screen.grabWindow(
                0, region["x"], region["y"], region["width"], region["height"]
            )
        else:
            pixmap = screen.grabWindow(0)
        if not pixmap.isNull():
            self.live_preview_label.setPixmap(
                pixmap.scaled(
                    self.live_preview_label.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            self.preview_stack.setCurrentWidget(self.live_preview_label)

    def _set_capture_exclusion(self, exclude):
        """Ask Windows to omit StudioCast from screen-capture surfaces while recording."""
        user32 = ctypes.windll.user32
        set_affinity = user32.SetWindowDisplayAffinity
        set_affinity.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        set_affinity.restype = ctypes.c_bool
        affinity = 0x11 if exclude else 0x00  # EXCLUDEFROMCAPTURE / NONE
        try:
            applied = bool(set_affinity(ctypes.c_void_p(int(self.winId())), affinity))
        except (AttributeError, OSError):
            applied = False
        self._capture_exclusion_active = exclude and applied
        return applied

    def _open_saved_recording(self):
        # Finalization keeps the MP4 at the session folder's final.mp4 path.
        session_folder = self.controller.wrapper.session_folder
        if session_folder is None:
            return
        video_path = session_folder / "final.mp4"
        if not video_path.is_file():
            return
        self.media_player.setSource(QUrl.fromLocalFile(str(video_path.resolve())))
        self.preview_stack.setCurrentWidget(self.video_widget)
        self.playback_button.setEnabled(True)
        self.playback_button.setText("❚❚  Pause playback")
        self.media_player.play()

    def _toggle_playback(self):
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
        else:
            self.media_player.play()

    @Slot(QMediaPlayer.PlaybackState)
    def _on_playback_state_changed(self, state):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.playback_button.setText("❚❚  Pause playback")
        else:
            self.playback_button.setText("▶  Play saved recording")

    @Slot(int)
    def _on_media_duration_changed(self, duration):
        self.playback_position.setRange(0, duration)

    @Slot(QMediaPlayer.Error, str)
    def _on_media_error(self, error, message):
        if error != QMediaPlayer.Error.NoError:
            self._set_status(f"Could not play saved video: {message}", "error")

    @Slot(str)
    def _on_area_changed(self, area_name):
        # A previous region/window choice should never silently apply to a new mode.
        self.selected_region = None
        self.selected_window = None
        if area_name == "Selected Area":
            self._set_status("Choose a screen region before recording.", "ready")
        elif area_name == "Window":
            self._set_status("Choose a window before recording.", "ready")
        else:
            self._set_status("Ready", "ready")

    def _set_status(self, message, state="ready"):
        """Update status text and its semantic style state in one place."""
        self.status.setText(message)
        self.status.setProperty("state", state)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        if hasattr(self, "monitor_mode"):
            if state == "recording":
                self.monitor_mode.setText("REC")
            elif state == "paused":
                self.monitor_mode.setText("PAUSED")
            else:
                armed = any(checkbox.isChecked() for checkbox in (
                    self.screen, self.webcam, self.microphone, self.system_audio
                ))
                self.monitor_mode.setText("ARMED" if armed else "IDLE")

    @staticmethod
    def _dashboard_styles():
        return """
            QWidget#recordingWindow {
                background: #0b0f16;
                color: #e5eaf3;
                font-family: "Segoe UI", "Arial", sans-serif;
                font-size: 10pt;
            }
            QLabel#brandMark {
                background: #6d5dfc;
                border-radius: 12px;
                color: white;
                font-size: 13pt;
                font-weight: 800;
            }
            QLabel#pageTitle {
                color: #f4f6fb;
                font-size: 17pt;
                font-weight: 700;
            }
            QLabel#subtitle, QLabel#helperText, QLabel#footerText, QLabel#previewHint {
                color: #8792a5;
                font-size: 8.5pt;
            }
            QLabel#sectionTitle, QLabel#fieldLabel {
                color: #dce3ef;
                font-size: 10pt;
                font-weight: 700;
            }
            QFrame#panel, QFrame#sessionCard {
                background: #121925;
                border: 1px solid #222d3c;
                border-radius: 12px;
            }
            QFrame#nestedPanel {
                background: #0e141e;
                border: 1px solid #263244;
                border-radius: 9px;
            }
            QFrame#sourceCard {
                background: #171f2c;
                border: 1px solid #273347;
                border-radius: 9px;
            }
            QFrame#sourceCard:hover { border-color: #7468ff; background: #1b2534; }
            QFrame#sourceCard[selected="true"] {
                border: 1px solid #766bff;
                background: #211f3a;
            }
            QFrame#previewCanvas {
                background: #080b11;
                border: 1px solid #273244;
                border-radius: 12px;
            }
            QLabel#sourceIcon {
                color: #8b80ff;
                font-size: 15pt;
                font-weight: 700;
            }
            QCheckBox#sourceCheck {
                color: #e3e8f1;
                font-size: 10pt;
                font-weight: 600;
                spacing: 8px;
            }
            QCheckBox#sourceCheck::indicator {
                width: 15px;
                height: 15px;
                border: 1px solid #4a5870;
                border-radius: 4px;
                background: #111824;
            }
            QCheckBox#sourceCheck::indicator:checked {
                background: #6d5dfc;
                border-color: #8d82ff;
            }
            QComboBox {
                background: #171f2c;
                border: 1px solid #303c50;
                border-radius: 7px;
                color: #e1e7f0;
                padding: 0 10px;
                font-size: 9pt;
            }
            QComboBox:focus { border: 1px solid #766bff; }
            QComboBox::drop-down { border: 0; width: 34px; }
            QComboBox QAbstractItemView {
                background: #171f2c;
                border: 1px solid #303c50;
                color: #e1e7f0;
                selection-background-color: #302d55;
                selection-color: #ffffff;
                outline: 0;
                padding: 4px;
            }
            QLabel#eyebrow {
                color: #8591a5;
                font-size: 8pt;
                font-weight: 700;
                letter-spacing: 1px;
            }
            QLabel#timerLabel {
                color: #f2f5fa;
                font-family: "Consolas", "Courier New", monospace;
                font-size: 22pt;
                font-weight: 700;
            }
            QLabel#statusLabel {
                background: #1b2432;
                border: 1px solid #2c3849;
                border-radius: 8px;
                color: #aeb9ca;
                font-size: 8pt;
                font-weight: 650;
                padding: 6px 10px;
            }
            QLabel#statusLabel[state="recording"] { background: #142a23; border-color: #285b43; color: #65d99b; }
            QLabel#statusLabel[state="paused"] { background: #302718; border-color: #67502b; color: #e6bd63; }
            QLabel#statusLabel[state="error"] { background: #321d24; border-color: #66303b; color: #ff8995; }
            QLabel#monitorBadge, QLabel#activeSources {
                background: #1a2432;
                border: 1px solid #2d3a4d;
                border-radius: 6px;
                color: #aebbd0;
                font-size: 8pt;
                font-weight: 700;
                padding: 5px 9px;
            }
            QLabel#previewIcon { color: #59677c; font-size: 34pt; }
            QLabel#previewTitle { color: #aeb9ca; font-size: 11pt; font-weight: 700; letter-spacing: 2px; }
            QLabel#livePreview { background: #080b11; color: #8792a5; }
            QSlider::groove:horizontal { height: 4px; background: #303b4e; border-radius: 2px; }
            QSlider::sub-page:horizontal { background: #766bff; border-radius: 2px; }
            QSlider::handle:horizontal { width: 12px; margin: -5px 0; background: #e4e8f2; border-radius: 6px; }
            QPushButton {
                border: 1px solid #303b4e;
                border-radius: 8px;
                font-size: 9pt;
                font-weight: 650;
                padding: 0 12px;
            }
            QPushButton#primaryButton {
                background: #6d5dfc;
                border-color: #7e70ff;
                color: #ffffff;
            }
            QPushButton#primaryButton:hover { background: #5b4be7; }
            QPushButton#stopButton {
                background: #2b1b22;
                border-color: #57303b;
                color: #ff9aa5;
            }
            QPushButton#stopButton:hover:enabled { background: #3b222b; }
            QPushButton#secondaryButton {
                background: #1b2432;
                color: #d0d8e5;
            }
            QPushButton#secondaryButton:hover:enabled { background: #263246; }
            QPushButton:disabled {
                background: #141b26;
                border-color: #222d3c;
                color: #5e6a7d;
            }
            QLabel#footerText { color: #687589; font-size: 8pt; }
        """

    def update_timer(self):
        self.elapsed_time += 1

        hours, remainder = divmod(self.elapsed_time, 3600)
        minutes, seconds = divmod(remainder, 60)

        self._set_status("Recording...", "recording")
        self.timer_label.setText(
            f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        )

    def start_recording(self):

        if self.is_recording or self.controller.is_finalizing:
            print("Recording or finalization already in progress")
            return

        record_screen = self.screen.isChecked()
        record_webcam = self.webcam.isChecked()
        record_microphone = self.microphone.isChecked()
        record_system_audio = self.system_audio.isChecked()

        if not any((
            record_screen,
            record_webcam,
            record_microphone,
            record_system_audio
        )):
            self._set_status("Select at least one recording source.", "error")
            print("No recording source selected")
            return

        area = self.area.currentText()

        # Select the region to record
        if area == "Selected Area":
            self.selected_window = None

            if self.selected_region is None:
                self._set_status("Select the screen region to record.", "ready")
                self.select_region()
                return

            region = self.selected_region

        elif area == "Window":
            self.selected_region = None

            if self.selected_window is None:
                self._set_status("Select the window to record.", "ready")
                self.select_window()
                return

            region = self.selected_window

        else:
            # Use the full display
            self.selected_region = None
            self.selected_window = None

            user32 = ctypes.windll.user32
            region = {
                "x": 0,
                "y": 0,
                "width": user32.GetSystemMetrics(0),
                "height": user32.GetSystemMetrics(1),
            }

        # Check devices, disk space, and the session folder
        preflight = self.controller.preflight_recording(
            record_screen,
            record_webcam,
            record_microphone,
            record_system_audio
        )

        if preflight["error"]:
            self._set_status(preflight["error"], "error")
            return

        if preflight["warning"]:
            answer = QMessageBox.warning(
                self,
                "Low disk space",
                preflight["warning"],
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )

            if answer != QMessageBox.StandardButton.Yes:
                self._set_status("Recording cancelled.", "ready")
                return
        # Start recording
        self._capture_failure = None

        # Exclude the control window before FFmpeg starts desktop capture so the
        # preview and resulting screen recording do not show recursive controls.
        if record_screen:
            self._set_capture_exclusion(True)
        
        self._set_status(
            "Preparing sources... start playback when Recording appears.", "ready"
        )

        QApplication.processEvents()
        result = self.controller.start(
            record_screen,
            record_webcam,
            record_microphone,
            record_system_audio,
            region=region
        )

        if result is not True:
            if self._capture_exclusion_active:
                self._set_capture_exclusion(False)
            self._set_status(
                self.controller.wrapper.start_error
                or "Could not start recording.", "error"
            )
            return

        self.is_recording = True
        self.is_paused = False
        self.elapsed_time = 0

        self.timer_label.setText("00:00:00")
        self.timer.start(1000)
        self.process_monitor_timer.start(1000)
        # Start preview sampling only after capture sources have started.
        if record_screen:
            self.live_preview_timer.start()

        self._set_status("Recording...", "recording")
        self.record_video.setEnabled(False)
        self.stop_video.setEnabled(True)
        self.pause_button.setEnabled(True)
        self.resume_button.setEnabled(False)

    def select_region(self):
        self.region_selector = RegionSelector()

        self.region_selector.region_selected.connect(
            self.on_region_selected
        )

    def on_region_selected(self, region):
        self.selected_region = region
        print("Selected region:", self.selected_region)

        # Start recording after the user selects the region
        self.start_recording()

    def select_window(self):
        self.window_selector = WindowSelector()

        self.window_selector.window_selected.connect(
            self.on_window_selected
        )

        self.window_selector.show()
        self.window_selector.raise_()
        self.window_selector.activateWindow()

    def on_window_selected(self, region):
        self.selected_window = region

        print("Selected window region:", region)

        # Start recording after the user selects the window
        self.start_recording()

    def stop_recording(self):

        if not self.is_recording:
            return

        self._set_status("Stopping recording...", "ready")
        self.stop_video.setEnabled(False)
        self.pause_button.setEnabled(False)
        self.resume_button.setEnabled(False)

        # Stop the recording timer
        self.timer.stop()
        self.process_monitor_timer.stop()
        self.live_preview_timer.stop()
        self.media_player.stop()

        # Prevent another Stop request while capture shuts down
        self.is_recording = False

        # Start background finalization through the controller
        result = self.controller.stop()

        if result is not True:
            self._set_status("Could not start finalization.", "error")
            self.record_video.setEnabled(True)
            self.timer_label.setText("00:00:00")

    @Slot(bool)
    def on_finalization_finished(self, result):

        if self._capture_failure:
            if result:
                self._set_status(
                    f"{self._capture_failure} Other captured files were finalized.", "error"
                )
            else:
                self._set_status(
                    f"{self._capture_failure} Finalization also failed; temporary files were kept.",
                    "error",
                )
            self._capture_failure = None

        elif result and self.controller.wrapper.duration_warning:
            self._set_status(
                "Recording saved, but "
                f"{self.controller.wrapper.duration_warning}", "ready"
            )


        elif result:

            self._set_status("Recording saved successfully.", "ready")

        else:

            self._set_status(
                "Finalization failed. Temporary files kept for recovery.", "error"
            )

        self.timer_label.setText("00:00:00")

        if result:
            self._open_saved_recording()

        if self._capture_exclusion_active:
            self._set_capture_exclusion(False)

        self.record_video.setEnabled(True)
        self.stop_video.setEnabled(False)
        self.pause_button.setEnabled(False)
        self.resume_button.setEnabled(False)

        self.is_recording = False
        self.is_paused = False

        if self._close_after_finalization:
            self._close_after_finalization = False
            self._allow_close = True
            QTimer.singleShot(0, self.close)

    @Slot(str, str)
    def on_process_failed(self, source, message):
        self.process_monitor_timer.stop()
        source_name = source.replace("_", " ").title()
        self._capture_failure = f"{source_name} capture failed: {message}"
        self.stop_recording()

    def pause_recording(self):

        if not self.is_recording or self.is_paused:
            return

        self.controller.pause_recording()
        self.is_paused = True

        self.timer.stop()
        self.process_monitor_timer.stop()
        self._set_status("Paused", "paused")

        self.pause_button.setEnabled(False)
        self.resume_button.setEnabled(True)

    def resume_recording(self):

        if not self.is_recording or not self.is_paused:
            return

        try:
            resumed = self.controller.resume_recording()
        except Exception as error:
            self._set_status(f"Could not resume capture: {error}", "error")
            return

        if resumed is False:
            self._set_status(
                self.controller.wrapper.start_error
                or "Capture sources could not resume.", "error"
            )
            return

        self.is_paused = False

        self.timer.start(1000)
        self.process_monitor_timer.start(1000)
        if self.screen.isChecked():
            self.live_preview_timer.start()
        self._set_status("Recording...", "recording")

        self.pause_button.setEnabled(True)
        self.resume_button.setEnabled(False)

    def closeEvent(self, event):
        if self._allow_close:
            event.accept()
            return

        if hasattr(self, "hotkeys"):
            self.hotkeys.stop()
        self.live_preview_timer.stop()
        self.media_player.stop()

        controller = getattr(self, "controller", None)

        if self.is_recording:
            self._close_after_finalization = True
            event.ignore()
            self.stop_recording()
            return

        if controller is not None and controller.is_finalizing:
            self._close_after_finalization = True
            self._set_status("Finishing recording before closing...", "ready")
            event.ignore()
            return

        event.accept()
