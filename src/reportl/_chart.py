"""Plot numeric observations using Python sequences or DataFrame columns."""

from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from functools import partial
from itertools import islice
from math import isfinite
from typing import Literal, TypedDict, Unpack, cast

from pandas import DataFrame

from . import _lilaq
from ._chart_store import ChartStore, chart_store

Values = Iterable[float]
Scale = Literal["linear", "log"]


class Marker(StrEnum):
    """Point symbols for lines and scatter plots.

    Attributes:
        CIRCLE: Circle ("o"), the scatter default.
        SQUARE: Square ("s").
        DIAMOND: Diamond ("d").
        STAR: Star ("*").
    """

    CIRCLE = "o"
    SQUARE = "s"
    DIAMOND = "d"
    STAR = "*"


class LineStyle(StrEnum):
    """Stroke patterns for lines and horizontal thresholds.

    Attributes:
        SOLID: Continuous line ("-"), the plot default.
        DASHED: Dashes ("--"), the threshold default.
        DOTTED: Dots (":").
        DASH_DOT: Alternating dashes and dots ("-.").
    """

    SOLID = "-"
    DASHED = "--"
    DOTTED = ":"
    DASH_DOT = "-."


def _numbers(values: Values, name: str) -> list[float]:
    if isinstance(values, str):
        raise TypeError(
            f"{name} requires numeric values or a DataFrame column with data="
        )
    try:
        result = [float(v) for v in values]
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} requires numeric values") from exc
    if not result or not all(map(isfinite, result)):
        raise ValueError(f"{name} requires nonempty, finite values")
    return result


@dataclass(kw_only=True)
class Chart:
    """Combine series on shared axes using keyword-only settings.

    All text is literal. By default, series methods copy values immediately.
    Streaming charts defer input validation to their single render.
    Rendering checks colors and scales. Logarithmic coordinates and bounds
    must be positive, including error bars and filled regions. Bars and
    zero-based areas therefore require a linear y axis.

    Attributes:
        title: Chart title, omitted when empty.
        xlabel: Horizontal axis label, empty by default.
        ylabel: Vertical axis label, empty by default.
        caption: Figure caption, omitted when empty.
        legend: Include labeled series in the legend by default.
        xscale: Horizontal scale, "linear" (default) or "log".
        yscale: Vertical scale, "linear" (default) or "log".
        max_points: Optional integer limit of at least 4 per line.
            Longer lines retain endpoints and local minima and maxima.
        streaming: Defer reading series until rendering, then consume them
            once using temporary disk storage. Set this for generator-backed
            multi-series charts. Add all series before rendering.

    Examples:
        >>> from reportl import Chart
        >>> chart = Chart(ylabel="Voltage (V)")
        >>> chart.plot([0, 1], [3.1, 3.3], label="Measured", yerr=[0.1, 0.2])
        >>> chart.axhline(3.2, label="Target")
    """

    title: str = ""
    xlabel: str = ""
    ylabel: str = ""
    caption: str = ""
    legend: bool = True
    xscale: Scale = "linear"
    yscale: Scale = "linear"
    max_points: int | None = None
    streaming: bool = False
    _series: list[_lilaq.Series] = field(default_factory=list, init=False, repr=False)
    _categories: Iterable[str] | None = field(default=None, init=False, repr=False)
    _pending: list[Callable[["Chart"], None]] = field(
        default_factory=list, init=False, repr=False
    )
    _store: ChartStore | None = field(default=None, init=False, repr=False)

    def _add(
        self,
        kind: str,
        x: Values | Iterable[str],
        y: Values,
        *,
        label: str,
        color: str | None,
        marker: Marker | str | None = None,
        linestyle: LineStyle | str = "-",
        yerr: Values | None = None,
        y2: Values | None = None,
    ) -> None:
        if self.streaming:
            self._pending.append(
                partial(
                    Chart._add,
                    kind=kind,
                    x=x,
                    y=y,
                    label=label,
                    color=color,
                    marker=marker,
                    linestyle=linestyle,
                    yerr=yerr,
                    y2=y2,
                )
            )
            return
        if isinstance(x, str):
            raise TypeError("Pass data= when x is a column name")
        categories: Iterable[str] | None = None
        numbers = self._store.numbers if self._store else _numbers
        if kind == "bar" and self._store:
            xs, categories = self._store.bar_coordinates(x)
        elif kind == "bar":
            items = list(x)
            if items and all(isinstance(v, str) for v in items):
                names = [str(v) for v in items]
                if len(set(names)) != len(names):
                    raise ValueError("Bar categories must be unique")
                categories = names
                xs = _numbers(range(len(names)), "x")
            else:
                xs = _numbers(cast(Values, items), "x")
        else:
            xs = numbers(cast(Values, x), "x")
        if self._categories is not None and categories is None:
            raise ValueError("Cannot mix numeric and categorical x coordinates")
        if (
            categories is not None
            and categories != self._categories
            and any(s.kind != "threshold" for s in self._series)
        ):
            raise ValueError("Use the same categories for all bar series")
        ys = numbers(y, "y")
        errors = numbers(yerr, "yerr") if yerr is not None else None
        lower = numbers(y2, "y2") if y2 is not None else None
        if any(len(v) != len(xs) for v in (ys, errors, lower) if v is not None):
            raise ValueError("All coordinates must have the same length")
        if errors and min(errors) < 0:
            raise ValueError("Error bars cannot be negative")
        self._series.append(
            _lilaq.Series(
                kind,
                xs,
                ys,
                label,
                color,
                Marker(marker).value if marker else None,
                LineStyle(linestyle).value,
                errors,
                lower,
            )
        )
        self._categories = categories

    def plot(
        self,
        x: Values,
        y: Values,
        *,
        label: str = "",
        color: str | None = None,
        marker: Marker | str | None = None,
        linestyle: LineStyle | str = "-",
        yerr: Values | None = None,
    ) -> None:
        """Add a line through the points in input order.

        Args:
            x: Nonempty finite horizontal coordinates.
            y: Finite vertical values matching x in length.
            label: Literal legend text, omitted when empty.
            color: Supported name such as "blue" or #RRGGBB. Defaults to
                the next palette color.
            marker: Marker or its string value, none by default.
            linestyle: LineStyle or its string value, solid by default.
            yerr: Optional finite, nonnegative symmetric errors in y units,
                one per point.

        Raises:
            TypeError: If a string is supplied instead of a sequence of values.
            ValueError: For empty, nonfinite or mismatched data,
                negative errors, unknown styles or markers,
                or mixing numeric and categorical x.
        """
        self._add(
            "line",
            x,
            y,
            label=label,
            color=color,
            marker=marker,
            linestyle=linestyle,
            yerr=yerr,
        )

    add_line = plot

    def scatter(
        self,
        x: Values,
        y: Values,
        *,
        label: str = "",
        color: str | None = None,
        marker: Marker | str = "o",
        yerr: Values | None = None,
    ) -> None:
        """Add a scatter series with optional vertical error bars.

        Args:
            x: Nonempty finite horizontal coordinates.
            y: Finite vertical values matching x in length.
            label: Literal legend text, omitted when empty.
            color: Supported name such as "blue" or #RRGGBB. Defaults to
                the next palette color.
            marker: Marker or its string value, circles by default.
            yerr: Optional finite, nonnegative symmetric errors in y units,
                one per point.

        Raises:
            TypeError: If a string is supplied instead of a sequence of values.
            ValueError: For empty, nonfinite or mismatched data,
                negative errors, unknown markers,
                or mixing numeric and categorical x.
        """
        self._add("scatter", x, y, label=label, color=color, marker=marker, yerr=yerr)

    def bar(
        self,
        x: Values | Iterable[str],
        y: Values,
        *,
        label: str = "",
        color: str | None = None,
    ) -> None:
        """Add bars grouped by coordinate or category.

        Args:
            x: Nonempty finite horizontal coordinates. Alternatively, use unique
                string categories in the same order for every series.
            y: Finite vertical values matching x in length.
            label: Literal legend text, omitted when empty.
            color: Supported name such as "blue" or #RRGGBB. Defaults to
                the next palette color.

        Raises:
            TypeError: If a string is supplied instead of a sequence of values.
            ValueError: For empty, nonfinite or mismatched data,
                duplicate or inconsistent categories,
                or mixing numeric and categorical x.
        """
        self._add("bar", x, y, label=label, color=color)

    def fill_between(
        self,
        x: Values,
        y: Values,
        y2: Values | None = None,
        *,
        label: str = "",
        color: str | None = None,
    ) -> None:
        """Fill the area between two curves or down to zero.

        Args:
            x: Nonempty finite horizontal coordinates.
            y: Finite vertical values matching x in length.
            y2: Finite second curve matching x in length. Defaults to zero.
            label: Literal legend text, omitted when empty.
            color: Supported name such as "blue" or #RRGGBB. Defaults to
                the next palette color.

        Raises:
            TypeError: If a string is supplied instead of a sequence of values.
            ValueError: For empty, nonfinite or mismatched data or mixing numeric and categorical x.
        """
        self._add("area", x, y, label=label, color=color, y2=y2)

    def axhline(
        self,
        y: float,
        *,
        label: str = "",
        color: str = "red",
        linestyle: LineStyle | str = "--",
    ) -> None:
        """Add a horizontal threshold alongside a data series.

        Args:
            y: Finite vertical position in axis units.
            label: Literal legend text, omitted when empty.
            color: Supported color name or #RRGGBB, red by default.
            linestyle: LineStyle or its string value, dashed by default.

        Raises:
            ValueError: If y is invalid or the line style is unknown.
        """
        if self.streaming:
            self._pending.append(
                partial(
                    Chart.axhline, y=y, label=label, color=color, linestyle=linestyle
                )
            )
            return
        self._series.append(
            _lilaq.Series(
                "threshold",
                [],
                _numbers([y], "y"),
                label,
                color,
                linestyle=LineStyle(linestyle).value,
            )
        )

    def _fragments(self, *, streaming: bool = True) -> Iterator[str]:
        if not self.streaming:
            yield from _lilaq.fragments(
                self, self._series, self._categories, streaming=streaming
            )
            return
        # The pending calls keep input iterators alive only until this render.
        prepared = replace(self, streaming=False)
        with chart_store() as store:
            prepared._store = store
            pending, self._pending = self._pending, []
            for add in pending:
                add(prepared)
            yield from prepared._fragments()

    def get_content_string(self) -> str:
        """Render the chart as a Typst figure.

        Returns:
            Trusted Typst markup including a scoped Lilaq import.

        Raises:
            ValueError: If there is no data series, max_points is invalid,
                a color or scale is unknown, or a log bound is nonpositive.
        """
        # str.join materializes an iterator. Coalesce fragments so the final
        # join holds one string per block instead of one per coordinate.
        fragments = self._fragments(streaming=False)
        blocks = []
        while batch := list(islice(fragments, 1024)):
            blocks.append("".join(batch))
        return "".join(blocks)


class ChartOptions(TypedDict, total=False):
    data: DataFrame
    title: str
    caption: str
    xlabel: str
    ylabel: str
    legend: bool
    label: str
    color: str
    marker: Marker | str
    linestyle: LineStyle | str
    xscale: Scale
    yscale: Scale
    max_points: int
    yerr: Values


def make_chart(
    kind: str,
    x: Values | Iterable[str],
    y: Values | Sequence[str],
    streaming: bool,
    /,
    **options: Unpack[ChartOptions],
) -> Chart:
    unknown = options.keys() - ChartOptions.__annotations__.keys()
    if unknown:
        raise TypeError(f"Unexpected chart option(s): {', '.join(sorted(unknown))}")
    if kind not in ("line", "scatter") and "yerr" in options:
        raise TypeError("Only lines and scatter plots support yerr")
    if kind != "line" and "max_points" in options:
        raise TypeError("Only lines support max_points")
    data = options.get("data")
    label = options.get("label", "")
    color = options.get("color")
    marker = options.get("marker")
    linestyle = options.get("linestyle", "-")
    if "marker" in options and kind not in ("line", "scatter"):
        raise ValueError("Only lines and scatter plots support markers")
    if "linestyle" in options and kind != "line":
        raise ValueError("Only lines support linestyle")
    chart = Chart(
        streaming=streaming,
        xscale=options.get("xscale", "linear"),
        yscale=options.get("yscale", "linear"),
        max_points=options.get("max_points"),
        title=options.get("title", ""),
        caption=options.get("caption", ""),
        xlabel=options.get("xlabel", ""),
        ylabel=options.get("ylabel", ""),
        legend=options.get("legend", True),
    )
    errors = options.get("yerr")
    # Materialize once so a generator can supply the same errors to each column.
    yerr = _numbers(errors, "yerr") if errors is not None and not streaming else errors
    if data is None:
        chart._add(
            kind,
            x,
            cast(Values, y),
            label=label,
            color=color,
            marker=marker,
            linestyle=linestyle,
            yerr=yerr,
        )
    else:
        columns = [y] if isinstance(y, str) else list(y)
        if (
            not isinstance(x, str)
            or not columns
            or not all(isinstance(col, str) for col in columns)
        ):
            raise ValueError("With data=, specify x and y as column names")
        if not data.columns.is_unique:
            raise ValueError("DataFrame column names must be unique")
        if len(columns) > 1 and label:
            raise ValueError("Multiple series use their column names as labels")
        for column in columns:
            chart._add(
                kind,
                data[x],
                data[column],
                label=label or str(column),
                color=color,
                marker=marker,
                linestyle=linestyle,
                yerr=yerr,
            )
    return chart
