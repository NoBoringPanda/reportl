"""Serialize literal strings and validated colors in Typst expressions."""

import re

_COLORS = {
    "blue",
    "red",
    "green",
    "black",
    "white",
    "gray",
    "orange",
    "purple",
    "teal",
    "navy",
    "aqua",
    "yellow",
    "lime",
    "maroon",
    "olive",
    "silver",
    "fuchsia",
}

_TEXT_ESCAPES = {code: f"\\u{{{code:x}}}" for code in range(32)}
_TEXT_ESCAPES.update(
    str.maketrans({'"': r"\"", "\\": r"\\", "\n": r"\n", "\r": r"\r", "\t": r"\t"})
)


def string(value: str) -> str:
    """Quote literal text for use in Typst code, including control characters."""
    return f'"{value.translate(_TEXT_ESCAPES)}"'


def color(value: str) -> str:
    if value in _COLORS:
        return value
    if re.fullmatch(r"#[a-fA-F0-9]{6}", value):
        return f'rgb("{value}")'
    raise ValueError(f"Unknown color {value!r}. Use a Typst color name or #RRGGBB")
