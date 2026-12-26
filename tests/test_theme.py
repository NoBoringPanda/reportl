"""Report styles through the public constructors and embedded PDF fonts."""

from pathlib import Path

import pytest
from pypdf import PdfReader

from reportl import Prelude, Reporter, TestReporter, TextStyle, Theme, Verdict


def _fonts(path: Path) -> dict[str, tuple[str, float]]:
    fonts = {}

    def record(text, _cm, _tm, font, size):
        if text.strip() and font:
            fonts[text.strip()] = (font["/BaseFont"], size)

    for page in PdfReader(path).pages:
        page.extract_text(visitor_text=record)
    return fonts


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_shared_theme_and_font_fallback(
    tmp_path: Path, reporter: type[Reporter]
) -> None:
    theme = Theme(
        body=TextStyle(font='Missing"); panic("font', size=11, color="#213243"),
        heading=TextStyle(font="DejaVu Sans Mono", size=17.5, color="navy"),
    )
    report = reporter(tmp_path / "theme.pdf", theme=theme)
    report.add_heading("Section")
    report.add_text("Paragraph")
    report.add_page_break()
    report.add_heading("Subsection", level=2)
    result = report.create_report()
    source = result.source.read_text()
    assert r'font: ("Missing\"); panic(\"font", "Libertinus Serif")' in source
    assert 'fill: rgb("#213243")' in source
    assert "size: 17.5pt, fill: navy" in source
    fonts = _fonts(result.output)
    assert "LibertinusSerif" in fonts["Paragraph"][0]
    assert fonts["Paragraph"][1] == 11
    for heading in ("Section", "Subsection"):
        assert "DejaVuSansMono" in fonts[heading][0]
        assert fonts[heading][1] == 17.5


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_empty_theme_and_custom_overrides(
    tmp_path: Path, reporter: type[Reporter]
) -> None:
    path = tmp_path / "classic.pdf"
    default = reporter(path).create_report().source.read_bytes()
    assert reporter(path, theme=Theme()).create_report().source.read_bytes() == default
    report = reporter(
        path,
        theme=Theme(body=TextStyle(size=9), heading=TextStyle(size=14)),
        prelude=Prelude("#set text(size: 12pt)\n#show heading: set text(size: 16pt)\n"),
    )
    report.add_heading("Section")
    report.add_text("Paragraph")
    fonts = _fonts(report.create_report().output)
    assert fonts["Section"][1] == 16
    assert fonts["Paragraph"][1] == 12


def test_test_styles_are_scoped_and_palette_is_copied(tmp_path: Path) -> None:
    palette = {"PASS": "#dbefe3"}
    theme = Theme(
        body=TextStyle(size=11),
        summary=TextStyle(size=10, color="navy"),
        verdict=TextStyle(size=9, font="DejaVu Sans Mono"),
        callout=TextStyle(size=8, color="#30455b"),
        verdict_colors=palette,
        callout_colors={"warning": "orange"},
    )
    palette.clear()
    report = TestReporter(tmp_path / "checks.pdf", title="Checks", theme=theme)
    report.add_verdict(Verdict.PASS, "Measured")
    report.add_warning("Disconnected")
    report.add_info("Fallback")
    report.add_text("Paragraph")
    result = report.create_report()
    source = result.source.read_text(encoding="utf-8")
    assert source.count('colors: ("PASS": rgb("#dbefe3"))') == 2
    assert 'colors: ("warning": orange)' in source
    fonts = _fonts(result.output)
    assert fonts["Checks"][1] == 14
    assert fonts["Total: 1"][1] == 10
    assert "DejaVuSansMono" in fonts["Measured"][0]
    assert fonts["Measured"][1] == 9
    assert fonts["Disconnected"][1] == fonts["Fallback"][1] == 8
    assert fonts["Paragraph"][1] == 11


@pytest.mark.parametrize("size", [0, -1, True, float("inf"), float("nan")])
def test_invalid_size(size: float) -> None:
    with pytest.raises(ValueError, match="size"):
        TextStyle(size=size)


def test_invalid_font_and_color_settings() -> None:
    with pytest.raises(ValueError, match="font"):
        TextStyle(font="  ")
    with pytest.raises(ValueError, match="color"):
        TextStyle(color="red); panic()")
    with pytest.raises(ValueError, match="color key"):
        Theme(verdict_colors={"warning": "navy"})
    with pytest.raises(ValueError, match="color"):
        Theme(callout_colors={"trace": "#zzzzzz"})
