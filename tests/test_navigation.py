"""Check both the printed outline and PDF navigation objects."""

import re
from pathlib import Path

import pytest
from pypdf import PdfReader
from pypdf.generic import Destination

from reportl import Prelude, Reporter, TestReporter, plain_text


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_links_and_nested_bookmarks(tmp_path: Path, reporter: type[Reporter]) -> None:
    report = reporter(tmp_path / "navigation.pdf", bookmark_depth=2)
    report.add_table_of_contents(title=plain_text("Sections #1"), depth=1)
    report.add_page_break()
    report.add_heading("Readings")
    report.add_heading("Meter", level=2)
    report.add_heading("Calibration", level=3)
    report.add_page_break()
    report.add_heading("Readings")
    result = report.create_report()

    source = result.source.read_text(encoding="utf-8")
    assert '#outline(title: [#"Sections #1";], depth: 1)' in source
    assert source.index("#outline(") < source.index("#pagebreak()")
    pdf = PdfReader(result.output)
    assert len(pdf.pages) == 3
    contents = pdf.pages[0].extract_text()
    assert contents.count("Sections #1") == 1
    assert "Meter" not in contents and "Calibration" not in contents
    assert re.findall(r"Readings[. ]+(\d+)", contents) == ["2", "3"]
    links = [ref.get_object() for ref in pdf.pages[0].annotations or []]
    assert len(links) == 2
    for link, page in zip(links, pdf.pages[1:], strict=True):
        assert link["/Subtype"] == "/Link"
        assert link["/Dest"][0] == page.indirect_reference

    first, children, last = pdf.outline
    assert isinstance(first, Destination) and isinstance(last, Destination)
    assert first.title == last.title == "Readings"
    assert isinstance(children, list)
    (child,) = children
    assert isinstance(child, Destination) and child.title == "Meter"
    assert [pdf.get_destination_page_number(d) for d in (first, child, last)] == [
        1,
        1,
        2,
    ]


def test_independent_heading_visibility_and_numbering(tmp_path: Path) -> None:
    report = Reporter(
        tmp_path / "visibility.pdf",
        prelude=Prelude('#set heading(numbering: "1.1")\n'),
        bookmark_depth=1,
    )
    report.add_table_of_contents(title=None)
    report.add_page_break()
    report.add_heading("Print", bookmarked=False)
    report.add_heading("Root")
    report.add_heading("Sidebar", level=2, outlined=False, bookmarked=True)
    report.add_heading("Private", outlined=False)
    result = report.create_report()
    assert "#outline(title: none)" in result.source.read_text()
    pdf = PdfReader(result.output)
    contents = pdf.pages[0].extract_text()
    assert "Contents" not in contents
    assert "1 Print" in contents and "2 Root" in contents
    assert "Sidebar" not in contents and "Private" not in contents
    root, children = pdf.outline
    assert isinstance(root, Destination) and root.title == "2 Root"
    assert isinstance(children, list)
    (sidebar,) = children
    assert isinstance(sidebar, Destination) and sidebar.title == "2.1 Sidebar"


@pytest.mark.parametrize("depth", [None, 0, 1])
def test_native_heading_defaults_and_limits(tmp_path: Path, depth: int | None) -> None:
    report = Reporter(tmp_path / "native.pdf", bookmark_depth=depth)
    report.add_table_of_contents()
    report.add_page_break()
    report.add_heading("Overview")
    report.add_custom_content(Prelude("\n== Native\n"))
    result = report.create_report()
    source = result.source.read_text()
    assert ("#set heading(bookmarked:" in source) == (depth is not None)
    pdf = PdfReader(result.output)
    assert "Native" in pdf.pages[0].extract_text()
    if depth == 0:
        assert pdf.outline == []
    else:
        assert len(pdf.outline) == (2 if depth is None else 1)
        overview = pdf.outline[0]
        assert isinstance(overview, Destination) and overview.title == "Overview"


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_empty_contents(tmp_path: Path, reporter: type[Reporter]) -> None:
    report = reporter(tmp_path / "empty.pdf")
    report.add_table_of_contents()
    pdf = PdfReader(report.create_report().output)
    assert pdf.pages[0].extract_text().count("Contents") == 1
    assert not pdf.pages[0].annotations
    assert not pdf.outline


@pytest.mark.parametrize("invalid", [-1, True, 1.5, "1"])
def test_invalid_depths(tmp_path: Path, invalid) -> None:
    with pytest.raises(ValueError, match="bookmark_depth"):
        TestReporter(tmp_path / "bad.pdf", bookmark_depth=invalid)
    report = Reporter(tmp_path / "bad.pdf")
    for value in (0, invalid):
        with pytest.raises(ValueError, match="depth"):
            report.add_table_of_contents(depth=value)
        with pytest.raises(ValueError, match="level"):
            report.add_heading("Bad", level=value)
