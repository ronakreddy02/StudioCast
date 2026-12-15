import pytest
from uuid import UUID

from domain.marker import Marker


# 1. Successful Marker creation
def test_marker_creation():
    marker = Marker("Introduction", 10.0)

    assert marker.name == "Introduction"
    assert marker.position == 10.0


# 2. Default values
def test_marker_default_values():
    marker = Marker("Introduction", 10.0)

    assert marker.color == "yellow"
    assert marker.description == ""
    assert isinstance(marker.id, UUID)


# 3. UUID uniqueness
def test_marker_uuid_uniqueness():
    marker_1 = Marker("Intro", 10.0)
    marker_2 = Marker("Outro", 20.0)

    assert marker_1.id != marker_2.id


# 4. Reject non-string name
def test_marker_rejects_invalid_name_type():
    with pytest.raises(TypeError):
        Marker(123, 10.0)


# 5. Reject empty name
def test_marker_rejects_empty_name():
    with pytest.raises(ValueError):
        Marker("", 10.0)


# 6. Reject whitespace-only name
def test_marker_rejects_whitespace_name():
    with pytest.raises(ValueError):
        Marker("   ", 10.0)


# 7. Trim name whitespace
def test_marker_trims_name():
    marker = Marker("  Introduction  ", 10.0)

    assert marker.name == "Introduction"


# 8. Reject string position
def test_marker_rejects_string_position():
    with pytest.raises(TypeError):
        Marker("Intro", "10")


# 9. Reject boolean position
def test_marker_rejects_boolean_position():
    with pytest.raises(TypeError):
        Marker("Intro", True)


# 10. Reject negative position
def test_marker_rejects_negative_position():
    with pytest.raises(ValueError):
        Marker("Intro", -10.0)


# 11. Reject NaN position
def test_marker_rejects_nan_position():
    with pytest.raises(ValueError):
        Marker("Intro", float("nan"))


# 12. Reject infinite position
def test_marker_rejects_infinite_position():
    with pytest.raises(ValueError):
        Marker("Intro", float("inf"))


# 13. Allow zero position
def test_marker_allows_zero_position():
    marker = Marker("Beginning", 0)

    assert marker.position == 0.0


# 14. Normalize predefined colors
def test_marker_normalizes_predefined_color():
    marker = Marker("Intro", 10.0, color="RED")

    assert marker.color == "red"


# 15. Normalize HEX color
def test_marker_normalizes_hex_color():
    marker = Marker("Intro", 10.0, color="#ff5733")

    assert marker.color == "#FF5733"


# 16. Reject invalid color
def test_marker_rejects_invalid_color():
    with pytest.raises(ValueError):
        Marker("Intro", 10.0, color="orange")


# 17. Reject invalid HEX color
def test_marker_rejects_invalid_hex_color():
    with pytest.raises(ValueError):
        Marker("Intro", 10.0, color="#GG0000")


# 18. Description validation
def test_marker_description_validation():
    valid_description = "A" * 200

    marker = Marker(
        "Introduction",
        10.0,
        description=valid_description
    )

    assert len(marker.description) == 200

    with pytest.raises(ValueError):
        Marker(
            "Outro",
            20.0,
            description="A" * 201
        )

    with pytest.raises(TypeError):
        Marker(
            "Outro",
            20.0,
            description=123
        )