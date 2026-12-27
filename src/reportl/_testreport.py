"""Types and helpers for generating test reports."""

from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from enum import Enum
from importlib.resources import files
from pathlib import Path

from ._packages import PackageMode
from ._page import PageLayout
from ._reporter import (
    Content,
    Prelude,
    Report,
    Reporter,
    Text,
    TypstContent,
    _Component,
    _fragments,
    _text_chunks,
    _uses_chart,
    _Wrapper,
)
from ._stream import SourceStream
from ._theme import Theme
from ._typst import color, string


class Verdict(str, Enum):
    """Explicit test outcomes for the summary and individual entries.

    Attributes:
        NONE: No outcome assigned (summary default).
        PASS: The test passed.
        FAIL: The test failed.
        INCONCLUSIVE: The evidence was insufficient to decide.
        ERROR: An error occurred during testing.
    """

    NONE = "NONE"
    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"
    ERROR = "ERROR"


class TestReportPrelude(Prelude):
    """Typst definitions for test report verdicts and diagnostic callouts."""

    def __init__(self, theme: Theme | None = None) -> None:
        template = (
            files("reportl")
            .joinpath("typst")
            .joinpath("components")
            .joinpath("test-report.typ")
        )
        source = template.read_text(encoding="utf-8")
        if theme is not None:
            for name, style, palette in (
                ("verdict", theme.verdict, theme.verdict_colors),
                ("callout", theme.callout, theme.callout_colors),
                ("summary", theme.summary, theme.verdict_colors),
            ):
                options = []
                if text := style._options():
                    options.append(f"style: ({text})")
                if palette:
                    colors = ", ".join(
                        f"{string(k)}: {color(v)}" for k, v in palette.items()
                    )
                    options.append(f"colors: ({colors})")
                if options:
                    source += f"#let report-{name} = report-{name}.with({', '.join(options)})\n"
        super().__init__(source)


class TestReportDocument:
    """Standalone metadata, also usable with Reporter's document factory."""

    def __init__(self, title: str | None = None, author: str | None = None):
        self.title = title
        self.author = author

    def get_content_string(self) -> str:
        content = ""
        if self.title:
            content += f"#set document(title: [{self.title}])\n"
        if self.author:
            content += f"#set document(author: {string(self.author)})\n"
        return content


class _TestPrelude(_Wrapper):
    def __init__(self, defaults: str, custom: Content | None, theme: Theme | None):
        self.defaults = defaults
        self.custom = custom
        self.template = TestReportPrelude(theme)

    @property
    def wrapped_content(self) -> Content | None:
        return self.custom

    def get_content_string(self) -> str:
        # Deferred charts use their own batched string renderer.
        if isinstance(self.custom, TypstContent):
            return (
                self.defaults
                + self.custom.get_content_string()
                + "\n"
                + self.template.get_content_string()
            )
        return super().get_content_string()

    def iter_content(self) -> Iterator[str]:
        yield self.defaults
        if self.custom is not None:
            yield from _fragments(self.custom)
        yield "\n"
        yield self.template.get_content_string()


class _VerdictContent(_Component):
    def __init__(self, verdict: Verdict | str, text: Text):
        self.verdict = Verdict(verdict)
        self.text = text

    def iter_content(self) -> Iterator[str]:
        yield f'#report-verdict("{self.verdict.value}", ['
        yield from _text_chunks(self.text)
        yield "])\n"


class _CalloutContent(_Component):
    def __init__(self, kind: str, text: Text):
        self.kind = kind
        self.text = text

    def iter_content(self) -> Iterator[str]:
        yield f'#report-callout("{self.kind}", ['
        yield from _text_chunks(self.text)
        yield "])\n"


class _SummaryContent:
    _priority = (
        Verdict.ERROR,
        Verdict.FAIL,
        Verdict.INCONCLUSIVE,
        Verdict.NONE,
        Verdict.PASS,
    )

    def __init__(self, title: str, author: str):
        self.title = title
        self.author = author
        self.status = Verdict.NONE
        self.counts: Counter[Verdict] = Counter()

    def update(self, verdicts: Iterable[Verdict], override: Verdict | None) -> None:
        self.counts = Counter(verdicts)
        self.finish(override)

    def finish(self, override: Verdict | None) -> None:
        self.status = (
            override
            if override is not None
            else next((v for v in self._priority if self.counts[v]), Verdict.NONE)
        )

    def get_content_string(self) -> str:
        counts = ", ".join(
            str(self.counts[verdict])
            for verdict in (
                Verdict.PASS,
                Verdict.FAIL,
                Verdict.INCONCLUSIVE,
                Verdict.ERROR,
                Verdict.NONE,
            )
        )
        return (
            f"#report-summary([{self.title}], "
            f"{string(self.author)}, "
            f'"{self.status.value}", ({counts}))\n'
        )


class TestReporter(Reporter):
    """Build a test report with a dated summary and diagnostic callouts.

    The summary counts individual verdicts and derives its final status unless
    ``final_verdict`` is supplied. The highest-priority result wins in the
    order ERROR, FAIL, INCONCLUSIVE, NONE and PASS. The total includes
    every verdict. The pass rate excludes NONE and is unavailable when
    there are no other results. Diagnostic messages never count.

    Examples:
        >>> from pathlib import Path
        >>> from reportl import TestReporter, Verdict
        >>> report = TestReporter(Path("run.pdf"))
        >>> report.add_verdict("PASS", "Startup")
        >>> report.add_error("Sensor disconnected")
    """

    def __init__(
        self,
        report_file: Path,
        *,
        streaming: bool = False,
        package_mode: PackageMode = PackageMode.AUTO,
        title: str = "",
        author: str = "",
        final_verdict: Verdict | str | None = None,
        prelude: Content | None = None,
        document_factory: Callable[[], Content] | None = None,
        bookmark_depth: int | None = None,
        theme: Theme | None = None,
        page_layout: PageLayout | None = None,
    ):
        """Prepare the page settings, metadata and summary.

        Args:
            report_file: Destination PDF path in an existing directory.
            streaming: Consume additions immediately and publish once.
                Use a with block or close() to discard unfinished work.
                Defaults to deferred rendering.
            package_mode: Chart package policy. AUTO prefers the installed
                bundle and otherwise allows Typst to fetch uncached packages.
            title: Trusted Typst markup for the summary and document title.
                Defaults to empty.
            author: Literal author text for the summary and metadata.
                Defaults to empty.
            final_verdict: Optional explicit summary status. When omitted,
                the highest-priority individual verdict determines the status.
                A report without verdicts uses NONE. Passing Verdict.NONE
                explicitly overrides the status. Overrides leave counts and
                the pass rate unchanged.
            prelude: Optional trusted source after the A4 page defaults
                and before the built-in test definitions.
            document_factory: Zero-argument callable returning TypstContent.
                Nonempty title and author settings follow its output. By
                default only the supplied metadata is used.
            bookmark_depth: Maximum heading level for PDF bookmarks. Zero
                hides them. None preserves Typst's defaults. Individual
                headings can override the limit with bookmarked.
            theme: Optional document, summary, verdict and callout styling.
                None keeps the original appearance. Custom preludes can
                override body and heading styles.
            page_layout: Optional replacement for the title and date
                header and numbered footer. Applied after custom settings.
                None keeps the default or user-provided page settings.

        Raises:
            ValueError: If package_mode or final_verdict is unknown, or
                bookmark_depth is neither a nonnegative integer nor None.
            TypeError: If the factory result lacks the content interface.
            OSError: If streaming cannot open or write the temporary file.
        """
        defaults = '#set page(paper: "a4")\n'
        if page_layout is None:
            defaults = (
                '#set page(paper: "a4", numbering: "1", '
                "header: context [#text(size: 8pt, fill: gray)[#document.title #h(1fr) #datetime.today().display()]])\n"
            )
        self._final_verdict = (
            Verdict(final_verdict) if final_verdict is not None else None
        )
        if streaming or _uses_chart(prelude):
            test_prelude = _TestPrelude(defaults, prelude, theme)
        else:
            if prelude is not None and not isinstance(prelude, TypstContent):
                raise TypeError("Default mode requires a TypstContent prelude")
            custom = prelude.get_content_string() if prelude is not None else ""
            test_prelude = Prelude(
                defaults + custom + "\n" + TestReportPrelude(theme).get_content_string()
            )
        super().__init__(
            report_file,
            streaming=streaming,
            package_mode=package_mode,
            bookmark_depth=bookmark_depth,
            theme=theme,
            page_layout=page_layout,
            prelude=test_prelude,
            document_factory=document_factory
            or (lambda: TestReportDocument(title, author)),
        )
        if document_factory is not None and (title or author):
            self.add_custom_content(TestReportDocument(title, author))
        self._summary_content = _SummaryContent(title, author)
        if self._stream:
            self._summary_offset = self._stream.file.tell()
        else:
            self.add_custom_content(self._summary_content)

    def _finish_stream(self, stream: SourceStream) -> None:
        self._summary_content.finish(self._final_verdict)
        stream.insert(
            self._summary_offset, (self._summary_content.get_content_string(),)
        )

    def add_verdict(self, verdict: Verdict | str, text: Text) -> None:
        """Append an outcome counted once on each subsequent render.

        Args:
            verdict: Verdict member or its exact uppercase value.
            text: Trusted markup or chunks describing the result.

        Raises:
            ValueError: If verdict is unknown.
        """
        item = _VerdictContent(verdict, self._text(text))
        self.add_custom_content(item)
        if self._stream:
            self._summary_content.counts[item.verdict] += 1

    def create_report(self, *, compile_pdf: bool = True) -> Report:
        """Save the report with a summary of all verdicts added so far.

        Streaming mode closes after a single publication.
        Set compile_pdf to False to save only the Typst source. Built-in
        chart imports use package_mode in either case.

        Args:
            compile_pdf: Whether to compile the saved source to a PDF. Defaults
                to True.

        Returns:
            The report paths, including the saved Typst source.

        Raises:
            OSError: If the Typst source cannot be written.
            RuntimeError: If a required chart bundle is missing or invalid
                or the stream has already closed.
            ValueError: If report content fails validation.
            typst.TypstError: If Typst cannot compile the document, for
                example due to a missing logo or an oversized header. The
                error includes the saved source path and any location,
                excerpt and hints provided by Typst.
        """
        if not self._stream:
            verdicts = (
                c.verdict for c in self._contents if isinstance(c, _VerdictContent)
            )
            self._summary_content.update(verdicts, self._final_verdict)
        return super().create_report(compile_pdf=compile_pdf)

    def add_warning(self, text: Text):
        """Append a warning callout without changing the summary.

        Args:
            text: Trusted markup or chunks. Use plain_text() for literal messages.
        """
        self.add_custom_content(_CalloutContent("warning", self._text(text)))

    def add_info(self, text: Text):
        """Append an informational callout without changing the summary.

        Args:
            text: Trusted markup or chunks. Use plain_text() for literal messages.
        """
        self.add_custom_content(_CalloutContent("info", self._text(text)))

    def add_error(self, text: Text):
        """Append an error callout without changing the summary.

        Args:
            text: Trusted markup or chunks. Use plain_text() for literal messages.
        """
        self.add_custom_content(_CalloutContent("error", self._text(text)))

    def add_trace(self, text: Text):
        """Append a trace callout without changing the summary.

        Args:
            text: Trusted markup or chunks. Use plain_text() for literal messages.
        """
        self.add_custom_content(_CalloutContent("trace", self._text(text)))
