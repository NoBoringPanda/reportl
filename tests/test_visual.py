"""Compare rasterized PDFs with reviewed reference pages, including chart output."""

from pathlib import Path
from typing import Any

import pytest
import typst
from PIL import Image, ImageChops
from pypdfium2 import PdfDocument

from reportl import PackageMode, TestReporter
from reportl.sample import create_operations_brief, create_test_report

_REFERENCE = Path(__file__).parent / "visual"


def _report(case: str, output: Path) -> None:
    if case == "acceptance":
        pytest.importorskip(
            "reportl_typst_packages", reason="requires prepared offline extra"
        )
        create_test_report(output, package_mode=PackageMode.OFFLINE)
    elif case == "operations":
        create_operations_brief(output)
    else:
        report = TestReporter(output, title="Bench verification", author="QA")
        report.add_heading("Preflight")
        report.add_text("Supply voltage at idle was 5.03 V.")
        report.add_verdict("PASS", "Voltage within range.")
        report.add_verdict("NONE", "Thermal run deferred.")
        report.add_warning("Sensor T1 needs calibration.")
        report.create_report()


def _compare(actual: Image.Image, reference: Path, folder: Path) -> None:
    actual_path = folder / f"{reference.stem}-actual.png"
    diff_path = folder / f"{reference.stem}-diff.png"
    if not reference.is_file():
        actual.save(actual_path)
        pytest.fail(
            f"Missing {reference}. Review {actual_path} before adding a baseline."
        )
    with Image.open(reference) as expected:
        if actual.size != expected.size:
            actual.save(actual_path)
            pytest.fail(
                f"Page size changed from {expected.size} to {actual.size}: {actual_path}"
            )
        diff = ImageChops.difference(actual, expected.convert("RGB"))
    red, green, blue = diff.split()
    histogram = ImageChops.lighter(red, ImageChops.lighter(green, blue)).histogram()
    pixels = actual.width * actual.height
    changed = sum(histogram[32:]) / pixels
    mean = sum(value * count for value, count in enumerate(histogram)) / pixels
    # Tolerate small anti-aliasing variation across CPU architectures. Check
    # the whole page as well as local changes in any single color channel.
    if changed > 0.001 or mean > 0.2:
        actual.save(actual_path)
        diff.point(lambda value: value * 4).save(diff_path)
        pytest.fail(
            f"{reference.name} changed on {changed:.3%} of pixels, mean delta {mean:.3f}. "
            f"Inspect {actual_path} and {diff_path}."
        )


@pytest.mark.parametrize("case", ["classic", "operations", "acceptance"])
def test_pdf_pages(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    pytestconfig: pytest.Config,
    case: str,
) -> None:
    compiler = typst.compile

    def fixed_environment(**options: Any) -> None:
        # Fix datetime.today() and use only Typst's bundled fonts.
        compiler(**options, timestamp=1735725600, ignore_system_fonts=True)

    monkeypatch.setattr(typst, "compile", fixed_environment)
    output = tmp_path / f"{case}.pdf"
    _report(case, output)
    update = pytestconfig.getoption("--update-visuals")
    with PdfDocument(output) as pdf:
        expected = set()
        for index in range(len(pdf)):
            page = pdf[index]
            bitmap = page.render(scale=1)
            actual = bitmap.to_pil().convert("RGB")
            bitmap.close()
            page.close()
            reference = _REFERENCE / f"{case}-{index + 1}.png"
            expected.add(reference)
            if update:
                reference.parent.mkdir(exist_ok=True)
                actual.save(reference, optimize=True)
            else:
                _compare(actual, reference, tmp_path)
    assert expected == set(_REFERENCE.glob(f"{case}-*.png")), "Check the page count"


def test_rejects_visual_regressions(tmp_path: Path) -> None:
    reference = tmp_path / "test.png"
    page = Image.new("RGB", (200, 200), "white")
    page.save(reference)
    page.paste("#114477", (10, 20, 190, 24))
    with pytest.raises(pytest.fail.Exception, match="changed on"):
        _compare(page, reference, tmp_path)
    assert (tmp_path / "test-actual.png").is_file()
    assert (tmp_path / "test-diff.png").is_file()
