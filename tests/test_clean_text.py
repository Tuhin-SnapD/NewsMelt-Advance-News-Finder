import pytest

from src.utils.text import clean_text, remove_punctuation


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


@pytest.mark.parametrize("text", ["「速報」", "『速報』", "＂news＂"])
def test_keeps_other_quotation_marks(text):
    assert clean_text(text) == text


def test_remove_punctuation_keeps_vowel_signs():
    assert remove_punctuation("हिंदी में खबर!") == "हिंदी में खबर"
    assert remove_punctuation("Hi, there.", keep=".") == "Hi there."


@pytest.mark.parametrize("text", ["3\u066b5", "1\u066c234\u066b50 \u20ac"])
def test_keeps_arabic_number_separators(text):
    assert clean_text(text) == text
    assert "\u066b" in remove_punctuation(text, keep=".\u066b\u066c")
