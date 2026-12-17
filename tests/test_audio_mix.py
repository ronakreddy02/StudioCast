from pathlib import Path

from media.ffmpeg import FFmpegWrapper


def test_microphone_capture_reduces_noise_and_compresses_loud_phrases(
    tmp_path: Path,
) -> None:
    wrapper = FFmpegWrapper()
    wrapper.session_folder = tmp_path

    command = wrapper.build_microphone_command()
    audio_filter = command[command.index("-af") + 1]

    assert audio_filter == (
        "afftdn=nr=15:nf=-40,"
        "acompressor=threshold=0.1:ratio=2:attack=20:release=250:makeup=1.5"
    )


def test_combined_audio_mix_balances_sources_and_limits_peaks(
    tmp_path: Path,
) -> None:
    wrapper = FFmpegWrapper()
    wrapper.session_folder = tmp_path
    wrapper.record_microphone = True
    wrapper.record_system_audio = True
    timing = {
        "ends": [10.0],
        "ranges": [(0.0, 10.0)],
        "shifts": [0.0],
        "boundaries": [10.0],
        "starts": [0.0],
    }
    wrapper.get_session_timeline_duration = lambda: 10.0
    wrapper.get_source_timing = lambda _source: timing

    command = wrapper.build_final_command()
    graph = command[command.index("-filter_complex") + 1]

    assert "volume=6dB[microphone_sync]" in graph
    assert "volume=8dB[system_audio_sync]" in graph
    assert "normalize=0:weights='0 1 1'" in graph
    assert "alimiter=limit=0.95[audio]" in graph


def test_microphone_only_export_adds_three_decibels(
    tmp_path: Path,
) -> None:
    wrapper = FFmpegWrapper()
    wrapper.session_folder = tmp_path
    wrapper.record_microphone = True
    timing = {
        "ends": [10.0],
        "ranges": [(0.0, 10.0)],
        "shifts": [0.0],
        "boundaries": [10.0],
        "starts": [0.0],
    }
    wrapper.get_session_timeline_duration = lambda: 10.0
    wrapper.get_source_timing = lambda _source: timing

    command = wrapper.build_final_command()
    graph = command[command.index("-filter_complex") + 1]

    assert "volume=3dB[microphone_sync]" in graph
    assert "alimiter=limit=0.95[audio]" in graph
