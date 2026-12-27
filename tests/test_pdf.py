from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest
import typst

from reportl import Image, Reporter, TestReporter


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_unicode_table(tmp_path: Path, reporter: type[Reporter]) -> None:
    path = tmp_path / "München report.v2.pdf"
    report = reporter(path)
    report.add_heading("Temperatur °C")
    report.add_table(pd.DataFrame({"Stadt": ["München"], "Wert": [17]}))
    report.create_report()
    assert path.read_bytes().startswith(b"%PDF-")
    assert "München" in (tmp_path / "München report.v2.pdf.typ").read_text(
        encoding="utf-8"
    )


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_numeric_and_header_only_tables(
    tmp_path: Path, reporter: type[Reporter]
) -> None:
    report = reporter(tmp_path / "tables.pdf")
    report.add_table(pd.DataFrame({"ID": [9007199254740993], "V": [4.62]}))
    report.add_table(pd.DataFrame(columns=["Sensor", "Reading"]))
    report.create_report()

    source = (tmp_path / "tables.pdf.typ").read_text(encoding="utf-8")
    assert "[9007199254740993],[4.62]" in source
    assert "9007199254740992" not in source
    assert "#table(columns: 2,table.header([Sensor],[Reading],))" in source
    assert report.report_file.read_bytes().startswith(b"%PDF-")


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_table_without_columns(tmp_path: Path, reporter: type[Reporter]) -> None:
    report = reporter(tmp_path / "invalid.pdf")
    report.add_table(pd.DataFrame(index=[1]))
    with pytest.raises(ValueError, match="at least one column"):
        report.create_report()
    assert not report.report_file.exists()


def test_page_break(tmp_path: Path) -> None:
    report = Reporter(tmp_path / "pages.pdf")
    report.add_text("First page")
    report.add_page_break()
    report.add_text("Second page #context assert(here().page() == 2)")
    report.create_report()

    source = (tmp_path / "pages.pdf.typ").read_text(encoding="utf-8")
    assert (
        source.index("First page")
        < source.index("#pagebreak()")
        < source.index("Second page")
    )
    assert report.report_file.read_bytes().startswith(b"%PDF-")


def test_missing_directory(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        Reporter(tmp_path / "missing" / "report.pdf").create_report()


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
@pytest.mark.parametrize(
    ("markup", "message", "column"),
    [
        ("#undefinedFunction()", "unknown variable", 7),
        ("#let x = (", "unclosed delimiter", 15),
        ('#image("missing.png")', "file not found", 13),
    ],
)
def test_invalid_typst(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    reporter: type[Reporter],
    markup: str,
    message: str,
    column: int,
) -> None:
    compiler = Mock(wraps=typst.compile)
    monkeypatch.setattr(typst, "compile", compiler)
    report = reporter(tmp_path / "invalid.pdf")
    report.add_text("München")
    report.add_text(markup)
    with pytest.raises(typst.TypstError) as caught:
        report.create_report()

    source = tmp_path / "invalid.pdf.typ"
    saved = source.read_bytes()
    assert saved == compiler.call_args.kwargs["input"]
    excerpt = f"#par([{markup}])"
    line = saved.decode().splitlines().index(excerpt) + 1
    diagnostic = str(caught.value)
    assert message in caught.value.message
    assert caught.value.message in diagnostic
    assert f"{source}:{line}:{column}" in diagnostic
    assert excerpt in diagnostic
    assert "__typst_py_bytes__.typ" not in diagnostic


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_typst_error_without_location(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reporter: type[Reporter]
) -> None:
    error = typst.TypstError("compiler failed", "")
    monkeypatch.setattr(typst, "compile", Mock(side_effect=error))
    report = reporter(tmp_path / "fallback.pdf")
    with pytest.raises(typst.TypstError) as caught:
        report.create_report()

    assert caught.value is error
    assert "compiler failed" in str(error)
    assert str(tmp_path / "fallback.pdf.typ") in str(error)


@pytest.mark.parametrize("filename", ["section.typ", "__typst_py_bytes__.typ"])
def test_error_in_included_file(tmp_path: Path, filename: str) -> None:
    excerpt = '#undefinedFunction("__typst_py_bytes__.typ")'
    (tmp_path / "nested").mkdir()
    (tmp_path / "nested" / filename).write_text(excerpt, encoding="utf-8")
    report = Reporter(tmp_path / "relative.pdf")
    report.add_text(f'#include "nested/{filename}"')

    with pytest.raises(typst.TypstError) as caught:
        report.create_report()

    diagnostic = str(caught.value)
    assert f"{filename}:1:1" in diagnostic
    assert excerpt in diagnostic
    assert f"{tmp_path / 'relative.pdf.typ'}:1:7" in diagnostic


def test_relative_include_beside_pdf(tmp_path: Path) -> None:
    (tmp_path / "section.typ").write_text("Included text", encoding="utf-8")
    report = Reporter(tmp_path / "relative.pdf")
    report.add_text('#include "section.typ"')
    assert report.create_report().output.read_bytes().startswith(b"%PDF-")


def test_images_and_captioned_figures(tmp_path: Path) -> None:
    image = tmp_path / 'load "sweep".svg'
    image.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
        '<rect width="10" height="10" fill="blue"/></svg>',
        encoding="utf-8",
    )
    report = Reporter(tmp_path / "images.pdf")
    report.add_image(image.name, width="80%", caption="Measured voltage")
    report.add_figure(Image(image.name, width="60%"), caption="Fixture layout")
    report.add_image(image.name)

    assert report.create_report().output.read_bytes().startswith(b"%PDF-")
    source = (tmp_path / "images.pdf.typ").read_text(encoding="utf-8")
    assert 'image("load \\"sweep\\".svg", width: 80%)' in source
    assert "caption: [Measured voltage]" in source
    assert "caption: [Fixture layout]" in source
    assert source.endswith('#image("load \\"sweep\\".svg")\n')


def test_regenerating_one_report_preserves_other_sources(tmp_path: Path) -> None:
    for name in ("output.typ", "summary.typ"):
        (tmp_path / name).write_text("handwritten", encoding="utf-8")
    first = Reporter(tmp_path / "summary.pdf")
    first.add_text("Original")
    result = first.create_report()
    assert result.source == tmp_path / "summary.pdf.typ"
    original = result.source.read_bytes()

    second = TestReporter(tmp_path / "details.pdf")
    second.add_text("Details")
    details = second.create_report()
    saved = details.source.read_bytes()
    assert b"Details" in saved
    assert result.source.read_bytes() == original

    first.add_text("Revision")
    first.create_report()
    assert b"Revision" in result.source.read_bytes()
    assert details.source.read_bytes() == saved
    for name in ("output.typ", "summary.typ"):
        assert (tmp_path / name).read_text(encoding="utf-8") == "handwritten"


def test_concurrent_reports_keep_separate_sources(tmp_path: Path) -> None:
    def render(name: str) -> None:
        reporter = Reporter(tmp_path / f"{name}.pdf")
        reporter.add_text(name)
        reporter.create_report()

    names = ("Alpha", "Beta")
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(render, names))
    for name in names:
        assert (tmp_path / f"{name}.pdf").read_bytes().startswith(b"%PDF-")
        source = tmp_path / f"{name}.pdf.typ"
        assert source.read_text(encoding="utf-8") == f"#par([{name}])\n"
    assert not (tmp_path / "output.typ").exists()


def test_long_pdf_names_keep_distinct_stable_sources(tmp_path: Path) -> None:
    prefix = "a" * 249
    sources: list[Path] = []
    for suffix in ("x", "y"):
        pdf = tmp_path / f"{prefix}{suffix}.pdf"
        reporter = Reporter(pdf)
        reporter.add_text(suffix)
        result = reporter.create_report()
        assert pdf.read_bytes().startswith(b"%PDF-")
        assert result.source.parent == tmp_path
        assert result.source.suffix == ".typ"
        assert reporter.create_report().source == result.source
        sources.append(result.source)

    assert sources[0] != sources[1]
    assert [path.read_text(encoding="utf-8") for path in sources] == [
        "#par([x])\n",
        "#par([y])\n",
    ]


def test_source_replace_error_propagates(tmp_path: Path) -> None:
    target = tmp_path / "blocked.pdf.typ"
    target.mkdir()
    with pytest.raises(OSError):
        Reporter(tmp_path / "blocked.pdf").create_report()
    assert list(tmp_path.iterdir()) == [target]
