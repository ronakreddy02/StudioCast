"""Render the edited ranges from a finalized recording into a new MP4."""

import subprocess
from pathlib import Path


def render_timeline(
    ffmpeg_path: Path,
    source_path: Path,
    output_path: Path,
    source_ranges: list[tuple[float, float]],
    mute_audio: bool,
) -> None:
    if not source_ranges:
        raise ValueError("The timeline has no video clips to render")

    filters = []
    concat_inputs = []
    for index, (source_in, source_out) in enumerate(source_ranges):
        if source_out <= source_in:
            raise ValueError("Timeline clip has an invalid source range")
        filters.append(
            f"[0:v:0]trim=start={source_in}:end={source_out},"
            f"setpts=PTS-STARTPTS[v{index}]"
        )
        audio_filter = (
            f"[0:a:0]atrim=start={source_in}:end={source_out},"
            f"asetpts=PTS-STARTPTS"
        )
        if mute_audio:
            audio_filter += ",volume=0"
        filters.append(f"{audio_filter}[a{index}]")
        concat_inputs.extend((f"[v{index}]", f"[a{index}]"))

    filters.append(
        "".join(concat_inputs)
        + f"concat=n={len(source_ranges)}:v=1:a=1[outv][outa]"
    )
    common_options = [
        str(ffmpeg_path), "-y", "-loglevel", "error", "-i", str(source_path),
        "-filter_complex", ";".join(filters),
        "-map", "[outv]", "-map", "[outa]",
    ]
    encoders = (
        ["-c:v", "h264_qsv", "-b:v", "5M", "-bf", "0"],
        ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"],
    )
    last_error = "FFmpeg could not render the timeline"
    for video_encoder in encoders:
        command = [
            *common_options,
            *video_encoder,
            "-c:a", "aac", "-b:a", "192k", str(output_path),
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode == 0 and output_path.is_file() and output_path.stat().st_size:
            return
        last_error = result.stderr.strip() or last_error
        output_path.unlink(missing_ok=True)

    raise RuntimeError(last_error)
