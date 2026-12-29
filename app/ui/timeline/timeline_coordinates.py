"""Convert timeline times to the shared horizontal canvas coordinate system."""


def time_to_pixel(time_seconds: float, pixels_per_second: float, scroll_offset: float) -> float:
    return time_seconds * pixels_per_second - scroll_offset


def pixel_to_time(pixel: float, pixels_per_second: float, scroll_offset: float) -> float:
    return max(0.0, (pixel + scroll_offset) / pixels_per_second)


def max_scroll_offset(
    duration_seconds: float, pixels_per_second: float, viewport_width: float
) -> int:
    content_width = duration_seconds * pixels_per_second
    return max(0, int(content_width - viewport_width))


def fit_pixels_per_second(duration_seconds: float, viewport_width: float) -> float:
    """Return a zoom level that fits the timeline into its viewport."""
    if duration_seconds <= 0 or viewport_width <= 0:
        return 100.0
    return min(1000.0, max(0.1, viewport_width / duration_seconds))
