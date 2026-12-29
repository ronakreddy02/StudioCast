from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtCore import QUrl

from app.ui.recording_window import RecordingWindow
from editing import CommandHistory
from domain.clip import Clip
from domain.media_asset import MediaAsset
from domain.timeline import Timeline
from domain.track import Track


def test_successful_finalization_opens_editing_workspace(tmp_path):
    session_folder = tmp_path / "pending-session"
    session_folder.mkdir()
    video_path = session_folder / "final.mp4"
    video_path.write_bytes(b"review video")
    (session_folder / "session.json").write_text('{"duration": 20.0}')

    editing_workspace = object()
    window = SimpleNamespace(
        _capture_failure=None,
        _capture_exclusion_active=False,
        _close_after_finalization=False,
        controller=SimpleNamespace(
            wrapper=SimpleNamespace(
                duration_warning=None,
                session_folder=session_folder,
            )
        ),
        workspace_stack=SimpleNamespace(setCurrentWidget=Mock()),
        editing_workspace=editing_workspace,
        workspace_title=Mock(),
        timeline_widget=SimpleNamespace(
            set_timeline=Mock(), set_playhead_position=Mock()
        ),
        command_history=CommandHistory(),
        elapsed_time=0,
        media_player=Mock(),
        playback_button=Mock(),
        save_recording_button=Mock(),
        delete_session_button=Mock(),
        timer_label=Mock(),
        screen=SimpleNamespace(isChecked=lambda: False),
        webcam=SimpleNamespace(isChecked=lambda: False),
        camera=None,
        record_video=Mock(),
        stop_video=Mock(),
        pause_button=Mock(),
        resume_button=Mock(),
        is_recording=True,
        is_paused=False,
        _set_status=Mock(),
        _update_screen_preview_state=Mock(),
    )
    window._prepare_recording_for_review = Mock()

    RecordingWindow.on_finalization_finished(window, True)

    window._prepare_recording_for_review.assert_called_once_with()
    window.workspace_stack.setCurrentWidget.assert_not_called()


def test_review_workspace_waits_for_both_preview_jobs():
    video_job = SimpleNamespace(
        id="filmstrip", snapshot=lambda: SimpleNamespace(
            status=SimpleNamespace(value="completed")
        )
    )
    audio_job = SimpleNamespace(
        id="waveform", snapshot=lambda: SimpleNamespace(
            status=SimpleNamespace(value="running")
        )
    )
    window = SimpleNamespace(
        _review_preparation_active=True,
        _review_probe_complete=True,
        _review_required_job_ids={"filmstrip", "waveform"},
        media_jobs=[video_job, audio_job],
        _open_saved_recording=Mock(),
        _set_status=Mock(),
    )

    RecordingWindow._check_review_preparation(window)
    window._open_saved_recording.assert_not_called()

    audio_job.snapshot = lambda: SimpleNamespace(
        status=SimpleNamespace(value="completed")
    )
    RecordingWindow._check_review_preparation(window)
    window._open_saved_recording.assert_called_once_with()


def test_muting_audio_track_mutes_review_player():
    audio_track = Track("Audio 1", is_muted=True)
    audio_track.add_clip(
        Clip(MediaAsset("final.mp4", "final.mp4", 10.0, audio_codec="aac"),
             0.0, 0.0, 10.0)
    )
    timeline = Timeline(tracks=[audio_track])
    window = SimpleNamespace(
        audio_output=Mock(),
        _active_edit_timeline=lambda: timeline,
    )

    RecordingWindow._sync_playback_audio_mute(window)

    window.audio_output.setMuted.assert_called_once_with(True)
