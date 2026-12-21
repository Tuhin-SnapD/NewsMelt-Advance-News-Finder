import pytest

from src.utils.text import clean_text


@pytest.mark.parametrize("text", [
    "Café owners in Zürich protest",
    "RBI holds rates at 6.5% — analysts react",
    "हिंदी में खबर",
    "தமிழ் செய்திகள்",
])
def test_keeps_unicode_text(text):
    assert clean_text(text) == text


def test_removes_controls_and_angle_brackets():
    assert clean_text("a\x00b\x07 <tag>\n c") == "ab tag c"
