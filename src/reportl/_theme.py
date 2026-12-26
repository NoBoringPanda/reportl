"""Shared settings for report typography and test result colors."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from math import isfinite
from types import MappingProxyType

from ._typst import color, string


@dataclass(frozen=True, kw_only=True)
class TextStyle:
    """Font and color overrides for one part of a report.

    Unspecified properties inherit the surrounding Typst settings.

    Attributes:
        font: Literal font family name. Typst tries its bundled Libertinus
            Serif next if the requested family or a glyph is unavailable.
        size: Positive finite size in points. None preserves the size,
            including Typst's default hierarchy for headings.
        color: A chart color name such as "navy" or a #RRGGBB string.

    Raises:
        ValueError: If the font is blank, size is invalid or color is unknown.
    """

    font: str | None = None
    size: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        if self.font is not None and not self.font.strip():
            raise ValueError("font must be a nonempty family name")
        if self.size is not None and (
            isinstance(self.size, bool) or not isfinite(self.size) or self.size <= 0
        ):
            raise ValueError("size must be a positive finite number of points")
        if self.color is not None:
            color(self.color)

    def _options(self) -> str:
        options = []
        if self.font is not None:
            options.append(f'font: ({string(self.font)}, "Libertinus Serif")')
        if self.size is not None:
            options.append(f"size: {self.size}pt")
        if self.color is not None:
            options.append(f"fill: {color(self.color)}")
        return ", ".join(options)


def _palette(values: Mapping[str, str], allowed: set[str]) -> Mapping[str, str]:
    for key, value in values.items():
        if key not in allowed:
            raise ValueError(
                f"Unknown color key {key!r}. Choose from {sorted(allowed)}"
            )
        color(value)
    return MappingProxyType(dict(values))


@dataclass(frozen=True, kw_only=True)
class Theme:
    """Reusable styling for Reporter and TestReporter.

    All settings are optional. Supply only the parts to change. Test-specific
    settings affect TestReporter only. Palette values use the same color
    names and #RRGGBB notation as TextStyle.

    Attributes:
        body: Base text style for the document.
        heading: Style for all heading levels, including the contents title.
        summary: Test summary text. A supplied size scales the title to
            1.4 times that size.
        verdict: Text in individual test results.
        callout: Text in diagnostic messages.
        verdict_colors: Background colors by verdict, keyed by PASS, FAIL,
            ERROR, INCONCLUSIVE or NONE. Also used for the summary status.
        callout_colors: Accent colors by warning, info, error or trace.
            The same color with a lighter tint fills each callout.

    Raises:
        ValueError: If a palette key or color is unknown.

    Examples:
        >>> from pathlib import Path
        >>> from reportl import Reporter, TextStyle, Theme
        >>> theme = Theme(body=TextStyle(size=10), heading=TextStyle(color="#194767"))
        >>> report = Reporter(Path("measurements.pdf"), theme=theme)
    """

    body: TextStyle = TextStyle()
    heading: TextStyle = TextStyle()
    summary: TextStyle = TextStyle()
    verdict: TextStyle = TextStyle()
    callout: TextStyle = TextStyle()
    verdict_colors: Mapping[str, str] = field(default_factory=dict)
    callout_colors: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        verdicts = {"PASS", "FAIL", "ERROR", "INCONCLUSIVE", "NONE"}
        callouts = {"warning", "info", "error", "trace"}
        object.__setattr__(
            self, "verdict_colors", _palette(self.verdict_colors, verdicts)
        )
        object.__setattr__(
            self, "callout_colors", _palette(self.callout_colors, callouts)
        )
