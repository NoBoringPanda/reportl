from pathlib import Path

import pytest
import typst
from pypdf import PdfReader

from reportl import TestReporter, Verdict
from reportl._reporter import Prelude


def test_create_test_reporter_with_title(tmp_path: Path):
    reporter = TestReporter(tmp_path / "test_report.pdf", title="System", author="QA")
    content = "".join(item.get_content_string() for item in reporter._contents)
    assert "title: [System]" in content
    assert "QA" in content
    assert '#report-summary([System], "QA", "NONE", (0, 0, 0, 0, 0))' in content


@pytest.mark.parametrize("verdict", list(Verdict))
def test_verdict_content_preserves_raw_typst(verdict: Verdict):
    reporter = TestReporter(Path("report.pdf"))
    reporter.add_verdict(verdict, "*raw markup*")
    content = "".join(item.get_content_string() for item in reporter._contents)
    assert f'#report-verdict("{verdict.value}", [*raw markup*])' in content


@pytest.mark.parametrize(
    "method,kind",
    [
        ("add_warning", "warning"),
        ("add_info", "info"),
        ("add_error", "error"),
        ("add_trace", "trace"),
    ],
)
def test_diagnostic_callout_methods(method: str, kind: str):
    reporter = TestReporter(Path("report.pdf"))
    getattr(reporter, method)("*raw markup*")
    content = "".join(item.get_content_string() for item in reporter._contents)
    assert f'#report-callout("{kind}", [*raw markup*])' in content


def test_custom_prelude_is_retained_before_test_definitions():
    reporter = TestReporter(Path("report.pdf"), prelude=Prelude("#let custom = true"))
    content = "".join(item.get_content_string() for item in reporter._contents)
    assert content.index("#let custom") < content.index("#let report-verdict")


def test_all_verdicts_compile_to_pdf(tmp_path: Path):
    reporter = TestReporter(
        tmp_path / "test-report.pdf",
        title="Device test",
        author="QA",
        final_verdict=Verdict.PASS,
    )
    for verdict in Verdict:
        reporter.add_verdict(verdict, f"Result for {verdict.value}: *details*")
    reporter.add_warning("Temperature is high.")
    reporter.add_info("Test completed.")
    reporter.add_error("No errors recorded.")
    reporter.add_trace("trace details")
    result = reporter.create_report()
    assert result.output.read_bytes().startswith(b"%PDF-")
    source = (tmp_path / "test-report.pdf.typ").read_text(encoding="utf-8")
    assert "*details*" in source
    assert "INCONCLUSIVE" in source
    assert '#report-summary([Device test], "QA", "PASS", (1, 1, 1, 1, 1))' in source


def test_test_reporter_can_save_typst_without_compiling(tmp_path: Path):
    output = tmp_path / "source-only.pdf"
    reporter = TestReporter(output)
    reporter.add_verdict(Verdict.PASS, "Ready")

    result = reporter.create_report(compile_pdf=False)

    source = result.source.read_text(encoding="utf-8")
    assert '#report-summary([], "", "PASS", (1, 0, 0, 0, 0))' in source
    assert not output.exists()


@pytest.mark.parametrize(
    "verdicts, expected",
    [
        ([Verdict.PASS], Verdict.PASS),
        ([Verdict.PASS, Verdict.NONE], Verdict.NONE),
        ([Verdict.PASS, Verdict.INCONCLUSIVE], Verdict.INCONCLUSIVE),
        ([Verdict.FAIL, Verdict.INCONCLUSIVE], Verdict.FAIL),
        ([Verdict.FAIL, Verdict.ERROR], Verdict.ERROR),
    ],
)
def test_automatic_final_verdict(tmp_path: Path, verdicts, expected: Verdict):
    reporter = TestReporter(tmp_path / "automatic.pdf")
    for verdict in verdicts:
        reporter.add_verdict(verdict, f"Result: {verdict.value}")

    reporter.create_report()

    source = (tmp_path / "automatic.pdf.typ").read_text(encoding="utf-8")
    counts = tuple(
        verdicts.count(verdict)
        for verdict in (
            Verdict.PASS,
            Verdict.FAIL,
            Verdict.INCONCLUSIVE,
            Verdict.ERROR,
            Verdict.NONE,
        )
    )
    summary = f'#report-summary([], "", "{expected.value}", {counts})'
    assert summary in source


def test_automatic_summary_counts_and_empty_verdict(tmp_path: Path):
    reporter = TestReporter(tmp_path / "counts.pdf")
    reporter.add_verdict(Verdict.PASS, "First passing check")
    reporter.add_verdict(Verdict.PASS, "Second passing check")
    reporter.add_verdict(Verdict.FAIL, "Failed check")

    reporter.create_report()

    source = (tmp_path / "counts.pdf.typ").read_text(encoding="utf-8")
    assert '#report-summary([], "", "FAIL", (2, 1, 0, 0, 0))' in source

    empty = TestReporter(tmp_path / "empty.pdf")
    empty.create_report()
    empty_source = (tmp_path / "empty.pdf.typ").read_text(encoding="utf-8")
    assert '#report-summary([], "", "NONE", (0, 0, 0, 0, 0))' in empty_source


@pytest.mark.parametrize(
    ("verdicts", "rate"),
    [
        ([], "N/A"),
        ([Verdict.NONE], "N/A"),
        ([Verdict.PASS], "100%"),
        ([Verdict.ERROR], "0%"),
        (list(Verdict), "25%"),
        ([Verdict.PASS, Verdict.PASS, Verdict.INCONCLUSIVE], "66.7%"),
    ],
)
def test_summary_statistics_in_pdf(
    tmp_path: Path, verdicts: list[Verdict], rate: str
) -> None:
    report = TestReporter(tmp_path / "summary.pdf", final_verdict=Verdict.NONE)
    for verdict in verdicts:
        report.add_verdict(verdict, "Check")
    report.add_error("Diagnostic only")
    result = report.create_report()
    text = " ".join(PdfReader(result.output).pages[0].extract_text().split())
    assert f"Total: {len(verdicts)}" in text
    assert f"Pass rate: {rate}" in text
    for verdict in Verdict:
        assert f"{verdict.value}: {verdicts.count(verdict)}" in text
    assert '#report-summary([], "", "NONE",' in result.source.read_text()


def test_summary_recounts_only_verdicts_on_each_render(tmp_path: Path) -> None:
    report = TestReporter(tmp_path / "repeat.pdf")
    report.add_verdict("PASS", "First")
    report.add_error("A diagnostic")
    first = report.create_report(compile_pdf=False).source.read_bytes()
    assert b'#report-summary([], "", "PASS", (1, 0, 0, 0, 0))' in first
    assert report.create_report().source.read_bytes() == first
    report.add_verdict("FAIL", "Second")
    last = report.create_report().source.read_text()
    assert last.count("#report-summary(") == 1
    assert '#report-summary([], "", "FAIL", (1, 1, 0, 0, 0))' in last


@pytest.mark.parametrize("override", [Verdict.PASS, Verdict.NONE])
def test_explicit_final_verdict_overrides_calculation(
    tmp_path: Path, override: Verdict
):
    reporter = TestReporter(tmp_path / "override.pdf", final_verdict=override)
    reporter.add_verdict(Verdict.ERROR, "Failed check")

    reporter.create_report()

    source = (tmp_path / "override.pdf.typ").read_text(encoding="utf-8")
    assert f'"{override.value}", (0, 0, 0, 1, 0)' in source


def test_author_email_is_literal(tmp_path: Path):
    reporter = TestReporter(tmp_path / "email.pdf", author="qa@example.com")
    assert reporter.create_report().output.read_bytes().startswith(b"%PDF-")
    source = (tmp_path / "email.pdf.typ").read_text(encoding="utf-8")
    assert '#report-summary([], "qa@example.com", "NONE", (0, 0, 0, 0, 0))' in source


@pytest.mark.parametrize("use_factory", [False, True])
def test_custom_page_settings(tmp_path: Path, use_factory: bool):
    settings = Prelude(
        '#set page(paper: "a5", numbering: "i", header: [#metadata("custom") <heading>])\n'
    )
    reporter = TestReporter(
        tmp_path / "custom.pdf",
        prelude=None if use_factory else settings,
        document_factory=(lambda: settings) if use_factory else None,
    )
    reporter.add_text(
        '#context { assert(page.width == 148mm); assert(page.numbering == "i") }'
    )
    reporter.create_report()
    assert "custom" in typst.query(tmp_path / "custom.pdf.typ", "<heading>")


def test_callout_renders_its_body(tmp_path: Path):
    reporter = TestReporter(tmp_path / "quoted.pdf", author='QA "Müller"')
    reporter.add_info('Details #metadata("visible") <message>')
    reporter.create_report()
    source = tmp_path / "quoted.pdf.typ"
    assert "visible" in typst.query(source, "<message>")
