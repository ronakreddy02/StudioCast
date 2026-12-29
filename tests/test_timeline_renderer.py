from pathlib import Path
from types import SimpleNamespace

import pytest

from media import timeline_renderer


def test_render_timeline_writes_new_output_without_changing_source(monkeypatch, tmp_path):
    source = tmp_path / "final.mp4"
    source.write_bytes(b"original recording")
    output = tmp_path / "edited.mp4"
    commands = []

    def fake_run(command, **_kwargs):
        commands.append(command)
        Path(command[-1]).write_bytes(b"edited recording")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(timeline_renderer.subprocess, "run", fake_run)
    timeline_renderer.render_timeline(
        Path("ffmpeg"), source, output, [(2.0, 5.0), (10.0, 14.0)], False
    )

    assert source.read_bytes() == b"original recording"
    assert output.read_bytes() == b"edited recording"
    filter_graph = commands[0][commands[0].index("-filter_complex") + 1]
    assert "trim=start=2.0:end=5.0" in filter_graph
    assert "trim=start=10.0:end=14.0" in filter_graph
    assert "concat=n=2" in filter_graph


def test_render_timeline_removes_partial_output_on_ffmpeg_failure(monkeypatch, tmp_path):
    source = tmp_path / "final.mp4"
    source.write_bytes(b"original recording")
    output = tmp_path / "edited.mp4"

    def fake_run(command, **_kwargs):
        Path(command[-1]).write_bytes(b"partial")
        return SimpleNamespace(returncode=1, stderr="render failed")

    monkeypatch.setattr(timeline_renderer.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="render failed"):
        timeline_renderer.render_timeline(
            Path("ffmpeg"), source, output, [(0.0, 3.0)], True
        )

    assert source.read_bytes() == b"original recording"
    assert not output.exists()


def test_render_timeline_rejects_invalid_ranges_before_starting_ffmpeg(monkeypatch, tmp_path):
    def unexpected_run(*_args, **_kwargs):
        raise AssertionError("FFmpeg should not start for an invalid range")

    monkeypatch.setattr(timeline_renderer.subprocess, "run", unexpected_run)
    with pytest.raises(ValueError, match="invalid source range"):
        timeline_renderer.render_timeline(
            Path("ffmpeg"), tmp_path / "final.mp4", tmp_path / "edited.mp4",
            [(5.0, 5.0)], False,
        )
