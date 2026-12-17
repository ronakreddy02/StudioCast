from pathlib import Path

import pytest

from media.ffmpeg import FFmpegWrapper


def test_review_session_moves_to_recordings_folder_on_save(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    wrapper = FFmpegWrapper()
    pending = wrapper.create_session_folder()
    final_video = pending / "final.mp4"
    final_video.write_bytes(b"review video")

    saved = wrapper.save_pending_session()

    assert saved.parent == tmp_path / "Videos" / "StudioCast Recordings"
    assert saved.name.startswith("recording_")
    assert (saved / "final.mp4").read_bytes() == b"review video"
    assert not pending.exists()


def test_review_session_can_be_discarded(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    wrapper = FFmpegWrapper()
    pending = wrapper.create_session_folder()
    (pending / "final.mp4").write_bytes(b"review video")

    assert wrapper.discard_pending_session() is True
    assert not pending.exists()
    assert wrapper.session_folder is None


def test_only_pending_sessions_can_be_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    wrapper = FFmpegWrapper()
    wrapper.recordings_folder.mkdir(parents=True)
    outside_session = wrapper.recordings_folder / "old_session"
    outside_session.mkdir()
    wrapper.session_folder = outside_session

    with pytest.raises(ValueError, match="not pending review"):
        wrapper.save_pending_session()
