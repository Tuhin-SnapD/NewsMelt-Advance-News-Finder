"""Text cleanup shared by the article crawler and extractor."""

import unicodedata
from html.parser import HTMLParser

_BLOCK_TAGS = frozenset(
    {
        "article",
        "blockquote",
        "br",
        "dd",
        "div",
        "dl",
        "dt",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "hr",
        "li",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "td",
        "th",
        "tr",
        "ul",
    }
)
_SKIP_TEXT_TAGS = frozenset({"script", "style"})
_JOIN_CONTROLS = frozenset({"\u200c", "\u200d"})  # ZWNJ and ZWJ
_ASCII_PUNCTUATION = frozenset(".,!?;:()'\"%$-/")


class _ArticleHTMLParser(HTMLParser):
    """Collect text without splitting words at inline tags."""

    def __init__(self):
        super().__init__()
        self.parts = []
        self._skip_text = False

    def handle_data(self, data):
        if not self._skip_text:
            self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP_TEXT_TAGS:
            self._skip_text = True
        elif tag in _BLOCK_TAGS:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in _SKIP_TEXT_TAGS:
            self._skip_text = False
        elif tag in _BLOCK_TAGS:
            self.parts.append(" ")


def clean_article_text(text: str | None, *, is_html: bool = False) -> str:
    """Normalize article prose. Parse tags only for explicitly provided HTML."""
    if not text:
        return ""

    if is_html:
        parser = _ArticleHTMLParser()
        parser.feed(text)
        parser.close()
        text = "".join(parser.parts)

    kept = []
    for char in text:
        category = unicodedata.category(char)
        # Combining marks are essential in scripts such as Devanagari.
        if (
            char.isspace()
            or category[0] in "LMN"
            or category in {"Sc", "Sm"}  # Prices, signs, and comparisons
            or char in _JOIN_CONTROLS
            or char in _ASCII_PUNCTUATION
            or (not char.isascii() and category.startswith("P"))
        ):
            kept.append(char)
    return " ".join("".join(kept).split())
