"""Serialize chart values into scoped Lilaq expressions."""

from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING

from ._pins import LILAQ_VERSION
from ._typst import color as _color
from ._typst import string

if TYPE_CHECKING:
    from ._chart import Chart

_PALETTE = ("#15659b", "#c25423", "#008773", "#8052ac", "#c08512")
_DASH = {"--": "dashed", ":": "dotted", "-.": "dash-dotted"}


@dataclass
class Series:
    kind: str
    x: list[float]
    y: list[float]
    label: str
    color: str | None
    marker: str | None = None
    linestyle: str = "-"
    errors: list[float] | None = None
    lower: list[float] | None = None


def _text(value: str) -> str:
    return string(str(value))


def _points(series: Series, limit: int | None) -> list[int]:
    """Retain the endpoints and both extremes of each consecutive line bucket."""
    n = len(series.x)
    if limit is None or n <= limit or series.kind != "line":
        return list(range(n))
    count = (limit - 2) // 2
    indices = [0]
    for i in range(count):
        bucket = range(1 + i * (n - 2) // count, 1 + (i + 1) * (n - 2) // count)
        indices.extend(
            sorted(
                {
                    min(bucket, key=series.y.__getitem__),
                    max(bucket, key=series.y.__getitem__),
                }
            )
        )
    return [*indices, n - 1]


def _series(
    s: Series,
    color: str,
    limit: int | None,
    legend: bool,
    bar_width: float,
    offset: float,
) -> str:
    indices = _points(s, limit)

    def array(values: list[float]) -> str:
        return "(" + ",".join(str(values[i]) for i in indices) + ",)"

    args = [str(s.y[0])] if s.kind == "threshold" else [array(s.x), array(s.y)]
    if s.label and legend:
        args.append(f"label: {_text(s.label)}")
    if s.kind in ("line", "threshold"):
        stroke = f"paint: {color}, thickness: 1.4pt"
        if s.linestyle != "-":
            stroke += f', dash: "{_DASH[s.linestyle]}"'
        args.append(f"stroke: ({stroke})")
    if s.kind in ("line", "scatter"):
        args.append(f"color: {color}")
        mark = (
            "star"
            if s.marker == "*"
            else s.marker or ("o" if s.kind == "scatter" else None)
        )
        args.append("mark: " + (_text(mark) if mark else "none"))
        if s.errors:
            args.append("yerr: " + array(s.errors))
    elif s.kind == "area":
        args.append(f"fill: {color}.transparentize(65%)")
        if s.lower:
            args.append("y2: " + array(s.lower))
    elif s.kind == "bar":
        args.extend([f"fill: {color}", f"width: {bar_width}", f"offset: {offset}"])
    fn = {
        "line": "plot",
        "scatter": "scatter",
        "bar": "bar",
        "area": "fill-between",
        "threshold": "hlines",
    }[s.kind]
    return f"lq.{fn}({', '.join(args)})"


_namespace = ContextVar("lilaq_namespace", default="preview")


@contextmanager
def package_namespace(*, bundled: bool) -> Generator[None, None, None]:
    """Scope imports to this render, including calls through Chart subclasses."""
    token = _namespace.set("reportl" if bundled else "preview")
    try:
        yield
    finally:
        _namespace.reset(token)


def render(chart: "Chart", series: list[Series], categories: list[str] | None) -> str:
    if not any(s.x for s in series):
        raise ValueError("A chart requires at least one data series")
    if chart.max_points is not None and (
        not isinstance(chart.max_points, int) or chart.max_points < 4
    ):
        raise ValueError("max_points must be an integer of at least 4")
    args = ["width: 95%", "height: 6.4cm"]
    for key in ("title", "xlabel", "ylabel"):
        if value := getattr(chart, key):
            args.append(f"{key}: {_text(value)}")
    for axis, scale in (("x", chart.xscale), ("y", chart.yscale)):
        if scale not in ("linear", "log"):
            raise ValueError("Scale must be linear or log")
        if scale == "log":
            for s in series:
                if any(v <= 0 for v in getattr(s, axis)) or (
                    axis == "y"
                    and (
                        s.kind == "bar"
                        or (s.kind == "area" and (not s.lower or min(s.lower) <= 0))
                        or (s.errors and any(y <= e for y, e in zip(s.y, s.errors)))
                    )
                ):
                    raise ValueError("Log axes require positive coordinates and bounds")
            args.append(f'{axis}scale: "log"')
    if categories:
        ticks = ",".join(f"({i},{_text(label)})" for i, label in enumerate(categories))
        args.append(f"xaxis: (ticks: ({ticks},))")
    bars = [s for s in series if s.kind == "bar"]
    coords = sorted({v for s in bars for v in s.x})
    gap = min((b - a for a, b in pairwise(coords)), default=1)
    if coords and chart.xscale == "log":
        # The entire group extends half its width to the left of the first x.
        gap = min(gap, 2 * coords[0])
    width = gap * 0.8 / max(1, len(bars))
    bar_index = 0
    for i, s in enumerate(series):
        color = _color(s.color or _PALETTE[i % len(_PALETTE)])
        args.append(
            _series(
                s,
                color,
                chart.max_points,
                chart.legend,
                width,
                (bar_index - (len(bars) - 1) / 2) * width,
            )
        )
        if s.kind == "bar":
            bar_index += 1
    diagram = "lq.diagram(\n" + ",\n".join(args) + "\n)"
    caption = f", caption: {_text(chart.caption)}" if chart.caption else ""
    namespace = _namespace.get()
    return (
        f'\n#{{\nimport "@{namespace}/lilaq:{LILAQ_VERSION}" as lq\nfigure('
        + diagram
        + caption
        + ")\n}\n"
    )
