"""Time construction, source output and compilation of a large test report."""

import argparse
import json
import platform
import tracemalloc
from collections.abc import Callable, Sequence
from importlib.metadata import version
from pathlib import Path
from statistics import median
from time import perf_counter

import pandas as pd
import typst
from pypdf import PdfReader

from reportl import TestReporter, lab_template
from reportl._reporter import _encode_content


def _positive(value: str) -> int:
    result = int(value)
    if result < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return result


def _build(output: Path, sections: int, rows: int) -> TestReporter:
    report = TestReporter(
        output,
        title="Production lot verification",
        author="Bench 3",
        document_factory=lab_template,
        bookmark_depth=1,
    )
    for section in range(sections):
        if section:
            report.add_page_break()
        report.add_heading(f"Unit {section + 1:05d}")
        report.add_text(
            "Steady-state sweep at 23 °C. Each sample records the output "
            "after a 30-second dwell at the specified load."
        )
        report.add_table(
            pd.DataFrame(
                {
                    "Sample": range(section * rows, (section + 1) * rows),
                    "Current (mA)": [50 * (i + 1) for i in range(rows)],
                    "Voltage (mV)": [5020 - (i + section) % 80 for i in range(rows)],
                }
            )
        )
        report.add_verdict("PASS", "All readings were within tolerance.")
    return report


def _join(report: TestReporter) -> bytes:
    return "".join(c.get_content_string() for c in report._contents).encode("utf-8")


def _buffer(report: TestReporter) -> bytes:
    return _encode_content(report._contents)


def _compare(
    report: TestReporter, source: bytes, assemble: Callable[[TestReporter], bytes]
) -> tuple[float, int]:
    # The first render populated the summary. Only this chart-free benchmark
    # can replay components directly without package selection or a namespace.
    start = perf_counter()
    data = assemble(report)
    elapsed = perf_counter() - start
    if data != source:
        raise RuntimeError("The assembly experiment changed the saved source")
    del data

    # Collect allocations on a separate pass so tracing cannot bias the time.
    tracemalloc.start()
    try:
        assemble(report)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return elapsed, peak


def _run(output: Path, args: argparse.Namespace) -> dict[str, float | int]:
    start = perf_counter()
    report = _build(output, args.sections, args.rows)
    built = perf_counter()
    result = report.create_report(compile_pdf=False)
    saved = perf_counter()
    source = result.source.read_bytes()
    metrics: dict[str, float | int] = {
        "build_seconds": built - start,
        "source_seconds": saved - built,
        "source_bytes": len(source),
    }
    if not args.source_only:
        # Time the compiler separately, using the same bytes and root as Reporter.
        start = perf_counter()
        typst.compile(source, root=output.parent, output=output)  # ty: ignore[no-matching-overload]
        metrics["compile_seconds"] = perf_counter() - start
        metrics["pdf_bytes"] = output.stat().st_size
        metrics["pages"] = len(PdfReader(output).pages)
    if args.compare_assembly:
        for name, assemble in (("join", _join), ("buffer", _buffer)):
            elapsed, peak = _compare(report, source, assemble)
            metrics[f"{name}_seconds"] = elapsed
            metrics[f"{name}_python_peak_bytes"] = peak
    return metrics


def main(argv: Sequence[str] | None = None) -> None:
    """Render a repeatable, chart-free workload and print median metrics as JSON.

    Args:
        argv: Optional arguments without the script name. Defaults to the
            current command line. See --help for workload and output options.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sections", type=_positive, default=100)
    parser.add_argument("--rows", type=_positive, default=8, help="Rows per table")
    parser.add_argument("--repeats", type=_positive, default=3)
    parser.add_argument("--output-dir", type=Path, default=Path("build/benchmark"))
    parser.add_argument(
        "--source-only", action="store_true", help="Skip PDF compilation"
    )
    parser.add_argument(
        "--compare-assembly",
        action="store_true",
        help="Compare source assembly time and peak Python allocations, excluding compilation",
    )
    args = parser.parse_args(argv)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / f"lot-{args.sections}x{args.rows}.pdf"
    trials = [_run(output, args) for _ in range(args.repeats)]
    summary = {k: median(trial[k] for trial in trials) for k in trials[0]}
    print(
        json.dumps(
            {
                "python": platform.python_version(),
                "typst": version("typst"),
                "pandas": pd.__version__,
                "platform": f"{platform.system()} {platform.machine()}",
                "sections": args.sections,
                "rows_per_section": args.rows,
                "repeats": args.repeats,
                "median": summary,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
