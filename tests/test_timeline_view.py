import pytest

from app.ui.timeline.timeline_coordinates import (
    max_scroll_offset,
    pixel_to_time,
    time_to_pixel,
)


def test_timeline_time_and_canvas_pixel_conversions_share_scroll_offset():
    pixel = time_to_pixel(12.5, pixels_per_second=80.0, scroll_offset=200.0)

    assert pixel == 800.0
    assert pixel_to_time(pixel, pixels_per_second=80.0, scroll_offset=200.0) == 12.5


@pytest.mark.parametrize(
    ("duration", "pixels_per_second", "viewport_width", "expected"),
    (
        (60.0, 100.0, 1200.0, 4800),
        (5.0, 100.0, 1200.0, 0),
        (30.0, 50.0, 1500.0, 0),
    ),
)
def test_max_scroll_offset_stays_inside_timeline_content(
    duration, pixels_per_second, viewport_width, expected
):
    assert max_scroll_offset(duration, pixels_per_second, viewport_width) == expected


def test_pixel_before_timeline_start_maps_to_zero():
    assert pixel_to_time(-300.0, pixels_per_second=100.0, scroll_offset=0.0) == 0.0
