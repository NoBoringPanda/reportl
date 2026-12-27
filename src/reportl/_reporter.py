"""`Reporter` - Class that contains the state necessary to create a report."""

import errno
import hashlib
import os
import re
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from importlib.resources import files
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Protocol, Self, Unpack, runtime_checkable

import typst
from pandas import DataFrame

from ._chart import Chart, ChartOptions, Values, make_chart
from ._lilaq import package_namespace
from ._packages import PackageMode, resolve_packages
from ._page import PageLayout
from ._stream import SourceStream
from ._theme import Theme
from ._typst import string


def _compiler_message(error: typst.TypstError, source: Path) -> str:
    """Map Typst's in-memory input to its saved copy in diagnostic headers."""
    diagnostic = (getattr(error, "diagnostic", None) or "").rstrip()
    message = str(error)
    if not diagnostic:
        return f"Typst compilation failed for {source}: {message}"
    if message not in diagnostic:
        diagnostic = f"{message}\n{diagnostic}"

    # Leave locations in imported files and literal text in excerpts intact.
    def replace_location(match: re.Match[str]) -> str:
        if match[2] and Path(os.path.abspath(match[2])) != Path(
            os.path.abspath(source.parent)
        ):
            return match[0]
        return f"{match[1]}{source}"

    displayed = re.sub(
        r"(?m)^( *┌─ )(.*[/\\])?__typst_py_bytes__\.typ(?=:\d+:\d+)",
        replace_location,
        diagnostic,
    )
    if displayed == diagnostic:
        return f"Typst compilation failed for {source}\n{diagnostic}"
    return displayed


def plain_text(value: str) -> str:
    """Encode literal text for a Typst markup field.

    Apply once before combining data with trusted markup. Keep the result
    outside quoted strings and code expressions.

    Args:
        value: Text to display literally, including Typst punctuation.

    Returns:
        A Typst string expression terminated so adjacent punctuation stays
        in markup mode.

    Examples:
        >>> from reportl import plain_text
        >>> paragraph = "*Result* " + plain_text("#1") + "."
    """
    # End code mode before any punctuation supplied by the caller.
    return f"#{string(value)};"


@dataclass
class Report:
    """Paths for a compiled report and its saved Typst source.

    Attributes:
        output: PDF path supplied to the reporter.
    """

    output: Path
    _source: Path | None = field(default=None, init=False, repr=False, compare=False)

    @property
    def source(self) -> Path:
        """Path to the saved source beside the PDF.

        The filename normally appends .typ to the full PDF name. If that
        name is too long, the file uses a hash of the PDF name instead.
        """
        return self._source or self.output.with_name(self.output.name + ".typ")

    def _save_source(self, source: bytes) -> None:
        """Atomically publish the report's source before compilation."""
        target = self.source
        temporary = None
        try:
            with NamedTemporaryFile(dir=target.parent, delete=False) as file:
                temporary = Path(file.name)
                file.write(source)
            self._publish(temporary)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def _publish(self, temporary: Path) -> None:
        target = self.source
        try:
            temporary.replace(target)
        except OSError as error:
            # Windows reports ERROR_FILENAME_EXCED_RANGE for long paths.
            if (
                error.errno != errno.ENAMETOOLONG
                and getattr(error, "winerror", None) != 206
            ):
                raise
            digest = hashlib.sha256(os.fsencode(self.output.name)).hexdigest()
            target = self.output.with_name(f"reportl-{digest}.typ")
            temporary.replace(target)
            self._source = target


@runtime_checkable
class TypstContent(Protocol):
    """Interface for objects that contribute trusted Typst source.

    Implement get_content_string() on your own class. Inheriting from
    this protocol is optional.
    """

    def get_content_string(self) -> str:
        """Render this component for insertion into the document.

        Returns:
            Trusted Typst markup, including any needed separators.
        """


@runtime_checkable
class FragmentContent(Protocol):
    """Optional one-pass interface for streaming components."""

    def iter_content(self) -> Iterable[str]: ...


Content = TypstContent | FragmentContent
Text = str | Iterable[str]


def _fragments(content: Content) -> Iterable[str]:
    if isinstance(content, FragmentContent):
        return content.iter_content()
    if (
        isinstance(content, Chart)
        and type(content).get_content_string is Chart.get_content_string
    ):
        return content._fragments()
    return (content.get_content_string(),)


def _text_chunks(value: Text) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    else:
        yield from value


class _Component:
    """Share the same markup between streaming and in-memory rendering."""

    def iter_content(self) -> Iterable[str]:
        raise NotImplementedError

    def get_content_string(self) -> str:
        return "".join(self.iter_content())


def _encode_content(contents: Iterable[TypstContent]) -> bytes:
    """Keep only one component's Unicode markup alongside the UTF-8 buffer."""
    stream = BytesIO()
    for component in contents:
        stream.write(component.get_content_string().encode("utf-8"))
    return stream.getvalue()


class Prelude:
    """Trusted Typst imports, settings or definitions before document content."""

    def __init__(self, prelude: str) -> None:
        """Store source to insert verbatim.

        Args:
            prelude: Trusted Typst source. Include a trailing newline to
                separate statements from the next component.
        """
        self._prelude = prelude

    @staticmethod
    def from_file(path: str | Path) -> "Prelude":
        """Read a trusted UTF-8 Typst library for inclusion in the source.

        The file is read once and inlined. Imports and asset paths inside
        it resolve relative to the output directory at compilation time.

        Args:
            path: Local file to read, relative to the current working
                directory or absolute.

        Returns:
            A prelude containing the file with a final newline if needed.

        Raises:
            OSError: If the file cannot be read.
            UnicodeDecodeError: If the file is not UTF-8.
        """
        source = Path(path).read_text(encoding="utf-8")
        if source and not source.endswith("\n"):
            source += "\n"
        return Prelude(source)

    def get_content_string(self) -> str:
        """Read the stored prelude.

        Returns:
            The original source without added whitespace.
        """
        return self._prelude


class Paragraph(_Component):
    """Wrap an entire stream of text in a single nonempty paragraph."""

    def __init__(self, content: Text | None = None):
        self._content = content

    def iter_content(self) -> Iterator[str]:
        if self._content is None:
            return
        started = False
        for part in _text_chunks(self._content):
            if part == "":
                continue
            if not started:
                yield "#par(["
                started = True
            yield part
        if started:
            yield "])\n"


class PageBreak:
    """Force a new page in the Typst document."""

    def get_content_string(self) -> str:
        return "\n#pagebreak()\n"


def _validate_depth(value: int, name: str, *, minimum: int = 1) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise ValueError(f"{name} must be an integer of at least {minimum}")


class _BookmarkSettings:
    """Apply the depth limit to both generated headings and custom Typst."""

    def __init__(self, depth: int) -> None:
        _validate_depth(depth, "bookmark_depth", minimum=0)
        self.depth = depth

    def get_content_string(self) -> str:
        settings = "#set heading(bookmarked: false)\n"
        if self.depth:
            # Match resolved levels, including the offset of a nested document.
            settings += (
                f"#show selector.or(..range(1, {self.depth + 1})"
                ".map(n => heading.where(level: n))): set heading(bookmarked: auto)\n"
            )
        return settings


class _ThemeSettings:
    def __init__(self, theme: Theme) -> None:
        self.theme = theme

    def get_content_string(self) -> str:
        settings = ""
        if body := self.theme.body._options():
            settings += f"#set text({body})\n"
        if heading := self.theme.heading._options():
            settings += f"#show heading: set text({heading})\n"
        return settings


class _TableOfContents(_Component):
    def __init__(self, title: Text | None, depth: int | None) -> None:
        if depth is not None:
            _validate_depth(depth, "depth")
        self.title = title
        self.depth = depth

    def iter_content(self) -> Iterator[str]:
        yield "#outline(title: "
        if self.title is None:
            yield "none"
        else:
            yield "["
            yield from _text_chunks(self.title)
            yield "]"
        if self.depth is not None:
            yield f", depth: {self.depth}"
        yield ")\n"


class Heading(_Component):
    """Wrapper for Typst headings."""

    def __init__(
        self,
        content: Text,
        *,
        level: int = 1,
        outlined: bool | None = None,
        bookmarked: bool | None = None,
    ) -> None:
        _validate_depth(level, "level")
        options = f"depth: {level}, "
        for key, value in (("outlined", outlined), ("bookmarked", bookmarked)):
            if value is not None:
                options += f"{key}: {'true' if value else 'false'}, "
        self._options = options
        self._content = content

    def iter_content(self) -> Iterator[str]:
        yield f"#heading({self._options}["
        yield from _text_chunks(self._content)
        yield "])"


class Image:
    """A file-backed Typst image suitable for Reporter.add_figure()."""

    def __init__(
        self, path: str | Path, *, width: str | None = None, height: str | None = None
    ) -> None:
        """Describe an image to load during compilation.

        Args:
            path: Literal image filename relative to the output PDF directory.
            width: Trusted Typst length or percentage such as "10cm" or "80%".
                Omit to use Typst's default sizing.
            height: Optional trusted Typst length or percentage. When both
                dimensions are set, fit the entire image inside the box
                without cropping or stretching it.
        """
        self._path = Path(path).as_posix()
        self._width = width
        self._height = height

    def get_content_string(self) -> str:
        """Build an image expression without reading the file.

        Returns:
            Typst markup with a quoted path and optional dimensions.
        """
        path = string(self._path)
        width = f", width: {self._width}" if self._width is not None else ""
        height = f", height: {self._height}" if self._height is not None else ""
        fit = ', fit: "contain"' if width and height else ""
        return f"#image({path}{width}{height}{fit})\n"


class _PageSettings:
    def __init__(self, layout: PageLayout) -> None:
        self.layout = layout

    def get_content_string(self) -> str:
        layout = self.layout
        template = (
            files("reportl")
            .joinpath("typst")
            .joinpath("components")
            .joinpath("pages.typ")
        )
        options = [
            f"header: {string(layout.header)}",
            f"footer: {string(layout.footer)}",
            f"header-align: {layout.header_align}",
            f"footer-align: {layout.footer_align}",
            f"first: {'true' if layout.show_on_first_page else 'false'}",
        ]
        if layout.numbering is not None:
            options.append(f"numbering: {string(layout.numbering)}")
        if style := layout.style._options():
            options.append(f"style: ({style})")
        if logo := layout.logo:
            image = Image(
                logo.path,
                width=f"calc.min(w, {logo.width}pt)",
                height=f"calc.min(h, {logo.height}pt)",
            )
            options.append(f"position: {string(logo.position)}")
            options.append(f"logo: (w, h) => [{image.get_content_string().strip()}]")
        source = template.read_text(encoding="utf-8")
        return f"\n{source}\n#show: report-pages.with(\n  {', '.join(options)}\n)\n"


class _Wrapper(_Component):
    """Expose the nested component for package resolution before rendering."""

    @property
    def wrapped_content(self) -> Content | None:
        raise NotImplementedError


def _uses_chart(content: Content | None) -> bool:
    while isinstance(content, _Wrapper):
        content = content.wrapped_content
    return isinstance(content, Chart)


class Figure(_Wrapper):
    """Wrap Typst content in a numbered figure with a caption."""

    def __init__(self, content: Content, caption: Text):
        self.content = content
        self._caption = caption

    @property
    def wrapped_content(self) -> Content:
        return self.content

    def get_content_string(self) -> str:
        # Deferred rendering honors legacy overrides even if a component
        # also offers a streaming method.
        if isinstance(self.content, TypstContent):
            return f"#figure([\n{self.content.get_content_string()}], caption: [{self._caption}])\n"
        return super().get_content_string()

    def iter_content(self) -> Iterator[str]:
        yield "#figure([\n"
        yield from _fragments(self.content)
        yield "], caption: ["
        yield from _text_chunks(self._caption)
        yield "])\n"


class _Rows(_Component):
    def __init__(
        self, columns: Sequence[object], rows: Iterable[Iterable[object]]
    ) -> None:
        self.columns = columns
        self.rows = rows

    def iter_content(self) -> Iterator[str]:
        width = len(self.columns)
        if not width:
            raise ValueError("A table requires at least one column")
        yield f"#table(columns: {width},table.header("
        for column in self.columns:
            yield "["
            yield str(column)
            yield "],"
        yield ")"
        for number, row in enumerate(self.rows, 1):
            count = 0
            for count, value in enumerate(row, 1):
                if count > width:
                    break
                # Adjacent content blocks would become arguments to table.header.
                yield ",["
                yield str(value)
                yield "]"
            if count != width:
                raise ValueError(f"Row {number} must have {width} cells")
        yield ")"


class Table(_Component):
    """Wrapper for Typst tables."""

    def __init__(self, content: DataFrame) -> None:
        self._data_frame = content

    def iter_content(self) -> Iterator[str]:
        # Keep column scalars intact. iterrows() can round large integers,
        # and itertuples() widens float32 readings to Python floats.
        arrays = (series.array for _, series in self._data_frame.items())
        yield from _Rows(
            tuple(self._data_frame.columns), zip(*arrays, strict=True)
        ).iter_content()


class DocumentContent(TypstContent):
    """Document settings with optional support for editing metadata.

    Reporter factories only need to return TypstContent. Call these
    setters yourself when preparing a document.
    """

    def add_title(self, title: str):
        """Set the document title.

        Args:
            title: Trusted Typst markup for the document title.
        """

    def add_author(self, author: str):
        """Set the document author.

        Args:
            author: Trusted text inserted inside a Typst string. Escape quotes
                and backslashes before passing it.
        """


class PlainDocument:
    """Default document settings, initially empty.

    Each setter appends a trusted Typst statement in call order.
    """

    def __init__(self) -> None:
        """Start with no document settings."""
        self._content = ""

    def add_title(self, title: str) -> None:
        """Set the document title.

        Args:
            title: Trusted Typst markup for the document title.
        """
        self._content += f"#set document(title: [{title}])\n"

    def add_author(self, author: str) -> None:
        """Set the document author.

        Args:
            author: Trusted text inserted inside a Typst string. Escape quotes
                and backslashes before passing it.
        """
        self._content += f'#set document(author: "{author}")\n'

    def get_content_string(self) -> str:
        """Collect the document settings.

        Returns:
            Typst statements in insertion order, or an empty string.
        """
        return self._content


class Reporter:
    """Build a PDF by appending content in reading order.

    Markup fields accept trusted Typst. Use plain_text() for literal data
    in those fields. Call create_report() to write the files. In streaming
    mode, each addition consumes its inputs immediately. An error during
    writing aborts the stream. Use a with block for early exits.

    Examples:
        >>> from pathlib import Path
        >>> from tempfile import TemporaryDirectory
        >>> from reportl import Reporter, Prelude
        >>> with TemporaryDirectory() as folder:
        ...     settings = Prelude("#set text(size: 10pt);")
        ...     report = Reporter(Path(folder) / "run.pdf",
        ...                       document_factory=lambda: settings)
        ...     report.add_text("*Ready*")
        ...     files = report.create_report()
        ...     assert files.output.is_file() and files.source.name == "run.pdf.typ"
    """

    def __init__(
        self,
        report_file: Path,
        *,
        streaming: bool = False,
        package_mode: PackageMode = PackageMode.AUTO,
        prelude: Content | None = None,
        document_factory: Callable[[], Content] | None = None,
        bookmark_depth: int | None = None,
        theme: Theme | None = None,
        page_layout: PageLayout | None = None,
    ):
        """Set up a report and optionally open a temporary source file.

        Args:
            report_file: Destination PDF path. Its parent directory must exist
                when compiling and serves as the Typst root.
            streaming: Consume additions immediately on the calling thread.
                Requires an existing directory. Call create_report() once
                to publish, or close() to discard. A with block cleans up
                unfinished work. Defaults to deferred in-memory rendering.
            package_mode: Built-in chart policy. AUTO prefers the installed
                bundle, otherwise Typst may download uncached packages.
            prelude: Optional trusted source before the document settings.
            document_factory: Zero-argument callable invoked once now. Its
                result must provide get_content_string() or, in streaming
                mode, iter_content(). PlainDocument adds no settings.
            bookmark_depth: Maximum heading level for PDF bookmarks. Zero
                hides them. None preserves Typst's default of bookmarking
                outlined headings at any level. An explicit bookmarked
                setting on a heading takes precedence.
            theme: Optional body and heading styles applied before the
                prelude. None keeps the original Typst styles.
            page_layout: Optional running text, logo and page numbering.
                Applied after the prelude and document factory. None leaves
                page settings unchanged.

        Raises:
            ValueError: If package_mode is unknown or bookmark_depth is
                not a nonnegative integer or None.
            TypeError: If the factory result lacks the content interface.
            OSError: If streaming cannot open or write the temporary file.
        """
        self._package_mode = PackageMode(package_mode)
        self._report_file = report_file
        self._contents: list[TypstContent] = []

        self._stream = SourceStream(report_file.parent) if streaming else None
        self._packages: Path | None = None
        self._resolved = False
        self._writing = False
        try:
            if bookmark_depth is not None:
                self.add_custom_content(_BookmarkSettings(bookmark_depth))
            if theme is not None:
                self.add_custom_content(_ThemeSettings(theme))

            if prelude:
                self.add_custom_content(prelude)

            factory = document_factory
            d = factory() if callable(factory) else PlainDocument()

            self.add_custom_content(d)
            if page_layout is not None:
                self.add_custom_content(_PageSettings(page_layout))

        except BaseException:
            self.close()
            raise

    def __enter__(self) -> Self:
        if self._stream:
            self._stream.check_open()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        """Discard unfinished streaming output. Safe to call more than once."""
        if self._stream:
            self._stream.close()

    def _text(self, value: Text) -> Text:
        # Capture new one-shot inputs once in deferred mode for repeat renders.
        if self._stream or isinstance(value, str):
            return value
        return "".join(value)

    @property
    def report_file(self) -> Path:
        """Destination PDF path supplied at construction."""
        return self._report_file

    def add_text(self, text: Text):
        """Append a paragraph unless the text is empty.

        Args:
            text: Trusted markup or chunks forming one paragraph. Use
                plain_text() for literal input.
        """
        self.add_custom_content(Paragraph(self._text(text)))

    def add_page_break(self) -> None:
        """Start the following content on a new page."""
        self.add_custom_content(PageBreak())

    def add_table_of_contents(
        self, *, title: Text | None = "Contents", depth: int | None = None
    ) -> None:
        """Insert a linked table of contents at the current position.

        Include outlined headings throughout the report, even unnumbered
        ones. Typst resolves the page numbers and omits the contents title
        from the entries. PDF bookmarks have their own depth setting.

        Args:
            title: Trusted markup or chunks above the entries. Pass None to
                omit the title. Defaults to "Contents".
            depth: Deepest heading level to include, starting at 1.
                None uses the document default, normally all levels.

        Raises:
            ValueError: If depth is neither a positive integer nor None.

        Examples:
            >>> from pathlib import Path
            >>> from reportl import Reporter
            >>> report = Reporter(Path("survey.pdf"), bookmark_depth=2)
            >>> report.add_table_of_contents(depth=1)
            >>> report.add_page_break()
            >>> report.add_heading("Results")
            >>> report.add_heading("Measurements", level=2)
        """
        self.add_custom_content(
            _TableOfContents(self._text(title) if title is not None else None, depth)
        )

    def add_heading(
        self,
        heading: Text,
        *,
        level: int = 1,
        outlined: bool | None = None,
        bookmarked: bool | None = None,
    ) -> None:
        """Append a heading at the requested depth.

        Args:
            heading: Trusted markup or chunks forming one heading.
            level: Positive depth, starting at 1 for a top-level heading.
            outlined: Whether to include the heading in printed contents,
                subject to their depth. None inherits Typst's setting
                (normally True).
            bookmarked: Whether to create a PDF bookmark, overriding any
                depth limit. None follows the document settings, normally
                matching outlined within the bookmark depth.

        Raises:
            ValueError: If level is not a positive integer.
        """
        self.add_custom_content(
            Heading(
                self._text(heading),
                level=level,
                outlined=outlined,
                bookmarked=bookmarked,
            )
        )

    def add_image(
        self,
        path: str | Path,
        *,
        caption: Text | None = None,
        width: str | None = None,
        height: str | None = None,
    ) -> None:
        """Append an image, optionally as a numbered figure.

        Args:
            path: Literal path relative to the PDF directory. The file must
                be available when create_report() compiles the document.
            caption: Trusted markup or chunks. None leaves the image unwrapped.
            width: Trusted Typst expression such as "80%" or "10cm".
                Omit to use Typst's default sizing.
            height: Optional trusted Typst dimension. When both dimensions
                are set, the entire image fits within them without distortion.
        """
        image = Image(path, width=width, height=height)
        if caption is None:
            self.add_custom_content(image)
        else:
            self.add_figure(image, caption=caption)

    def add_figure(self, content: Content, *, caption: Text) -> None:
        """Append content inside a numbered figure.

        Args:
            content: A component with get_content_string(), or iter_content()
                in streaming mode.
            caption: Trusted markup or chunks below the figure by default.

        Raises:
            TypeError: If content lacks the TypstContent interface.
        """
        self._validate_content(content)
        self.add_custom_content(Figure(content, self._text(caption)))

    def add_chart(self, chart: Chart) -> None:
        """Append a chart, rendering it immediately in streaming mode.

        Args:
            chart: Chart to render using this reporter's package mode.
                Add at least one data series before streaming or rendering.
        """
        self.add_custom_content(chart)

    def add_line_chart(
        self,
        x: Values | Iterable[str],
        y: Values | Sequence[str],
        **options: Unpack[ChartOptions],
    ) -> None:
        """Append a line chart from paired values or DataFrame columns.

        Rendering checks colors and scales. Log axes require positive
        coordinates and bounds, including any error bars.

        Args:
            x: Nonempty finite coordinates or one column name with data=.
            y: Finite values matching x in length. With data=, pass one
                column name or a sequence of names for multiple series.
            **options: Pass data for a DataFrame with unique column names.
                Set title, caption, xlabel and ylabel as literal text.
                Set legend (default True) and choose "linear" (default)
                or "log" for xscale and yscale.
                Use color for a named or #RRGGBB color and label for a
                single series. DataFrame labels default to column names.
                Additional options include marker (default none),
                linestyle (default solid), nonnegative
                symmetric yerr values matching x, and max_points (line limit
                of at least 4, unlimited by default).

        Raises:
            TypeError: For unsupported keywords or bare column names without data.
            KeyError: If a selected column is missing.
            ValueError: For invalid data, mismatched lengths, a shared label
                on multiple columns, an invalid marker or line style,
                or negative errors.

        Examples:
            >>> from pathlib import Path
            >>> from pandas import DataFrame
            >>> from reportl import Reporter
            >>> readings = DataFrame({"t": [1, 2], "A": [2, 4], "B": [3, 5]})
            >>> report = Reporter(Path("readings.pdf"))
            >>> report.add_line_chart("t", ["A", "B"], data=readings, yerr=[0.1, 0.2])
        """
        self.add_chart(make_chart("line", x, y, self._stream is not None, **options))

    def add_scatter_chart(
        self,
        x: Values | Iterable[str],
        y: Values | Sequence[str],
        **options: Unpack[ChartOptions],
    ) -> None:
        """Append a scatter plot from paired values or DataFrame columns.

        Rendering checks colors and scales. Log axes require positive
        coordinates and bounds, including any error bars.

        Args:
            x: Nonempty finite coordinates or one column name with data=.
            y: Finite values matching x in length. With data=, pass one
                column name or a sequence of names for multiple series.
            **options: Pass data for a DataFrame with unique column names.
                Set title, caption, xlabel and ylabel as literal text.
                Set legend (default True) and choose "linear" (default)
                or "log" for xscale and yscale.
                Use color for a named or #RRGGBB color and label for a
                single series. DataFrame labels default to column names.
                Additional options include marker (default circle)
                and nonnegative symmetric yerr values matching x.

        Raises:
            TypeError: For unsupported keywords or bare column names without data.
            KeyError: If a selected column is missing.
            ValueError: For invalid data, mismatched lengths, a shared label
                on multiple columns, an invalid marker, negative errors
                or a supplied linestyle.
        """
        self.add_chart(make_chart("scatter", x, y, self._stream is not None, **options))

    def add_bar_chart(
        self,
        x: Values | Iterable[str],
        y: Values | Sequence[str],
        **options: Unpack[ChartOptions],
    ) -> None:
        """Append a bar chart from paired values or DataFrame columns.

        Rendering checks colors and scales. Use a linear y axis because
        the fill starts at zero. Log x requires positive coordinates.

        Args:
            x: Nonempty finite coordinates or one column name with data=.
                Unique string categories are also valid.
            y: Finite values matching x in length. With data=, pass one
                column name or a sequence of names for multiple series.
            **options: Pass data for a DataFrame with unique column names.
                Set title, caption, xlabel and ylabel as literal text.
                Set legend (default True) and choose "linear" (default)
                or "log" for xscale and yscale.
                Use color for a named or #RRGGBB color and label for a
                single series.
                DataFrame series default to their column names.

        Raises:
            TypeError: For unsupported keywords or bare column names without data.
            KeyError: If a selected column is missing.
            ValueError: For invalid data, mismatched lengths, a shared label
                on multiple columns, duplicate categories or a supplied
                marker or linestyle.
        """
        self.add_chart(make_chart("bar", x, y, self._stream is not None, **options))

    def add_area_chart(
        self,
        x: Values | Iterable[str],
        y: Values | Sequence[str],
        **options: Unpack[ChartOptions],
    ) -> None:
        """Append an area chart filled to zero from paired values or DataFrame columns.

        Rendering checks colors and scales. Use a linear y axis because
        the fill starts at zero. Log x requires positive coordinates.

        Args:
            x: Nonempty finite coordinates or one column name with data=.
            y: Finite values matching x in length. With data=, pass one
                column name or a sequence of names for multiple series.
            **options: Pass data for a DataFrame with unique column names.
                Set title, caption, xlabel and ylabel as literal text.
                Set legend (default True) and choose "linear" (default)
                or "log" for xscale and yscale.
                Use color for a named or #RRGGBB color and label for a
                single series.
                DataFrame series default to their column names.

        Raises:
            TypeError: For unsupported keywords or bare column names without data.
            KeyError: If a selected column is missing.
            ValueError: For invalid data, mismatched lengths, a shared label
                on multiple columns, or a supplied marker or linestyle.
        """
        self.add_chart(make_chart("area", x, y, self._stream is not None, **options))

    def add_table(self, dataframe: DataFrame) -> None:
        """Append a DataFrame as a table without its index.

        Args:
            dataframe: Frame read in column and row order, immediately in
                streaming mode and at render time otherwise.
                Headers and stringified cells are trusted Typst markup. Use
                plain_text() for literal strings. Zero rows give a header only.
                At least one column is required.
        """
        self.add_custom_content(Table(dataframe))

    def add_table_rows(
        self, columns: Sequence[object], rows: Iterable[Iterable[object]]
    ) -> None:
        """Append one table from headers and a possibly single-use row source.

        Args:
            columns: Nonempty sequence of trusted Typst headers.
            rows: Rows of trusted cells matching the header width. Streaming
                mode consumes each row immediately. Default mode saves the
                input for repeated renders.

        Raises:
            ValueError: If there are no headers or a row has the wrong width.
        """
        if not self._stream:
            rows = [tuple(row) for row in rows]
        self.add_custom_content(_Rows(columns, rows))

    def _validate_content(self, content: Content) -> None:
        if isinstance(content, TypstContent):
            return
        if self._stream and isinstance(content, FragmentContent):
            return
        raise TypeError(f"{type(content)} is not of type `TypstContent`.")

    def add_custom_content(self, content: Content) -> None:
        """Append a component in insertion order.

        Args:
            content: An object returning trusted markup from get_content_string().
                Streaming mode prefers iter_content() when available and
                consumes its string fragments before returning.

        Raises:
            TypeError: If the required content method is missing.
            RuntimeError: If the stream is closed or a chart bundle is invalid.
            OSError: If a temporary write fails.
        """
        if not self._stream:
            if not isinstance(content, TypstContent):
                raise TypeError(f"{type(content)} is not of type `TypstContent`.")
            self._contents.append(content)
            return
        self._stream.check_open()
        if self._writing:
            raise RuntimeError("Cannot add content inside another streaming addition")
        self._writing = True
        try:
            self._validate_content(content)
            if not self._resolved and _uses_chart(content):
                self._packages = resolve_packages(self._package_mode)
                self._resolved = True
            with package_namespace(bundled=self._packages is not None):
                self._stream.write(_fragments(content))
        except BaseException:
            self.close()
            raise
        finally:
            self._writing = False

    def _finish_stream(self, stream: SourceStream) -> None:
        stream.file.close()

    def create_report(self, *, compile_pdf: bool = True) -> Report:
        """Save the combined Typst source and optionally compile a PDF.

        The source copy is replaced before compilation and survives compiler
        errors. Streaming mode publishes once and compiles from the saved
        path. Further additions and repeated publication raise RuntimeError.
        Set compile_pdf to False to write only the Typst source. Built-in
        chart imports use package_mode in either case. Typst may download
        missing packages during compilation.

        Args:
            compile_pdf: Whether to compile the saved source to a PDF. Defaults
                to True.

        Returns:
            A Report with the requested PDF path in output and the saved copy
            in source. The PDF path is not created when compile_pdf is False.

        Raises:
            OSError: If the source cannot be written, for example when the
                destination directory is missing.
            RuntimeError: If a required chart bundle is missing or invalid
                or the stream has already closed.
            ValueError: If a table has no columns or a chart fails validation.
            typst.TypstError: If Typst cannot compile the document, for
                example due to invalid markup, a missing image or logo, or
                page settings leaving too little room for content. The
                error includes the saved source path and any location,
                excerpt and hints provided by Typst.
        """
        root = self.report_file.parent
        report = Report(self.report_file)
        packages = self._packages
        source: bytes | Path
        if self._stream:
            self._stream.check_open()
            if self._writing:
                raise RuntimeError("Cannot publish an incomplete streaming addition")
            try:
                self._finish_stream(self._stream)
                report._publish(self._stream.path)
            finally:
                self.close()
            source = report.source
        else:
            if any(_uses_chart(c) for c in self._contents):
                packages = resolve_packages(self._package_mode)
            with package_namespace(bundled=packages is not None):
                source = _encode_content(self._contents)
            report._save_source(source)
        if not compile_pdf:
            return report

        options = {"package_path": packages} if packages is not None else {}
        try:
            # Typst's stubs tie input, root and output to one type, but the
            # compiler accepts source bytes alongside filesystem paths.
            typst.compile(  # ty: ignore[no-matching-overload]
                input=source, root=root, output=self.report_file, **options
            )
        except typst.TypstError as error:
            # Keep the original traceback and structured compiler attributes.
            error.args = (_compiler_message(error, report.source),)
            raise

        return report
