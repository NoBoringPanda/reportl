"""Packaged document factories should preserve report semantics."""

from pathlib import Path

import pandas as pd
import pytest
import typst
from pypdf import PdfReader
from pypdf.generic import Destination

from reportl import Reporter, TestReporter, brief_template, lab_template


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
@pytest.mark.parametrize(
    ("factory", "title", "marker"),
    [
        (lab_template, "1 Results", "lab-rule"),
        (brief_template, "Results", "brief-accent"),
    ],
)
def test_bundled_styles(
    tmp_path: Path, reporter: type[Reporter], factory, title: str, marker: str
) -> None:
    report = reporter(tmp_path / "report.pdf", document_factory=factory)
    report.add_table_of_contents()
    report.add_page_break()
    report.add_heading("Results")
    report.add_heading("Measurements", level=2)
    report.add_table(pd.DataFrame({"ID": [17, 18], "Temperature": [21.5, 23.1]}))
    if isinstance(report, TestReporter):
        report.add_verdict("PASS", "Complete")
    result = report.create_report()
    assert marker in result.source.read_text(encoding="utf-8")
    assert typst.compile(result.source, ignore_system_fonts=True).startswith(b"%PDF-")
    pdf = PdfReader(result.output)
    assert len(pdf.pages) == 2
    root, children = pdf.outline
    assert isinstance(root, Destination) and root.title == title
    assert isinstance(children, list) and len(children) == 1
    assert "Measurements" in pdf.pages[0].extract_text()
    assert "21.5" in pdf.pages[1].extract_text()
    if isinstance(report, TestReporter):
        assert "Pass rate: 100%" in pdf.pages[0].extract_text()
