"""Serialize chart values into scoped Lilaq expressions."""

from collections.abc import Generator, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ._chart_store import Column, bar_gap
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
    x: Column
    y: Column
    label: str
    color: str | None
    marker: str | None = None
    linestyle: str = "-"
    errors: Column | None = None
    lower: Column | None = None


def _text(value: str) -> str:
    return string(str(value))


def _selected(series: Series, values: Column, limit: int | None) -> Iterator[float]:
    """Retain aligned values at the first minimum and maximum of each bucket."""
    n = len(series.x)
    if limit is None or n <= limit or series.kind != "line":
        yield from values
        return
    count = (limit - 2) // 2
    pairs = enumerate(zip(series.y, values, strict=True))
    yield next(pairs)[1][1]
    for i in range(count):
        size = (i + 1) * (n - 2) // count - i * (n - 2) // count
        low = high = next(pairs)
        for _ in range(size - 1):
            point = next(pairs)
            if point[1][0] < low[1][0]:
                low = point
            if point[1][0] > high[1][0]:
                high = point
        if low[0] > high[0]:
            low, high = high, low
        yield low[1][1]
        if low[0] != high[0]:
            yield high[1][1]
    yield next(pairs)[1][1]


def _series(
    s: Series,
    color: str,
    limit: int | None,
    legend: bool,
    bar_width: float,
    offset: float,
) -> Iterator[str]:
    def array(values: Column) -> Iterator[str]:
        yield "("
        for value in _selected(s, values, limit):
            yield f"{value},"
        yield ")"

    fn = {
        "line": "plot",
        "scatter": "scatter",
        "bar": "bar",
        "area": "fill-between",
        "threshold": "hlines",
    }[s.kind]
    yield f"lq.{fn}("
    if s.kind == "threshold":
        yield str(next(iter(s.y)))
    else:
        yield from array(s.x)
        yield ", "
        yield from array(s.y)
    args = []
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
    elif s.kind == "area":
        args.append(f"fill: {color}.transparentize(65%)")
    elif s.kind == "bar":
        args.extend([f"fill: {color}", f"width: {bar_width}", f"offset: {offset}"])
    for arg in args:
        yield ", " + arg
    if s.errors:
        yield ", yerr: "
        yield from array(s.errors)
    if s.lower:
        yield ", y2: "
        yield from array(s.lower)
    yield ")"


_namespace = ContextVar("lilaq_namespace", default="preview")


@contextmanager
def package_namespace(*, bundled: bool) -> Generator[None, None, None]:
    """Scope imports to this render, including calls through Chart subclasses."""
    token = _namespace.set("reportl" if bundled else "preview")
    try:
        yield
    finally:
        _namespace.reset(token)


def fragments(
    chart: "Chart",
    series: list[Series],
    categories: Iterable[str] | None,
    *,
    streaming: bool = True,
) -> Iterator[str]:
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
    namespace = _namespace.get()
    yield f'\n#{{\nimport "@{namespace}/lilaq:{LILAQ_VERSION}" as lq\nfigure(lq.diagram(\n'
    yield ",\n".join(args)
    if categories:
        yield ",\nxaxis: (ticks: ("
        for i, label in enumerate(categories):
            if i:
                yield ","
            yield f"({i},{_text(label)})"
        yield ",))"
    bars = [s for s in series if s.kind == "bar"]
    gap = (
        bar_gap((v for s in bars for v in s.x), chart.xscale == "log", streaming)
        if bars
        else 1.0
    )
    width = gap * 0.8 / max(1, len(bars))
    bar_index = 0
    for i, s in enumerate(series):
        color = _color(s.color or _PALETTE[i % len(_PALETTE)])
        yield ",\n"
        yield from _series(
            s,
            color,
            chart.max_points,
            chart.legend,
            width,
            (bar_index - (len(bars) - 1) / 2) * width,
        )
        if s.kind == "bar":
            bar_index += 1
    yield "\n)"
    if chart.caption:
        yield f", caption: {_text(chart.caption)}"
    yield ")\n}\n"
