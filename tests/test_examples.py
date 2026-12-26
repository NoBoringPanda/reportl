"""Run the walkthrough and check that layout changes preserve the inspection."""

import runpy
from pathlib import Path

import pytest
from pypdf import PdfReader


def test_inspection_layouts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    for module in ("getting_started", "checks", "templates", "branding"):
        runpy.run_module(f"examples.{module}", run_name="__main__")

    folder = tmp_path / "build/examples"
    body = (folder / "inspection.pdf.typ").read_text(encoding="utf-8").strip()
    assert "Cooling loop inspection" in body
    for name in ("default", "lab", "brief", "branded", "checks"):
        source = (folder / f"{name}.pdf.typ").read_text(encoding="utf-8")
        assert body in source
        pages = PdfReader(folder / f"{name}.pdf").pages
        assert len(pages) == 1
        text = pages[0].extract_text()
        assert "23.1" in text
        if name == "checks":
            assert "Pass rate: 100%" in text
        if name == "branded":
            assert "Northbank Facilities" in text
            assert "Maintenance records" in text


def test_image_example(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runpy.run_module("examples.images", run_name="__main__")
    folder = tmp_path / "build/examples"
    source = (folder / "images.pdf.typ").read_text(encoding="utf-8")
    assert source.count("pump.svg") == 2
    assert "Pump 3 supplies" in PdfReader(folder / "images.pdf").pages[0].extract_text()


def test_chart_example(tmp_path: Path) -> None:
    from examples.charts import add_charts
    from reportl import Reporter

    report = Reporter(tmp_path / "charts.pdf")
    add_charts(report)
    # Check all four plots even when the Typst registry is unavailable.
    source = report.create_report(compile_pdf=False).source.read_text(encoding="utf-8")
    for plot in ("plot", "bar", "scatter", "fill-between"):
        assert f"lq.{plot}(" in source
