"""Exercise the large-report measurements with a small deterministic lot."""

import json
from pathlib import Path

import pytest

from reportl import Reporter
from tools.benchmark import main


@pytest.mark.parametrize("source_only", [False, True])
def test_benchmark_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], source_only: bool
) -> None:
    args = [
        "--sections",
        "3",
        "--rows",
        "4",
        "--repeats",
        "2",
        "--output-dir",
        str(tmp_path),
        "--compare-assembly",
    ]
    if source_only:
        args.append("--source-only")
    main(args)
    metrics = json.loads(capsys.readouterr().out)["median"]
    source = tmp_path / "lot-3x4.pdf.typ"
    assert metrics["source_bytes"] == source.stat().st_size
    assert '"PASS", (3, 0, 0, 0, 0)' in source.read_text(encoding="utf-8")
    assert metrics["join_python_peak_bytes"] > 0
    assert metrics["buffer_python_peak_bytes"] > 0
    pdf = tmp_path / "lot-3x4.pdf"
    if source_only:
        assert not pdf.exists()
        assert "compile_seconds" not in metrics
    else:
        assert metrics["pages"] == 3
        assert metrics["pdf_bytes"] == pdf.stat().st_size
        assert metrics["compile_seconds"] > 0


def test_buffer_evaluates_each_component_once_per_render(tmp_path: Path) -> None:
    class Reading:
        def __init__(self) -> None:
            self.calls = 0

        def get_content_string(self) -> str:
            self.calls += 1
            return f"Sample {self.calls} · 23 °C\n"

    reading = Reading()
    report = Reporter(tmp_path / "readings.pdf")
    report.add_custom_content(reading)
    report.add_text("München")
    for count in (1, 2):
        result = report.create_report(compile_pdf=count == 2)
        assert reading.calls == count
        assert result.source.read_bytes() == (
            f"Sample {count} · 23 °C\n#par([München])\n".encode()
        )


def test_streaming_benchmark(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(
        [
            "--streaming-workload",
            "table",
            "--size",
            "200",
            "--repeats",
            "1",
            "--output-dir",
            str(tmp_path),
        ]
    )
    metrics = json.loads(capsys.readouterr().out)["median"]
    assert metrics["source_bytes"] > 1000
    assert metrics["python_peak_bytes"] > 0
    assert metrics["sampled_disk_bytes"] >= metrics["source_bytes"]
    assert not list(tmp_path.iterdir())
