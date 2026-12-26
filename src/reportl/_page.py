"""Configuration for running text, logos and page numbers."""

from dataclasses import KW_ONLY, dataclass
from math import isfinite
from pathlib import Path
from typing import Literal

from ._theme import TextStyle

_Alignment = Literal["left", "center", "right"]
_DEFAULT_STYLE = TextStyle(size=9, color="#415b70")
_Placement = Literal["header-left", "header-right", "footer-left", "footer-right"]


@dataclass(frozen=True)
class Logo:
    """A local image in the header or footer of a PageLayout.

    The image keeps its aspect ratio. Its box is capped at 32% of the
    text width and 12% of the page height to leave space for running text.

    Attributes:
        path: Literal image filename relative to the output directory.
            Typst reads it when compiling, including for a hidden first page.
        width: Positive box width in points, default 84.
        height: Positive box height in points, default 32.
        position: Header or footer edge. Choose "header-left" (default),
            "header-right", "footer-left" or "footer-right".

    Raises:
        ValueError: If a dimension is nonpositive or nonfinite, or the
            requested position is unknown.
    """

    path: str | Path
    _: KW_ONLY
    width: float = 84
    height: float = 32
    position: _Placement = "header-left"

    def __post_init__(self) -> None:
        for name, value in (("width", self.width), ("height", self.height)):
            if isinstance(value, bool) or not isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be a positive finite number of points")
        if self.position not in (
            "header-left",
            "header-right",
            "footer-left",
            "footer-right",
        ):
            raise ValueError(f"Unknown logo position {self.position!r}")


@dataclass(frozen=True, kw_only=True)
class PageLayout:
    """Replace the running header and footer on a fixed-width document.

    Both reporters reserve the same space on every page, measuring wrapped
    text and the logo after the prelude and document settings. The body
    keeps its horizontal margins. Omit page_layout on the reporter to keep
    that reporter's default header, footer and numbering.

    Attributes:
        header: Literal header text, empty by default.
        footer: Literal footer text, empty by default.
        header_align: Alignment within the available space. Choose "left"
            (default), "center" or "right".
        footer_align: Alignment of footer text, or the number alone. Choose
            "left", "center" or "right" (default). With footer text, numbers
            occupy a separate column on its right.
        numbering: "1 / 1" for current and total pages (default), "1" for
            the current page, "i" or "I" for Roman numerals, or None to hide.
        show_on_first_page: Show the header, footer, number and logo on the
            first page. Defaults to True. Page counting always starts at one
            unless changed by custom Typst.
        logo: Optional image at an edge of the header or footer.
        style: Text settings for both regions. Defaults to slate at 9 pt.

    Raises:
        ValueError: If either alignment or the numbering format is unknown.

    Examples:
        >>> from pathlib import Path
        >>> from reportl import PageLayout, Reporter
        >>> layout = PageLayout(header="Inspection #4", footer="QA", numbering="1")
        >>> report = Reporter(Path("qa.pdf"), page_layout=layout)
    """

    header: str = ""
    footer: str = ""
    header_align: _Alignment = "left"
    footer_align: _Alignment = "right"
    numbering: Literal["1 / 1", "1", "i", "I"] | None = "1 / 1"
    show_on_first_page: bool = True
    logo: Logo | None = None
    style: TextStyle = _DEFAULT_STYLE

    def __post_init__(self) -> None:
        for alignment in (self.header_align, self.footer_align):
            if alignment not in ("left", "center", "right"):
                raise ValueError(f"Unknown alignment {alignment!r}")
        if self.numbering not in ("1 / 1", "1", "i", "I", None):
            raise ValueError(f"Unknown numbering format {self.numbering!r}")
