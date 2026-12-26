"""Verify page furniture against the rendered, multi-page PDF."""

from pathlib import Path

import pytest
import typst
from pypdf import PdfReader

from reportl import Image, Logo, PageLayout, Prelude, Reporter, TestReporter, TextStyle


@pytest.fixture
def logo(tmp_path: Path) -> Path:
    path = tmp_path / 'mark "A".svg'
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="100">'
        '<rect width="1000" height="100" fill="#006699"/></svg>'
    )
    return Path(path.name)


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
@pytest.mark.parametrize(
    "position", ["header-left", "header-right", "footer-left", "footer-right"]
)
def test_wrapped_text_and_large_logo(
    tmp_path: Path, reporter: type[Reporter], position, logo: Path
) -> None:
    report = reporter(
        tmp_path / "layout.pdf",
        prelude=Prelude('#set page(paper: "a5", margin: (x: 10%, y: 1em))\n'),
        page_layout=PageLayout(
            header="Laboratory " * 44,
            header_align="center",
            footer="Internal " * 24,
            footer_align="left",
            show_on_first_page=False,
            logo=Logo(logo, width=1000, height=800, position=position),
        ),
    )
    report.add_text("Cover")
    report.add_page_break()
    report.add_text("Body")
    result = report.create_report()
    source = result.source.read_text(encoding="utf-8")
    assert r'image("mark \"A\".svg", width: calc.min(w, 1000pt)' in source
    assert 'height: calc.min(h, 800pt), fit: "contain"' in source
    assert f'position: "{position}"' in source

    cover, body = PdfReader(result.output).pages
    assert "Cover" in cover.extract_text()
    assert "Laboratory" not in cover.extract_text()
    assert "Internal" not in cover.extract_text()
    assert "1 / 2" not in cover.extract_text()
    runs: list[tuple[str, float, float]] = []

    def record(text, cm, _tm, _font, _size):
        if text.strip():
            runs.append((text.strip(), cm[4], cm[5]))

    text = body.extract_text(visitor_text=record)
    assert "2 / 2" in text
    assert text.count("Laboratory") == 44
    assert text.count("Internal") == 24
    headers = [y for s, x, y in runs if "Laboratory" in s]
    footers = [y for s, x, y in runs if "Internal" in s]
    ((left, baseline),) = [(x, y) for s, x, y in runs if s == "Body"]
    assert left == pytest.approx(float(body.mediabox.width) / 10, abs=0.1)
    assert min(headers) > baseline + 15
    assert max(footers) < baseline - 15
    assert max(headers) < float(body.mediabox.height)
    assert min(footers) > 0


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_literal_header_and_disabled_numbering(
    tmp_path: Path, reporter: type[Reporter]
) -> None:
    layout = PageLayout(
        header='QA #1 @lab *raw* "] #panic("oops")',
        header_align="right",
        footer="Private",
        footer_align="center",
        numbering=None,
        style=TextStyle(size=8, color="teal"),
    )
    report = reporter(tmp_path / "no-numbers.pdf", page_layout=layout)
    report.add_text("Start")
    report.add_page_break()
    report.add_text("End")
    pdf = PdfReader(report.create_report().output)
    assert len(pdf.pages) == 2
    for page in pdf.pages:
        text = page.extract_text()
        assert 'QA #1 @lab *raw* "] #panic("oops")' in text
        assert text.strip().endswith("Private")


@pytest.mark.parametrize(
    ("numbering", "expected"), [("1", "2"), ("i", "ii"), ("I", "II")]
)
def test_number_formats(tmp_path: Path, numbering, expected: str) -> None:
    report = Reporter(
        tmp_path / "numbers.pdf",
        page_layout=PageLayout(numbering=numbering, footer_align="center"),
    )
    report.add_text("Start")
    report.add_page_break()
    report.add_text("End")
    pages = PdfReader(report.create_report().output).pages
    assert pages[1].extract_text().split() == ["End", expected]


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_missing_logo_is_a_compilation_error(
    tmp_path: Path, reporter: type[Reporter]
) -> None:
    report = reporter(
        tmp_path / "missing.pdf", page_layout=PageLayout(logo=Logo("missing.svg"))
    )
    report.add_text("Hello")
    source = report.create_report(compile_pdf=False).source
    assert 'image("missing.svg"' in source.read_text()
    with pytest.raises(typst.TypstError) as caught:
        report.create_report()
    assert str(source) in str(caught.value)
    assert "missing.svg" in str(caught.value)


def test_too_little_space_for_body(tmp_path: Path) -> None:
    report = Reporter(
        tmp_path / "small.pdf", page_layout=PageLayout(header="Repeat " * 2000)
    )
    report.add_text("Start")
    with pytest.raises(typst.TypstError, match="too little room"):
        report.create_report()


def test_bounded_images(tmp_path: Path, logo: Path) -> None:
    report = Reporter(tmp_path / "bounded.pdf")
    report.add_image(logo, height="20pt")
    report.add_figure(Image(logo, width="50%", height="3cm"), caption="Mark")
    source = report.create_report().source.read_text()
    assert "height: 20pt)" in source
    assert 'width: 50%, height: 3cm, fit: "contain"' in source


@pytest.mark.parametrize("dimension", [-1, 0, float("inf"), float("nan")])
def test_logo_validation(dimension: float) -> None:
    with pytest.raises(ValueError, match="width"):
        Logo("logo.svg", width=dimension)


@pytest.mark.parametrize(
    "options", [{"header_align": "up"}, {"footer_align": "raw"}, {"numbering": "bad"}]
)
def test_invalid_layout(options) -> None:
    with pytest.raises(ValueError):
        PageLayout(**options)
