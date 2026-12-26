"""Public extension paths for document settings and custom Typst libraries."""

from pathlib import Path

import pytest
import typst
from pypdf import PdfReader

from examples.custom_library import Observation, create_inspection
from reportl import PlainDocument, Prelude, Report, Reporter, TypstContent


def test_file_prelude_is_inlined_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "output"
    folder.mkdir()
    (folder / "reading.txt").write_text("München", encoding="utf-8")
    style = tmp_path / "style.typ"
    style.write_text(
        '#let site = read("reading.txt") // Site location', encoding="utf-8"
    )
    prelude = Prelude.from_file(style.name)
    style.unlink()
    assert prelude.get_content_string().endswith("location\n")

    doc = PlainDocument()
    doc.add_title("Readings")
    doc.add_author("Lab")
    report = Reporter(
        folder / "styled.pdf", prelude=prelude, document_factory=lambda: doc
    )
    report.add_text("#site")
    result = report.create_report()
    assert isinstance(result, Report)
    pdf = PdfReader(result.output)
    assert pdf.metadata is not None
    assert pdf.metadata.title == "Readings"
    assert "München" in pdf.pages[0].extract_text()
    assert typst.compile(result.source).startswith(b"%PDF-")


def test_empty_and_unreadable_libraries(tmp_path: Path) -> None:
    path = tmp_path / "library.typ"
    with pytest.raises(FileNotFoundError):
        Prelude.from_file(path)
    path.write_bytes(b"\xff")
    with pytest.raises(UnicodeDecodeError):
        Prelude.from_file(path)
    for source in ("", "// Comment\n"):
        path.write_text(source)
        assert Prelude.from_file(path).get_content_string() == source


def test_custom_content_and_replacement_library(tmp_path: Path) -> None:
    assert isinstance(Observation("A", "B"), TypstContent)
    result = create_inspection(tmp_path / "notes.pdf")
    source = result.source.read_text(encoding="utf-8")
    assert source.index("#let report-callout") < source.index("#let field-note")
    assert source.index("#let field-note") < source.index("#report-summary(")
    assert '#field-note([#"Pump #3";]' in source
    text = PdfReader(result.output).pages[0].extract_text()
    assert "Pump #3" in text
    assert "Next inspection due" in text
    assert "Pass rate: 100%" in text
