"""Exercise the examples through the installed command's entry point."""

from pathlib import Path

import pytest
from pypdf import PdfReader

from reportl.sample import main


def test_operations_brief_without_chart_packages(tmp_path: Path) -> None:
    main(
        [
            "--report",
            "operations",
            "--output-dir",
            str(tmp_path),
            "--package-mode",
            "offline",
        ]
    )
    result = tmp_path / "operations.pdf"
    pdf = PdfReader(result)
    assert len(pdf.pages) == 1
    assert pdf.metadata is not None
    assert pdf.metadata.title == "Riverside depot lighting trial"
    text = " ".join(pdf.pages[0].extract_text().split())
    assert "1,200 kWh (12%)" in text
    assert "Dispatch" in text and "Storage" in text
    source = (tmp_path / "operations.pdf.typ").read_text(encoding="utf-8")
    assert "brief-accent" in source and "lilaq:" not in source


def test_typst_only_sample_with_alternate_style(tmp_path: Path) -> None:
    main(
        [
            "--template",
            "brief",
            "--package-mode",
            "online",
            "--typst-only",
            "--output-dir",
            str(tmp_path),
        ]
    )
    assert not (tmp_path / "test-report.pdf").exists()
    source = (tmp_path / "test-report.pdf.typ").read_text(encoding="utf-8")
    assert "brief-accent" in source
    assert "@preview/lilaq:" in source
    assert "Release on hold" in source
    for name in ("bench-logo.svg", "load-sweep.svg", "bench-layout.svg"):
        assert name in source and (tmp_path / name).is_file()


def test_custom_style_on_sample(tmp_path: Path) -> None:
    style = tmp_path / "custom.typ"
    style.write_text('#set text(size: 12pt)\n#let site = "Riverside"')
    main(
        [
            "--report",
            "operations",
            "--style-file",
            str(style),
            "--typst-only",
            "--output-dir",
            str(tmp_path),
        ]
    )
    source = (tmp_path / "operations.pdf.typ").read_text(encoding="utf-8")
    assert "brief-accent" not in source
    assert '#let site = "Riverside"\n' in source
    assert not (tmp_path / "operations.pdf").exists()


def test_offline_acceptance_report(tmp_path: Path) -> None:
    pytest.importorskip(
        "reportl_typst_packages", reason="requires prepared offline extra"
    )
    main(["--package-mode", "offline", "--output-dir", str(tmp_path)])
    pdf = PdfReader(tmp_path / "test-report.pdf")
    assert len(pdf.pages) == 7
    first = pdf.pages[0]
    assert len(first.annotations or []) == 6
    assert "Release on hold" in first.extract_text()
    assert "25%" in first.extract_text()
    assert "7 / 7" in pdf.pages[-1].extract_text()
    source = (tmp_path / "test-report.pdf.typ").read_text(encoding="utf-8")
    assert "@reportl/lilaq:" in source
    assert "lab-rule" in source
