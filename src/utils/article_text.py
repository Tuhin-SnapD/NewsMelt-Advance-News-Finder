"""Text cleanup shared by the article crawler and extractor."""

import re
import unicodedata

_TAG = re.compile(r"</?([A-Za-z][\w:-]*)(?:\s+[^<>]*)?\s*/?>")
_BLOCK_TAGS = frozenset({
    "article", "blockquote", "br", "div", "h1", "h2", "h3", "h4", "h5", "h6",
    "hr", "li", "ol", "p", "pre", "section", "table", "td", "th", "tr", "ul",
})
_JOIN_CONTROLS = frozenset({"\u200c", "\u200d"})  # ZWNJ and ZWJ
_ASCII_PUNCTUATION = frozenset(".,!?;:()'\"%$-/")


def clean_article_text(text: str | None) -> str:
    """Strip markup and unwanted symbols while keeping multilingual text."""
    if not text:
        return ""

    # Preserve word boundaries at paragraphs and breaks, but not inside inline
    # markup (for example, Ca<em>fé</em> is still one word).
    text = _TAG.sub(
        lambda match: " " if match.group(1).lower() in _BLOCK_TAGS else "",
        text,
    )
    kept = []
    for char in text:
        category = unicodedata.category(char)
        # Combining marks are essential in scripts such as Devanagari.
        if (
            char.isspace()
            or category[0] in "LMN"
            or char in _JOIN_CONTROLS
            or char in _ASCII_PUNCTUATION
            or (not char.isascii() and category.startswith("P"))
        ):
            kept.append(char)
    return " ".join("".join(kept).split())
