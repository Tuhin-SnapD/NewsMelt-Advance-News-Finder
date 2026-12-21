"""Shared text cleaning helpers"""

import re
import unicodedata

# ASCII punctuation the pipeline already kept, plus non-Latin sentence marks
_KEEP = set(".,!?;:()'\"%$-/" "…‚„।॥、。！？，：；（）،؛؟۔"
            "「」『』｢｣〝〞〟＂＇")
# Arabic decimal and thousands separators, so numbers keep their value
_KEEP |= {"\u066b", "\u066c"}
# Zero-width (non-)joiners shape words in Indic and Persian scripts
_JOINERS = {"\u200c", "\u200d"}


def _keep(char: str) -> bool:
    category = unicodedata.category(char)
    return (
        char.isspace()
        or char in _KEEP
        or char in _JOINERS
        or category[0] in "LMN"  # letters, combining marks, numbers
        or category in ("Pd", "Pi", "Pf", "Sc")  # dashes, quotes, currency
    )


def clean_text(text: str) -> str:
    """Collapse whitespace and drop control characters and symbols."""
    text = re.sub(r"\s+", " ", text).strip()
    return "".join(char for char in text if _keep(char))


def remove_punctuation(text: str, keep: str = "") -> str:
    """Drop punctuation and symbols, keeping words in any script."""
    return "".join(
        char for char in text
        if char.isspace()
        or char == "_"
        or char in keep
        or char in _JOINERS
        or unicodedata.category(char)[0] in "LMN"
    )
