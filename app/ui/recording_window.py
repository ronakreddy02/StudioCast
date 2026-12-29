import ctypes
import json

from pathlib import Path
from app.controllers.hotkey_controller import HotkeyController
from app.controllers.media_job_controller import MediaJobController
from app.controllers.project_controller import ProjectController
from app.ui.window_selector import WindowSelector
from app.ui.region_selector import RegionSelector
from app.controllers.recording_controller import RecordingController
from media.background_jobs import MediaJob, MediaJobInfo, MediaJobType
from domain.media_asset import MediaAsset
from domain.clip import Clip
from domain.timeline import Timeline
from domain.track import Track
from app.ui.timeline.timeline_widget import TimelineWidget
from editing import (
    CommandGroup,
    CommandHistory,
    DeleteClipWithGapCommand,
    EditCommand,
    MoveClipCommand,
    MoveClipToTrackCommand,
    RippleDeleteCommand,
    SplitClipCommand,
    SetTrackLockCommand,
    SetTrackMuteCommand,
    TrimClipCommand,
)
from media.timeline_renderer import render_timeline

from PySide6.QtCore import QTimer, Qt, Slot, QUrl, QObject, QThread, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtMultimedia import (
    QAudioOutput,
    QCamera,
    QMediaCaptureSession,
    QMediaDevices,
    QMediaPlayer,
)

from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSlider,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QMessageBox,
    QFileDialog,
    QInputDialog,
    QTreeWidget,
    QTreeWidgetItem,
    QMenu,
    QScrollArea,
)


class _TimelineRenderWorker(QObject):
    finished = Signal(bool, str, object)

    def __init__(self, ffmpeg_path, source_path, output_path, ranges, mute_audio):
        super().__init__()
        self.ffmpeg_path = ffmpeg_path
        self.source_path = source_path
        self.output_path = output_path
        self.ranges = ranges
        self.mute_audio = mute_audio

    @Slot()
    def run(self) -> None:
        try:
            render_timeline(
                self.ffmpeg_path,
                self.source_path,
                self.output_path,
                self.ranges,
                self.mute_audio,
            )
        except (OSError, RuntimeError, ValueError) as error:
            self.finished.emit(False, str(error), self.output_path)
        else:
            self.finished.emit(True, "", self.output_path)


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
        self.setMinimumSize(960, 680)
        self.setObjectName("recordingWindow")
        self.showMaximized()

        # Heading
        self.title = QLabel("StudioCast")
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
        self.area.setMinimumHeight(36)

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
            button.setMinimumHeight(40)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.record_video.setToolTip("Start recording · Ctrl+Alt+R")
        self.stop_video.setToolTip("Stop recording · Ctrl+Alt+S")
        self.pause_button.setToolTip("Pause recording · Ctrl+Alt+P")
        self.resume_button.setToolTip("Resume recording · Ctrl+Alt+U")

        self.stop_video.setEnabled(False)
        self.pause_button.setEnabled(False)
        self.resume_button.setEnabled(False)

        # Status
        self.status = QLabel("Ready")
        self.status.setObjectName("statusLabel")
        self.media_job_status = QLabel("")
        self.media_job_status.setObjectName("mediaJobStatus")
        self.media_job_progress = QProgressBar()
        self.media_job_progress.setObjectName("mediaJobProgress")
        self.media_job_progress.setRange(0, 100)
        self.media_job_status.hide()
        self.media_job_progress.hide()
        self.media_jobs = []
        self._submitted_media_jobs = set()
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
        self._review_preparation_active = False
        self._review_probe_complete = False
        self._review_preparation_path: Path | None = None
        self._review_required_job_ids: set[object] = set()


        # Timers
        self.timer = QTimer(self)
        self.process_monitor_timer = QTimer(self)

        # Controller
        self.controller = RecordingController()
        self.project_controller = ProjectController(self)
        self.media_job_controller = MediaJobController(self)
        self.media_job_controller.job_updated.connect(self._on_media_job_updated)
        self.command_history = CommandHistory()
        self.review_timeline = None

        self.timeline_widget = TimelineWidget(self)
        self.timeline_widget.set_timeline(
            self.project_controller.project.timeline
        )

        # Qt Multimedia plays the finalized MP4 inside the studio monitor and
        # supplies a live camera view before recording begins.
        self.media_player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.media_player.setAudioOutput(self.audio_output)
        self.transport_direction = 0
        self.transport_timer = QTimer(self)
        self.transport_timer.setInterval(100)
        self.transport_timer.timeout.connect(self._step_transport)
        self.live_preview_timer = QTimer(self)
        self.live_preview_timer.setInterval(200)
        self.layout_timer = QTimer(self)
        self.layout_timer.setInterval(150)
        self.layout_timer.timeout.connect(self._record_capture_layout_state)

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

        # Keep the header compact, like a conventional desktop editing application.
        header = QHBoxLayout()
        header.setSpacing(14)
        heading_stack = QVBoxLayout()
        heading_stack.setSpacing(2)
        heading_stack.addWidget(self.title)
        self.workspace_title = QLabel("Recorder")
        self.workspace_title.setObjectName("subtitle")
        heading_stack.addWidget(self.workspace_title)
        header.addLayout(heading_stack, 1)
        self.new_project_button = QPushButton("New project")
        self.open_project_button = QPushButton("Open")
        self.save_project_button = QPushButton("Save")
        self.import_media_button = QPushButton("Import media")
        import_menu = QMenu(self.import_media_button)
        import_files_action = import_menu.addAction("Import media files…")
        import_session_action = import_menu.addAction("Import recorded session…")
        self.import_media_button.setMenu(import_menu)
        for button in (self.new_project_button, self.open_project_button,
                self.save_project_button, self.import_media_button):
            button.setObjectName("secondaryButton")
            header.addWidget(button)
        header.addWidget(self.status, 0, Qt.AlignmentFlag.AlignRight)
        layout.addLayout(header)

        # Keep the recording controls and editing tools on separate pages.
        self.workspace_stack = QStackedWidget(self)
        self.recording_workspace = QWidget(self.workspace_stack)
        recording_layout = QVBoxLayout(self.recording_workspace)
        recording_layout.setContentsMargins(0, 0, 0, 0)
        recording_layout.setSpacing(12)
        self.editing_workspace = QWidget(self.workspace_stack)
        editing_layout = QVBoxLayout(self.editing_workspace)
        editing_layout.setContentsMargins(0, 0, 0, 0)
        editing_layout.setSpacing(12)
        self.workspace_stack.addWidget(self.recording_workspace)
        self.workspace_stack.addWidget(self.editing_workspace)
        layout.addWidget(self.workspace_stack, 1)

        # The source list and paired previews use a familiar recorder layout.
        workspace = QHBoxLayout()
        workspace.setSpacing(16)
        source_panel = QFrame()
        source_panel.setObjectName("panel")
        source_panel.setMinimumWidth(270)
        source_panel_layout = QVBoxLayout(source_panel)
        source_panel_layout.setContentsMargins(16, 16, 16, 16)
        source_panel_layout.setSpacing(10)
        source_panel_layout.addWidget(self._section_heading(
            "Recording sources", "Select what to capture"
        ))

        source_cards = (
            self._source_card(self.screen, "Display capture"),
            self._source_card(self.webcam, "Camera input"),
            self._source_card(self.microphone, "Microphone input"),
            self._source_card(self.system_audio, "Computer audio"),
        )
        for card in source_cards:
            source_panel_layout.addWidget(card)

        area_card = QFrame()
        area_card.setObjectName("nestedPanel")
        area_layout = QVBoxLayout(area_card)
        area_layout.setContentsMargins(12, 12, 12, 12)
        area_layout.setSpacing(7)
        area_label = QLabel("Capture area")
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
        webcam_heading = QLabel("Webcam overlay")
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
        source_scroll = QScrollArea()
        source_scroll.setFrameShape(QFrame.Shape.NoFrame)
        source_scroll.setWidgetResizable(True)
        source_scroll.setFixedWidth(286)
        source_scroll.setWidget(source_panel)
        workspace.addWidget(source_scroll)

        monitor_column = QVBoxLayout()
        monitor_column.setSpacing(14)
        monitor_toolbar = QHBoxLayout()
        monitor_title = QLabel("Preview")
        monitor_title.setObjectName("sectionTitle")
        monitor_toolbar.addWidget(monitor_title)
        monitor_toolbar.addStretch(1)
        self.monitor_mode = QLabel("Idle")
        self.monitor_mode.setObjectName("monitorBadge")
        monitor_toolbar.addWidget(self.monitor_mode)
        monitor_column.addLayout(monitor_toolbar)

        preview = QWidget()
        preview_layout = QHBoxLayout(preview)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        preview_layout.setSpacing(12)

        self.screen_preview_panel = QFrame()
        self.screen_preview_panel.setObjectName("previewCanvas")
        screen_preview_layout = QVBoxLayout(self.screen_preview_panel)
        screen_preview_layout.setContentsMargins(10, 8, 10, 10)
        screen_preview_layout.setSpacing(6)
        screen_preview_header = QHBoxLayout()
        screen_preview_title = QLabel("Screen")
        screen_preview_title.setObjectName("previewTitle")
        self.screen_preview_state = QLabel("Primary display")
        self.screen_preview_state.setObjectName("previewHint")
        screen_preview_header.addWidget(screen_preview_title)
        screen_preview_header.addStretch(1)
        screen_preview_header.addWidget(self.screen_preview_state)
        screen_preview_layout.addLayout(screen_preview_header)
        self.live_preview_label = QLabel("Screen preview is off")
        self.live_preview_label.setObjectName("livePreview")
        self.live_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.live_preview_label.setMinimumSize(260, 180)
        self.live_preview_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        screen_preview_layout.addWidget(self.live_preview_label, 1)
        preview_layout.addWidget(self.screen_preview_panel, 3)

        self.camera_preview_panel = QFrame()
        self.camera_preview_panel.setObjectName("previewCanvas")
        camera_preview_layout = QVBoxLayout(self.camera_preview_panel)
        camera_preview_layout.setContentsMargins(10, 8, 10, 10)
        camera_preview_layout.setSpacing(6)
        camera_preview_header = QHBoxLayout()
        camera_preview_title = QLabel("Webcam")
        camera_preview_title.setObjectName("previewTitle")
        self.camera_preview_state = QLabel("Camera off")
        self.camera_preview_state.setObjectName("previewHint")
        camera_preview_header.addWidget(camera_preview_title)
        camera_preview_header.addStretch(1)
        camera_preview_header.addWidget(self.camera_preview_state)
        camera_preview_layout.addLayout(camera_preview_header)
        self.camera_preview = QVideoWidget()
        self.camera_preview.setMinimumSize(200, 180)
        self.camera_preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        camera_preview_layout.addWidget(self.camera_preview, 1)
        preview_layout.addWidget(self.camera_preview_panel, 2)

        self.preview_stack = QStackedWidget()
        self.preview_stack.addWidget(preview)
        self.video_widget = QVideoWidget(self.editing_workspace)
        self.media_player.setVideoOutput(self.video_widget)

        self.camera = None
        self.camera_session = QMediaCaptureSession(self)
        self.camera_session.setVideoOutput(self.camera_preview)
        self._start_camera_preview()
        monitor_column.addWidget(self.preview_stack, 1)

        # Keep finished recording playback beside its editing timeline.
        review_heading = QLabel("Recording review")
        review_heading.setObjectName("sectionTitle")
        editing_layout.addWidget(review_heading)
        self.video_widget.setMinimumSize(320, 220)
        self.video_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        editing_layout.addWidget(self.video_widget, 2)

        playback_controls = QHBoxLayout()
        self.playback_button = QPushButton("▶ Play saved recording")
        self.playback_button.setObjectName("secondaryButton")
        self.playback_button.setEnabled(False)
        self.save_recording_button = QPushButton("Save Recording")
        self.save_recording_button.setObjectName("primaryButton")
        self.save_recording_button.hide()
        self.delete_session_button = QPushButton("Delete Session")
        self.delete_session_button.setObjectName("stopButton")
        self.delete_session_button.hide()
        self.render_recording_button = QPushButton("Render edited recording")
        self.render_recording_button.setObjectName("primaryButton")
        self.render_recording_button.setEnabled(False)
        self.playback_position = QSlider(Qt.Orientation.Horizontal)
        self.playback_position.setRange(0, 0)
        playback_controls.addWidget(self.playback_button)
        playback_controls.addWidget(self.save_recording_button)
        playback_controls.addWidget(self.delete_session_button)
        playback_controls.addWidget(self.render_recording_button)
        playback_controls.addWidget(self.playback_position, 1)
        editing_layout.addLayout(playback_controls)
        editing_layout.addWidget(self.timeline_widget, 2)
        editor_shortcuts = QLabel(
            "Space Play/Pause · S Split · J Reverse · K Pause · L Forward · "
            "Delete Remove clip · Shift+Delete Ripple delete · Ctrl+Z Undo · Ctrl+Shift+Z Redo"
        )
        editor_shortcuts.setObjectName("footerText")
        editing_layout.addWidget(editor_shortcuts)

        # Keep elapsed time and selected sources visible below the preview.
        session_card = QFrame()
        session_card.setObjectName("sessionCard")
        session_layout = QHBoxLayout(session_card)
        session_layout.setContentsMargins(16, 12, 16, 12)
        session_layout.setSpacing(14)
        timer_caption = QLabel("Elapsed time")
        timer_caption.setObjectName("eyebrow")
        session_layout.addWidget(timer_caption)
        session_layout.addWidget(self.timer_label)
        session_layout.addStretch(1)
        self.active_sources_label = QLabel("Sources: none")
        self.active_sources_label.setObjectName("activeSources")
        session_layout.addWidget(self.active_sources_label)
        monitor_column.addWidget(session_card)
        workspace.addLayout(monitor_column, 1)
        recording_layout.addLayout(workspace, 1)

        self.project_name_label = QLabel("Project: Untitled Project")
        self.project_name_label.setObjectName("sectionTitle")
        self.media_list = QTreeWidget()
        self.media_list.setHeaderLabels(("Imported session and media", "Details"))
        self.media_list.setMaximumHeight(132)
        self.media_list.setMinimumHeight(84)
        self.media_list.hide()
        self.cancel_media_jobs_button = QPushButton("Cancel media jobs")
        self.cancel_media_jobs_button.setObjectName("secondaryButton")
        self.cancel_media_jobs_button.setEnabled(False)
        self.cancel_media_jobs_button.hide()
        project_media_row = QHBoxLayout()
        project_media_row.addWidget(self.project_name_label)
        project_media_row.addWidget(self.media_list, 1)
        project_media_row.addWidget(self.cancel_media_jobs_button)
        recording_layout.addLayout(project_media_row)

        media_job_row = QHBoxLayout()
        media_job_row.addWidget(self.media_job_status, 1)
        media_job_row.addWidget(self.media_job_progress, 2)
        recording_layout.addLayout(media_job_row)

        # Transport controls remain familiar, with Start as the clear primary action.
        controls = QHBoxLayout()
        controls.setSpacing(8)
        controls.addWidget(self.record_video, 2)
        controls.addWidget(self.pause_button, 1)
        controls.addWidget(self.resume_button, 1)
        controls.addWidget(self.stop_video, 1)
        recording_layout.addLayout(controls)

        footer = QLabel(
            "Hotkeys: Ctrl+Alt+R = Start · Ctrl+Alt+S = Stop · "
            "Ctrl+Alt+P = Pause · Ctrl+Alt+U = Resume  |  "
            "Recordings are saved under Videos / StudioCast Recordings."
        )
        footer.setObjectName("footerText")
        recording_layout.addWidget(footer, 0, Qt.AlignmentFlag.AlignRight)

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
        self.save_recording_button.clicked.connect(self._save_recording_session)
        self.delete_session_button.clicked.connect(self._delete_recording_session)
        self.render_recording_button.clicked.connect(self._render_edited_recording)
        self.media_list.itemDoubleClicked.connect(
            lambda item, _column: self._open_project_media(item)
        )
        self.media_player.playbackStateChanged.connect(self._on_playback_state_changed)
        self.media_player.positionChanged.connect(self.playback_position.setValue)
        self.media_player.durationChanged.connect(self._on_media_duration_changed)
        self.playback_position.sliderMoved.connect(self.media_player.setPosition)
        self.media_player.positionChanged.connect(self._on_media_position_changed)
        self.timeline_widget.playhead_changed.connect(
            self._seek_to_timeline_position
        )
        self.media_player.errorOccurred.connect(self._on_media_error)
        self.new_project_button.clicked.connect(self._new_project)
        self.open_project_button.clicked.connect(self._open_project)
        self.save_project_button.clicked.connect(self._save_project)
        import_files_action.triggered.connect(self._import_media)
        import_session_action.triggered.connect(self._import_session)
        self.cancel_media_jobs_button.clicked.connect(self._cancel_media_jobs)
        self.project_controller.media_imported.connect(self._on_media_imported)
        self.timeline_widget.track_headers.track_state_change_requested.connect(
            self._on_track_state_change_requested
        )
        self.timeline_widget.clip_edit_requested.connect(
            self._on_timeline_clip_edit_requested
        )
        self.project_controller.media_prepared.connect(self._on_media_prepared)
        self.project_controller.import_failed.connect(self._on_project_error)
        self.project_controller.import_finished.connect(self._on_import_finished)
        self._set_status("Ready", "ready")
        self._refresh_input_summary()
        self.webcam.toggled.connect(self._update_webcam_controls)
        self.webcam_size.currentIndexChanged.connect(self._apply_webcam_settings)
        self.webcam_position.currentIndexChanged.connect(self._apply_webcam_settings)
        self._update_webcam_controls(self.webcam.isChecked())
        self._apply_webcam_settings()
        self.screen.toggled.connect(self._update_screen_preview_state)
        self._update_screen_preview_state(self.screen.isChecked())
        self._setup_editor_shortcuts()

    @Slot(object, str, bool)
    def _on_track_state_change_requested(
        self, track: Track, state_name: str, enabled: bool
    ) -> None:
        # Route track controls through the same history used for timeline edits.
        try:
            command: EditCommand
            if state_name == "muted":
                command = SetTrackMuteCommand(track, enabled)
            elif state_name == "locked":
                command = SetTrackLockCommand(track, enabled)
            else:
                raise ValueError(f"Unknown track state: {state_name}")
            self.command_history.execute(command)
        except (TypeError, ValueError) as error:
            self._set_status(f"Could not update track: {error}", "error")
        finally:
            # Restore button state from the domain model after success or failure.
            self._sync_playback_audio_mute()
            self.timeline_widget.refresh_timeline()

    def _sync_playback_audio_mute(self) -> None:
        """Apply the active audio track's mute state to the review player."""
        timeline = self._active_edit_timeline()
        muted = any(
            track.is_muted
            for track in timeline.tracks
            if any(clip.media_asset.audio_codec for clip in track.clips)
        )
        self.audio_output.setMuted(muted)

    def _active_edit_timeline(self) -> Timeline:
        return self.timeline_widget.timeline or self.project_controller.project.timeline

    def _on_timeline_clip_edit_requested(
        self,
        action: str,
        source_track: Track,
        target_track: Track | None,
        clip: Clip,
        value: float,
    ) -> None:
        try:
            command: EditCommand
            if action == "move":
                if target_track is None:
                    return
                command = (
                    MoveClipCommand(source_track, clip, value)
                    if target_track is source_track
                    else MoveClipToTrackCommand(source_track, target_track, clip, value)
                )
            elif action == "trim_left":
                command = TrimClipCommand(source_track, clip, source_in=value)
            elif action == "trim_right":
                command = TrimClipCommand(source_track, clip, source_out=value)
            else:
                raise ValueError(f"Unknown clip edit: {action}")
            self.command_history.execute(command)
            self.timeline_widget.refresh_timeline()
        except (PermissionError, TypeError, ValueError) as error:
            self._set_status(f"Could not edit clip: {error}", "error")
            self.timeline_widget.refresh_timeline()

    def _setup_editor_shortcuts(self) -> None:
        shortcuts = (
            ("Space", self._toggle_playback),
            ("S", self._split_clip_at_playhead),
            ("J", lambda: self._start_transport(-1)),
            ("K", self._pause_transport),
            ("L", lambda: self._start_transport(1)),
            ("Delete", lambda: self._delete_clip_at_playhead(False)),
            ("Shift+Delete", lambda: self._delete_clip_at_playhead(True)),
            ("Ctrl+Z", self._undo_edit),
            ("Ctrl+Shift+Z", self._redo_edit),
        )
        self.editor_shortcuts = []
        for key, callback in shortcuts:
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.setEnabled(False)
            shortcut.activated.connect(callback)
            self.editor_shortcuts.append(shortcut)

    def _set_editing_workspace_active(self, active: bool) -> None:
        # Window-level shortcuts work even when focus is on a header button.
        for shortcut in self.editor_shortcuts:
            shortcut.setEnabled(active)
        self.workspace_stack.setCurrentWidget(
            self.editing_workspace if active else self.recording_workspace
        )

    def _split_clip_at_playhead(self) -> None:
        timeline = self._active_edit_timeline()
        position = self.timeline_widget.playhead_position
        matching = [
            (track, clip)
            for track in timeline.tracks
            for clip in track.clips
            if clip.timeline_position < position < clip.timeline_end
        ]
        if not matching:
            return
        try:
            self.command_history.execute(CommandGroup([
                SplitClipCommand(track, clip, position)
                for track, clip in matching
            ]))
        except (PermissionError, ValueError) as error:
            self._set_status(f"Could not split linked clips: {error}", "error")
            return
        self.timeline_widget.refresh_timeline()

    def _delete_clip_at_playhead(self, ripple: bool) -> None:
        timeline = self._active_edit_timeline()
        position = self.timeline_widget.playhead_position
        selected = next(
            (
                (track, clip)
                for track in timeline.tracks
                for clip in track.clips
                if clip.timeline_position <= position < clip.timeline_end
            ),
            None,
        )
        if selected is None:
            return
        selected_track, selected_clip = selected
        linked = []
        for track in timeline.tracks:
            for clip in track.clips:
                same_source_range = (
                    Path(clip.media_asset.source_path).resolve()
                    == Path(selected_clip.media_asset.source_path).resolve()
                    and abs(clip.timeline_position - selected_clip.timeline_position) < 0.001
                    and abs(clip.source_in - selected_clip.source_in) < 0.001
                    and abs(clip.source_out - selected_clip.source_out) < 0.001
                )
                if same_source_range:
                    linked.append((track, clip))
        command_type = RippleDeleteCommand if ripple else DeleteClipWithGapCommand
        try:
            self.command_history.execute(CommandGroup([
                command_type(track, clip) for track, clip in linked
            ]))
        except (PermissionError, ValueError) as error:
            self._set_status(f"Could not delete linked clips: {error}", "error")
            return
        self.timeline_widget.refresh_timeline()

    def _undo_edit(self) -> None:
        if self.command_history.undo():
            self.timeline_widget.refresh_timeline()

    def _redo_edit(self) -> None:
        if self.command_history.redo():
            self.timeline_widget.refresh_timeline()

    def _start_transport(self, direction: int) -> None:
        if self.media_player.source().isEmpty():
            return
        self.media_player.pause()
        self.transport_direction = direction
        self.transport_timer.start()

    def _step_transport(self) -> None:
        target = self.media_player.position() + self.transport_direction * 200
        target = max(0, min(self.media_player.duration(), target))
        self.media_player.setPosition(target)
        if target in (0, self.media_player.duration()):
            self._pause_transport()

    def _pause_transport(self) -> None:
        self.transport_timer.stop()
        self.transport_direction = 0
        self.media_player.pause()

    def _seek_to_timeline_position(self, position: float) -> None:
        if not self.media_player.source().isEmpty():
            self.media_player.setPosition(int(position * 1000))

    def _on_media_position_changed(self, position: int) -> None:
        self.playback_position.setValue(position)
        self.timeline_widget.set_playhead_position(position / 1000.0)

    def _new_project(self):
        name, accepted = QInputDialog.getText(self, "New project", "Project name")
        if not accepted or not name.strip():
            return
        if self.project_controller._thread is not None:
            self._on_project_error("Wait for media import to finish before changing projects.")
            return
        if self.project_controller.project.media_assets:
            answer = QMessageBox.question(
                self, "Start a new project?",
                "The current project has media. Continue and close it? Save it first if needed.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.project_controller.new_project(name.strip())
        self.command_history = CommandHistory()
        self.review_timeline = None

        self.timeline_widget.set_timeline(
            self.project_controller.project.timeline
        )

        self._refresh_project_media()

    def _open_project(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open StudioCast project", "", "StudioCast project (*.scproj)"
        )
        if not path:
            return
        if self.project_controller._thread is not None:
            self._on_project_error("Wait for media import to finish before changing projects.")
            return
        if self.project_controller.project.media_assets:
            answer = QMessageBox.question(
                self, "Open another project?",
                "The current project has media. Save it first if needed, then continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        try:
            self.project_controller.open_project(path)
            self.command_history = CommandHistory()
            self.review_timeline = None

            self.timeline_widget.set_timeline(
                self.project_controller.project.timeline
            )

            self._refresh_project_media()
        except (OSError, ValueError) as error:
            self._on_project_error(str(error))

    def _save_project(self):
        if self.project_controller._thread is not None:
            self._on_project_error("Wait for media import to finish before saving the project.")
            return
        path = self.project_controller.file_path
        if path is None:
            selected, _ = QFileDialog.getSaveFileName(
                self, "Save StudioCast project", "", "StudioCast project (*.scproj)"
            )
            if not selected:
                return
            path = selected if selected.lower().endswith(".scproj") else selected + ".scproj"
        try:
            saved_path = self.project_controller.save(path)
            self._set_status(f"Project saved: {saved_path.name}", "ready")
        except (OSError, ValueError) as error:
            self._on_project_error(str(error))

    def _import_media(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Import recorded media", "",
            "Media files (*.mp4 *.mkv *.mov *.avi *.wav *.mp3 *.m4a);;All files (*.*)",
        )
        if not paths:
            return
        self._start_media_import(paths)

    def _import_session(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Choose recorded session folder", str(Path.home() / "Videos")
        )
        if not folder:
            return
        supported = {".mp4", ".mkv", ".mov", ".avi", ".wav", ".mp3", ".m4a"}
        paths = [
            str(path) for path in sorted(Path(folder).iterdir())
            if path.is_file() and path.suffix.lower() in supported
        ]
        if not paths:
            self._on_project_error("No supported audio or video files were found in that session folder.")
            return
        self._start_media_import(paths)

    def _start_media_import(self, paths):
        self.import_media_button.setEnabled(False)
        self._set_status("Probing media in background...", "ready")
        try:
            self.project_controller.import_files(paths)
        except RuntimeError as error:
            self.import_media_button.setEnabled(True)
            self._on_project_error(str(error))

    @Slot(object)
    def _on_media_imported(self, asset):
        self._refresh_project_media()
        self._queue_media_jobs(asset)

    @Slot(object)
    def _on_media_prepared(self, asset):
        # New recordings get their cache without being added to the active project.
        self._queue_media_jobs(asset)
        if (
            self._review_preparation_active
            and self._review_preparation_path is not None
            and Path(asset.source_path).resolve() == self._review_preparation_path
        ):
            self._review_probe_complete = True
            self._check_review_preparation()

    def _queue_media_jobs(self, asset):
        jobs = []
        if asset.width and asset.height:
            jobs.extend((MediaJobType.PROXY, MediaJobType.FILMSTRIP))
        if asset.audio_codec:
            jobs.append(MediaJobType.WAVEFORM)
        for job_type in jobs:
            key = (str(asset.id), job_type)
            if key not in self._submitted_media_jobs:
                self._submitted_media_jobs.add(key)
                try:
                    job = self.start_media_job(asset, job_type)
                except RuntimeError as error:
                    if (
                        self._review_preparation_active
                        and self._review_preparation_path is not None
                        and Path(asset.source_path).resolve()
                        == self._review_preparation_path
                    ):
                        self._fail_review_preparation(str(error))
                    else:
                        self._set_status(f"Could not start media job: {error}", "error")
                    continue
                self.media_jobs.append(job)
                if (
                    self._review_preparation_active
                    and self._review_preparation_path is not None
                    and Path(asset.source_path).resolve()
                    == self._review_preparation_path
                    and job_type in (MediaJobType.FILMSTRIP, MediaJobType.WAVEFORM)
                ):
                    self._review_required_job_ids.add(job.id)
        if self._review_preparation_active and self._review_probe_complete:
            self._check_review_preparation()
        active_jobs = any(
            job.snapshot().status.value in ("queued", "running")
            for job in self.media_jobs
        )
        self.cancel_media_jobs_button.setEnabled(active_jobs)
        self.cancel_media_jobs_button.setVisible(active_jobs)
        self._check_review_preparation()

    def _refresh_project_media(self):
        project = self.project_controller.project
        self.project_name_label.setText(f"Project: {project.name}")
        self.media_list.clear()
        self.media_list.setVisible(bool(project.media_assets))
        self._submitted_media_jobs.clear()
        self.media_jobs.clear()
        sessions = {}
        for asset in project.media_assets:
            session_key = str(Path(asset.source_path).parent)
            session_item = sessions.get(session_key)
            if session_item is None:
                session_item = QTreeWidgetItem([Path(session_key).name, "Recording session"])
                session_item.setData(0, Qt.ItemDataRole.UserRole, None)
                self.media_list.addTopLevelItem(session_item)
                sessions[session_key] = session_item
            details = f"{asset.duration:.1f}s"
            if asset.width and asset.height:
                details += f" · {asset.width}×{asset.height}"
            if asset.frame_rate:
                details += f" · {asset.frame_rate:.3g} fps"
            if asset.audio_codec:
                details += f" · audio {asset.audio_codec}"
            filename = Path(asset.source_path).stem
            if filename.casefold() == "final":
                role = "Finished video"
            elif filename.rsplit("_", 1)[-1].isdigit():
                role = "Capture segment"
            else:
                role = "Source track"
            media_item = QTreeWidgetItem(
                session_item, [f"{asset.name} · {role}", details]
            )
            media_item.setData(0, Qt.ItemDataRole.UserRole, asset.source_path)
            media_item.setToolTip(0, asset.source_path)
            media_item.setToolTip(1, asset.source_path)
        self.media_list.expandAll()

    def _cancel_media_jobs(self):
        for job in self.media_jobs:
            if not job.wait(0):
                self.media_job_controller.cancel(job)

    @Slot(str)
    def _on_project_error(self, message):
        QMessageBox.warning(self, "StudioCast", message)

    @Slot()
    def _on_import_finished(self):
        self.import_media_button.setEnabled(True)
        self.project_name_label.setText(
            f"Project: {self.project_controller.project.name}"
        )
        if self._review_preparation_active:
            self._review_probe_complete = True
            self._check_review_preparation()
        else:
            self._set_status("Media import finished.", "ready")

    def _prepare_recording_for_review(self) -> None:
        session_folder = self.controller.wrapper.session_folder
        if session_folder is None:
            self._fail_review_preparation("Recording session folder is unavailable.")
            return
        video_path = session_folder / "final.mp4"
        if not video_path.is_file():
            self._fail_review_preparation("Final recording file is missing.")
            return

        self._review_preparation_active = True
        self._review_probe_complete = False
        self._review_preparation_path = video_path.resolve()
        self._review_required_job_ids.clear()
        self._set_status("Preparing filmstrip and waveform before review...", "ready")
        try:
            self.project_controller.prepare_files([str(video_path)])
        except (OSError, RuntimeError, ValueError) as error:
            self._fail_review_preparation(str(error))

    def _check_review_preparation(self) -> None:
        if not self._review_preparation_active or not self._review_probe_complete:
            return
        required_jobs = [
            job for job in self.media_jobs
            if job.id in self._review_required_job_ids
        ]
        if not required_jobs:
            self._fail_review_preparation(
                "Filmstrip or waveform jobs were not created for the recording."
            )
            return
        statuses = [job.snapshot().status.value for job in required_jobs]
        if any(status in ("queued", "running") for status in statuses):
            return
        failed = [status for status in statuses if status != "completed"]
        if failed:
            self._fail_review_preparation(
                "Filmstrip or waveform generation failed. The pending recording was kept."
            )
            return

        self._review_preparation_active = False
        self._review_preparation_path = None
        self._open_saved_recording()
        self._set_status("Recording preview is ready.", "ready")

    def _fail_review_preparation(self, message: str) -> None:
        self._review_preparation_active = False
        self._review_probe_complete = False
        self._review_preparation_path = None
        self._review_required_job_ids.clear()
        self._set_status(f"Preview preparation failed: {message}", "error")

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
    def _source_card(checkbox, description):

        card = SourceCard(checkbox)
        card.setAccessibleName(f"{checkbox.text()} recording source")
        card.setAccessibleDescription(description)

        card.setMinimumHeight(64)

        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QHBoxLayout(card)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)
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
        self.active_sources_label.setText(
            f"Sources: {', '.join(active)}" if active else "Sources: none"
        )
        current_state = self.status.property("state")
        if current_state == "recording":
            self.monitor_mode.setText("Recording")
        elif current_state == "paused":
            self.monitor_mode.setText("Paused")
        else:
            self.monitor_mode.setText("Ready" if active else "Idle")

    @Slot(bool)
    def _update_webcam_controls(self, enabled):
        self.webcam_size.setEnabled(enabled)
        self.webcam_position.setEnabled(enabled)

    def _apply_webcam_settings(self, *_):
        # Store simple UI choices on the media wrapper for final FFmpeg composition.
        self.controller.wrapper.webcam_overlay_size = self.webcam_size.currentData()
        self.controller.wrapper.webcam_overlay_position = self.webcam_position.currentData()

    def _start_camera_preview(self):
        cameras = QMediaDevices.videoInputs()
        if not cameras:
            self.camera_preview_state.setText("No camera found")
            return
        camera = next(
            (device for device in cameras if "integrated webcam" in device.description().casefold()),
            cameras[0],
        )
        self.camera = QCamera(camera, self)
        self.camera_session.setCamera(self.camera)
        self.camera.errorOccurred.connect(self._on_camera_error)
        self.camera.activeChanged.connect(self._on_camera_active_changed)
        self.camera.start()

    @Slot(bool)
    def _on_camera_active_changed(self, active):
        self.camera_preview_state.setText("Live" if active else "Camera off")

    @Slot(QCamera.Error, str)
    def _on_camera_error(self, error, message):
        if error != QCamera.Error.NoError:
            self.camera_preview_state.setText("Camera unavailable")
            self.camera_preview.setToolTip(message)

    @Slot(bool)
    def _update_screen_preview_state(self, enabled):
        self.screen_preview_state.setText(
            "Selected for recording" if enabled else "Preview only"
        )
        if not self.is_recording:
            # Idle preview should show the desktop as it appears, including this
            # window when StudioCast is the active screen.
            self._set_capture_exclusion(False)
            if not self.live_preview_timer.isActive():
                self.live_preview_timer.start()
            self._update_live_preview()

    def _update_live_preview(self):
        if self.workspace_stack.currentWidget() is not self.recording_workspace:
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
            self.screen_preview_state.setText("Live")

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

    def _open_saved_recording(self) -> None:
        # The finished session stays pending until the user saves or deletes it.
        session_folder = self.controller.wrapper.session_folder
        if session_folder is None:
            return
        video_path = session_folder / "final.mp4"
        if not video_path.is_file():
            return
        duration = max(float(getattr(self, "elapsed_time", 0)), 0.001)
        session_info = session_folder / "session.json"
        try:
            data = json.loads(session_info.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("duration"), (int, float)):
                duration = max(float(data["duration"]), 0.001)
        except (OSError, ValueError, TypeError):
            pass
        self.review_timeline = self._create_review_timeline(video_path, duration)
        self.timeline_widget.set_timeline(self.review_timeline)
        self._sync_playback_audio_mute()
        self.timeline_widget.set_playhead_position(0.0)
        self.command_history = CommandHistory()
        self.render_recording_button.setEnabled(True)
        self._set_editing_workspace_active(True)
        self.workspace_title.setText("Editing Workspace")
        self.media_player.setSource(QUrl.fromLocalFile(str(video_path.resolve())))
        self.playback_button.setEnabled(True)
        self.save_recording_button.show()
        self.delete_session_button.show()
        self.playback_button.setText("❚❚  Pause playback")
        self.media_player.play()

    @staticmethod
    def _create_review_timeline(video_path: Path, duration: float) -> Timeline:
        """Create a temporary video/audio view of a finalized recording."""
        video_asset = MediaAsset(
            video_path.name,
            str(video_path),
            duration,
            width=1920,
            height=1080,
            frame_rate=30.0,
            video_codec="h264",
        )
        audio_asset = MediaAsset(
            video_path.name,
            str(video_path),
            duration,
            audio_codec="aac",
            audio_channels=2,
            audio_sample_rate=48000,
        )
        timeline = Timeline()
        video_track = Track("Video 1")
        audio_track = Track("Audio 1")
        video_track.add_clip(Clip(video_asset, 0.0, 0.0, duration))
        audio_track.add_clip(Clip(audio_asset, 0.0, 0.0, duration))
        timeline.add_track(video_track)
        timeline.add_track(audio_track)
        return timeline

    def _save_recording_session(self) -> None:
        current_path = self.controller.wrapper.session_folder
        review_duration = max(
            (
                clip.timeline_end
                for track in self._active_edit_timeline().tracks
                for clip in track.clips
            ),
            default=0.001,
        )
        self._pause_transport()
        self.media_player.stop()
        self.media_player.setSource(QUrl())
        try:
            saved_folder = self.controller.wrapper.save_pending_session()
        except (OSError, RuntimeError, ValueError) as error:
            self._on_project_error(f"Could not save recording: {error}")
            return
        self.save_recording_button.hide()
        self.delete_session_button.hide()
        if current_path is not None:
            saved_video = saved_folder / "final.mp4"
            self.media_player.setSource(QUrl.fromLocalFile(str(saved_video.resolve())))
            self.review_timeline = self._create_review_timeline(
                saved_video, review_duration
            )
            self.timeline_widget.set_timeline(self.review_timeline)
            self._sync_playback_audio_mute()
        self._set_status(f"Recording saved to {saved_folder}", "ready")
        supported = {".mp4", ".mkv", ".mov", ".avi", ".wav", ".mp3", ".m4a"}
        session_paths = [
            str(path) for path in sorted(saved_folder.iterdir())
            if path.is_file() and path.suffix.lower() in supported
        ]
        try:
            self.project_controller.prepare_files(session_paths)
            self.import_media_button.setEnabled(False)
            self._set_status(
                "Recording saved; preparing background assets...",
                "ready",
            )
        except (OSError, RuntimeError, ValueError) as error:
            self._on_project_error(
                f"Recording was saved, but background preparation could not start: {error}"
            )

    def _render_edited_recording(self) -> None:
        timeline = self._active_edit_timeline()
        video_track = next(
            (track for track in timeline.tracks if track.name.casefold().startswith("video")),
            None,
        )
        if video_track is None or not video_track.clips:
            self._on_project_error("Add at least one video clip before rendering.")
            return

        clips = sorted(video_track.clips, key=lambda clip: clip.timeline_position)
        source_paths = {Path(clip.media_asset.source_path).resolve() for clip in clips}
        if len(source_paths) != 1:
            self._on_project_error("Render currently requires clips from one recording file.")
            return
        source_path = next(iter(source_paths))
        output_path = source_path.parent / "edited.mp4"
        ranges = [(clip.source_in, clip.source_out) for clip in clips]
        audio_track = next(
            (track for track in timeline.tracks if track.name.casefold().startswith("audio")),
            None,
        )
        mute_audio = audio_track is not None and audio_track.is_muted

        self.render_recording_button.setEnabled(False)
        self._set_status("Rendering edited recording...", "ready")
        self._render_thread = QThread(self)
        self._render_worker = _TimelineRenderWorker(
            self.controller.wrapper.ffmpeg_path,
            source_path,
            output_path,
            ranges,
            mute_audio,
        )
        self._render_worker.moveToThread(self._render_thread)
        self._render_thread.started.connect(self._render_worker.run)
        self._render_worker.finished.connect(self._on_timeline_render_finished)
        self._render_worker.finished.connect(self._render_thread.quit)
        self._render_thread.finished.connect(self._render_worker.deleteLater)
        self._render_thread.finished.connect(self._render_thread.deleteLater)
        self._render_thread.start()

    @Slot(bool, str, object)
    def _on_timeline_render_finished(self, succeeded: bool, message: str, output_path) -> None:
        self.render_recording_button.setEnabled(True)
        if not succeeded:
            self._set_status(f"Render failed; original recording was kept. {message}", "error")
            return
        rendered_path = Path(output_path)
        self.media_player.stop()
        self.media_player.setSource(QUrl.fromLocalFile(str(rendered_path.resolve())))
        self.media_player.play()
        self._set_status(f"Edited recording saved as {rendered_path.name}.", "ready")

    def _delete_recording_session(self):
        answer = QMessageBox.question(
            self,
            "Delete recording session?",
            "This will permanently delete the reviewed video and its source files.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._pause_transport()
        self.media_player.stop()
        self.media_player.setSource(QUrl())
        try:
            self.controller.wrapper.discard_pending_session()
        except (OSError, RuntimeError, ValueError) as error:
            self._on_project_error(f"Could not delete recording: {error}")
            return
        self.save_recording_button.hide()
        self.delete_session_button.hide()
        self.render_recording_button.setEnabled(False)
        self.review_timeline = None
        self.command_history = CommandHistory()
        self.timeline_widget.set_timeline(self.project_controller.project.timeline)
        self._set_editing_workspace_active(False)
        self.workspace_title.setText("Recorder")
        self.playback_button.setEnabled(False)
        self._set_status("Recording session deleted.", "ready")

    @Slot(object)
    def _open_project_media(self, item):
        source_path = item.data(0, Qt.ItemDataRole.UserRole)
        if not source_path:
            return
        path = Path(source_path)
        if not path.is_file():
            self._on_project_error(f"Media file could not be found: {path}")
            return
        self.review_timeline = None
        self.timeline_widget.set_timeline(self.project_controller.project.timeline)
        self._pause_transport()
        self.media_player.stop()
        self.media_player.setSource(QUrl.fromLocalFile(str(path.resolve())))
        self._set_editing_workspace_active(True)
        self.workspace_title.setText("Editing Workspace")
        self.playback_button.setEnabled(True)
        self.media_player.play()
        self._set_status(f"Playing {path.name}", "ready")

    def _toggle_playback(self):
        if self.transport_timer.isActive():
            self.transport_timer.stop()
            self.transport_direction = 0
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
        else:
            self.media_player.play()

    @Slot(QMediaPlayer.PlaybackState)
    def _on_playback_state_changed(self, state):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.playback_button.setText("❚❚  Pause playback")
        else:
            if self.playback_button.isEnabled():
                self.playback_button.setText("▶  Resume playback")
            else:
                self.playback_button.setText("▶  Play saved recording")

    @Slot(int)
    def _on_media_duration_changed(self, duration: int) -> None:
        self.playback_position.setRange(0, duration)
        if self.review_timeline is not None and duration > 0:
            if not self.command_history.can_undo:
                source_path = Path(
                    self.review_timeline.tracks[0].clips[0].media_asset.source_path
                )
                self.review_timeline = self._create_review_timeline(
                    source_path, duration / 1000.0
                )
                self.timeline_widget.set_timeline(self.review_timeline)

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
                self.monitor_mode.setText("Recording")
            elif state == "paused":
                self.monitor_mode.setText("Paused")
            else:
                armed = any(checkbox.isChecked() for checkbox in (
                    self.screen, self.webcam, self.microphone, self.system_audio
                ))
                self.monitor_mode.setText("Ready" if armed else "Idle")

    @Slot(object)
    def _on_media_job_updated(self, job_info: MediaJobInfo):
        media_name = Path(job_info.source_path).name
        self.media_job_progress.setValue(job_info.progress)
        self.media_job_status.setText(
            f"{job_info.job_type.value.title()} · {media_name} · "
            f"{job_info.status.value}"
        )
        if job_info.error:
            self.media_job_status.setText(
                f"{job_info.job_type.value.title()} failed: {job_info.error}"
            )
        if (
            job_info.status.value == "completed"
            and self.review_timeline is not None
            and any(
                Path(clip.media_asset.source_path).resolve()
                == Path(job_info.source_path).resolve()
                for track in self.review_timeline.tracks
                for clip in track.clips
            )
        ):
            # Refresh cached previews after their background jobs finish.
            self.timeline_widget.refresh_timeline()
        self.media_job_status.show()
        self.media_job_progress.show()
        active_jobs = any(
            job.snapshot().status.value in ("queued", "running")
            for job in self.media_jobs
        )
        self.cancel_media_jobs_button.setEnabled(active_jobs)
        self.cancel_media_jobs_button.setVisible(active_jobs)
        self._check_review_preparation()

    def start_media_job(
        self,
        media_asset: MediaAsset,
        job_type: MediaJobType,
    ) -> MediaJob:
        """Queue derived media work and show its progress in the window."""
        return self.media_job_controller.submit(media_asset, job_type)

    @staticmethod
    def _dashboard_styles():
        return """
            QWidget#recordingWindow {
                background: #000000;
                color: #d8dbe0;
                font-family: "Segoe UI", "Arial", sans-serif;
                font-size: 10pt;
            }
            QLabel#pageTitle {
                color: #e4e6e9;
                font-size: 15pt;
                font-weight: 600;
            }
            QLabel#subtitle, QLabel#helperText, QLabel#footerText, QLabel#previewHint {
                color: #9da3ac;
                font-size: 8.5pt;
            }
            QLabel#sectionTitle, QLabel#fieldLabel {
                color: #d8dbe0;
                font-size: 10pt;
                font-weight: 600;
            }
            QFrame#panel, QFrame#sessionCard {
                background: #24272c;
                border: 1px solid #383c43;
                border-radius: 6px;
            }
            QFrame#nestedPanel {
                background: #202327;
                border: 1px solid #383c43;
                border-radius: 5px;
            }
            QFrame#sourceCard {
                background: #292c31;
                border: 1px solid #3a3e45;
                border-radius: 5px;
            }
            QFrame#sourceCard:hover { border-color: #5e8297; background: #2d3339; }
            QFrame#sourceCard[selected="true"] {
                border: 1px solid #5e8297;
                background: #29363e;
            }
            QFrame#previewCanvas {
                background: #000000;
                border: 1px solid #383c43;
                border-radius: 5px;
            }
            QCheckBox#sourceCheck {
                color: #d8dbe0;
                font-size: 10pt;
                font-weight: 600;
                spacing: 8px;
            }
            QCheckBox#sourceCheck::indicator {
                width: 15px;
                height: 15px;
                border: 1px solid #4a5870;
                border-radius: 4px;
                background: #202327;
            }
            QCheckBox#sourceCheck::indicator:checked {
                background: #5e8297;
                border-color: #7095aa;
            }
            QComboBox {
                background: #292c31;
                border: 1px solid #41454c;
                border-radius: 5px;
                color: #d8dbe0;
                padding: 0 10px;
                font-size: 9pt;
            }
            QComboBox:focus { border: 1px solid #5e8297; }
            QComboBox::drop-down { border: 0; width: 34px; }
            QComboBox QAbstractItemView {
                background: #292c31;
                border: 1px solid #41454c;
                color: #d8dbe0;
                selection-background-color: #34434d;
                selection-color: #ffffff;
                outline: 0;
                padding: 4px;
            }
            QLabel#eyebrow {
                color: #969ca5;
                font-size: 8pt;
                font-weight: 700;
                letter-spacing: 1px;
            }
            QLabel#timerLabel {
                color: #e5e7eb;
                font-family: "Consolas", "Courier New", monospace;
                font-size: 22pt;
                font-weight: 700;
            }
            QLabel#statusLabel {
                background: #292c31;
                border: 1px solid #41454c;
                border-radius: 5px;
                color: #c0c4ca;
                font-size: 8pt;
                font-weight: 650;
                padding: 6px 10px;
            }
            QLabel#statusLabel[state="recording"] { background: #203329; border-color: #42664e; color: #a7d3ad; }
            QLabel#statusLabel[state="paused"] { background: #383126; border-color: #66583c; color: #dbc68e; }
            QLabel#statusLabel[state="error"] { background: #3a292b; border-color: #674346; color: #e5a8aa; }
            QLabel#monitorBadge, QLabel#activeSources {
                color: #aeb4bd;
                font-size: 9pt;
                font-weight: 500;
            }
            QLabel#previewTitle { color: #bec2c8; font-size: 11pt; font-weight: 600; }
            QLabel#livePreview { background: #000000; color: #9da3ac; }
            QSlider::groove:horizontal { height: 4px; background: #41454c; border-radius: 2px; }
            QSlider::sub-page:horizontal { background: #5e8297; border-radius: 2px; }
            QSlider::handle:horizontal { width: 12px; margin: -5px 0; background: #c5c9ce; border-radius: 6px; }
            QPushButton {
                border: 1px solid #41454c;
                border-radius: 5px;
                font-size: 9pt;
                font-weight: 650;
                padding: 0 12px;
            }
            QPushButton#primaryButton {
                background: #4d7186;
                border-color: #5e8297;
                color: #ffffff;
            }
            QPushButton#primaryButton:hover { background: #5a7d91; }
            QPushButton#stopButton {
                background: #352628;
                border-color: #674346;
                color: #e5a8aa;
            }
            QPushButton#stopButton:hover:enabled { background: #422d30; }
            QPushButton#secondaryButton {
                background: #292c31;
                color: #d0d3d8;
            }
            QPushButton#secondaryButton:hover:enabled { background: #353a41; }
            QPushButton:disabled {
                background: #222529;
                border-color: #34383e;
                color: #777e87;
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

        if self.save_recording_button.isVisible():
            self._set_status(
                "Save or delete the reviewed recording before starting another.",
                "error",
            )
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
        self.controller.wrapper.adaptive_fullscreen_layout = (
            area == "Full Screen" and record_screen and record_webcam
        )

        # Exclude the control window before FFmpeg starts desktop capture so the
        # preview and resulting screen recording do not show recursive controls.
        if record_screen:
            self._set_capture_exclusion(True)
        
        self._set_status(
            "Preparing sources... start playback when Recording appears.", "ready"
        )

        QApplication.processEvents()
        if record_webcam and self.camera is not None:
            # The camera preview owns the device, so release it before FFmpeg opens it.
            self.camera.stop()
            self.camera_preview_state.setText("Starting recording")
        result = self.controller.start(
            record_screen,
            record_webcam,
            record_microphone,
            record_system_audio,
            region=region
        )

        if result is not True:
            if record_webcam and self.camera is not None:
                self.camera.start()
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
        if self.controller.wrapper.adaptive_fullscreen_layout:
            self._record_capture_layout_state()
            self.layout_timer.start()

        self.timer_label.setText("00:00:00")
        self.timer.start(1000)
        self.process_monitor_timer.start(1000)
        # Keep the screen view refreshed while the paired preview is visible.
        if record_screen:
            self.live_preview_timer.start()
        if record_webcam and self.camera is not None:
            self.camera_preview_state.setText("In use by recording")

        self._set_status("Recording...", "recording")
        self.record_video.setEnabled(False)
        self.stop_video.setEnabled(True)
        self.pause_button.setEnabled(True)
        self.resume_button.setEnabled(False)

    def _record_capture_layout_state(self):
        """Use camera full screen in StudioCast; overlay it over desktop otherwise."""
        if not self.is_recording or self.is_paused:
            return
        foreground = ctypes.windll.user32.GetForegroundWindow()
        studio_window = int(self.window().winId())
        self.controller.wrapper.set_camera_fullscreen_state(
            int(foreground) == studio_window
        )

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
        self.layout_timer.stop()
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
                "Recording ready for review, but "
                f"{self.controller.wrapper.duration_warning}", "ready"
            )


        elif result:

            self._set_status("Review recording, then save or delete the session.", "ready")

        else:

            self._set_status(
                "Finalization failed. Temporary files kept for recovery.", "error"
            )

        self.timer_label.setText("00:00:00")

        if result:
            self._prepare_recording_for_review()

        if self._capture_exclusion_active:
            self._set_capture_exclusion(False)

        self._update_screen_preview_state(self.screen.isChecked())

        if self.webcam.isChecked() and self.camera is not None:
            self.camera.start()

        self.record_video.setEnabled(True)
        self.stop_video.setEnabled(False)
        self.pause_button.setEnabled(False)
        self.resume_button.setEnabled(False)

        self.is_recording = False
        self.is_paused = False

        if self._close_after_finalization:
            self._close_after_finalization = False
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
        self.layout_timer.stop()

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

        if self.controller.wrapper.adaptive_fullscreen_layout:
            self._record_capture_layout_state()
            self.layout_timer.start()

        self.timer.start(1000)
        self.process_monitor_timer.start(1000)
        if self.screen.isChecked():
            self.live_preview_timer.start()
        self._set_status("Recording...", "recording")

        self.pause_button.setEnabled(True)
        self.resume_button.setEnabled(False)

    def closeEvent(self, event):
        if self.save_recording_button.isVisible():
            choice = QMessageBox(self)
            choice.setWindowTitle("Unsaved recording")
            choice.setText("Save or delete the reviewed recording before closing.")
            save_action = choice.addButton(
                "Save Recording", QMessageBox.ButtonRole.AcceptRole
            )
            delete_action = choice.addButton(
                "Delete Session", QMessageBox.ButtonRole.DestructiveRole
            )
            choice.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
            choice.exec()
            if choice.clickedButton() is save_action:
                self.media_player.stop()
                self.media_player.setSource(QUrl())
                try:
                    self.controller.wrapper.save_pending_session()
                except (OSError, RuntimeError, ValueError) as error:
                    self._on_project_error(f"Could not save recording: {error}")
                    event.ignore()
                    return
            elif choice.clickedButton() is delete_action:
                answer = QMessageBox.question(
                    self,
                    "Delete recording session?",
                    "This will permanently delete the reviewed video and its source files.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    event.ignore()
                    return
                try:
                    self.controller.wrapper.discard_pending_session()
                except (OSError, RuntimeError, ValueError) as error:
                    self._on_project_error(f"Could not delete recording: {error}")
                    event.ignore()
                    return
            else:
                event.ignore()
                return
        if self._allow_close:
            if hasattr(self, "media_job_controller"):
                self.media_job_controller.close(wait=False)
            event.accept()
            return

        if hasattr(self, "hotkeys"):
            self.hotkeys.stop()
        self.live_preview_timer.stop()
        self._pause_transport()
        self.media_player.stop()
        if self.camera is not None:
            self.camera.stop()
        if self._capture_exclusion_active:
            self._set_capture_exclusion(False)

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

        if hasattr(self, "media_job_controller"):
            self.media_job_controller.close(wait=False)
        event.accept()
