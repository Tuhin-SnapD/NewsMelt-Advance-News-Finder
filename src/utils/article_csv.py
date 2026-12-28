"""Keep spreadsheet formula prefixes out of exported article cells."""

import csv
from pathlib import Path

import pandas as pd

# An apostrophe signals literal text. A word joiner distinguishes our prefix
# from an article's own leading apostrophe, including in older CSVs.
_PREFIX = "'\u2060"


def _needs_prefix(value: str) -> bool:
    if not value:
        return False
    first = value[0]
    return (
        first in "=+-@＝＋－＠"
        or first.isspace()
        or not first.isprintable()
        or value.startswith(_PREFIX)
    )


def encode_cell(value):
    """Escape the prefix itself so decoding once always restores the input."""
    if isinstance(value, str) and _needs_prefix(value):
        return _PREFIX + value
    return value


def decode_cell(value: str) -> str:
    """Remove one export prefix and leave ordinary quoted prose intact."""
    if value.startswith(_PREFIX):
        original = value[len(_PREFIX) :]
        if _needs_prefix(original):
            return original
    return value


def read_article_csv(path: Path) -> pd.DataFrame:
    """Preserve textual values such as 001 and NA. Empty fields remain missing."""
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    return frame.map(decode_cell, na_action="ignore")


def write_article_csv(frame: pd.DataFrame, path: Path) -> None:
    """Protect each new CSV without changing the text used for analysis."""
    frame.map(encode_cell, na_action="ignore").to_csv(
        path, index=False, quoting=csv.QUOTE_ALL
    )
