"""Time construction, source output and compilation of a large test report."""

import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import tracemalloc
from collections.abc import Callable, Iterator, Sequence
from importlib.metadata import version
from pathlib import Path
from statistics import median
from time import perf_counter

import pandas as pd
import typst
from pypdf import PdfReader

from reportl import PackageMode, Reporter, TestReporter, lab_template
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


class _Fragments:
    def __init__(self, count: int):
        self.count = count

    def iter_content(self) -> Iterator[str]:
        for i in range(self.count):
            yield f"Sample {i} · 23 °C\n"


def _measure_stream(folder: Path, workload: str, size: int) -> dict[str, int | float]:
    """Measure the full lifetime of a single source-only report."""
    output = folder / "stream.pdf"
    start = perf_counter()
    tracemalloc.start()
    try:
        if workload == "verdicts":
            with TestReporter(output, streaming=True) as test:
                for i in range(size):
                    test.add_verdict("PASS", f"Sample {i}")
                result = test.create_report(compile_pdf=False)
        else:
            with Reporter(
                output, streaming=True, package_mode=PackageMode.ONLINE
            ) as report:
                if workload == "sections":
                    for i in range(size):
                        report.add_text(f"Sample {i} · 23 °C")
                elif workload == "table":
                    report.add_table_rows(
                        ["Time", "Value"], ((i, i % 53) for i in range(size))
                    )
                elif workload == "chart":
                    report.add_line_chart(range(size), (i % 53 for i in range(size)))
                elif workload == "text":
                    report.add_text(_Fragments(size).iter_content())
                else:
                    report.add_custom_content(_Fragments(size))
                result = report.create_report(compile_pdf=False)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    metrics = {
        "elapsed_seconds": perf_counter() - start,
        "source_bytes": result.source.stat().st_size,
        "python_peak_bytes": peak,
    }
    if sys.platform in ("darwin", "linux"):
        import resource

        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        metrics["process_peak_bytes"] = rss if sys.platform == "darwin" else rss * 1024
    return metrics


def _stream_trial(folder: Path, workload: str, size: int) -> dict[str, int | float]:
    """Sample visible scratch files from outside the measured process."""
    with tempfile.TemporaryDirectory(dir=folder.resolve()) as directory:
        root = Path(directory)
        command = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--streaming-workload",
            workload,
            "--size",
            str(size),
            "--worker",
            "--output-dir",
            directory,
        ]
        peak = 0
        with subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            env={
                **os.environ,
                "TMPDIR": directory,
                "TEMP": directory,
                "TMP": directory,
            },
        ) as child:
            while child.poll() is None:
                try:
                    used = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
                    peak = max(peak, used)
                    child.wait(timeout=0.02)
                except (FileNotFoundError, subprocess.TimeoutExpired):
                    continue
            stdout, _ = child.communicate()
            if child.returncode:
                raise subprocess.CalledProcessError(child.returncode, command)
        metrics = json.loads(stdout)
        metrics["sampled_disk_bytes"] = max(peak, metrics["source_bytes"])
        return metrics


def main(argv: Sequence[str] | None = None) -> None:
    """Measure report generation and print median metrics as JSON.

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
    parser.add_argument(
        "--streaming-workload",
        choices=("sections", "table", "chart", "text", "custom", "verdicts"),
        help="Measure incremental source generation in isolated processes",
    )
    parser.add_argument(
        "--size", type=_positive, default=10000, help="Items per streaming trial"
    )
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.streaming_workload:
        if args.worker:
            print(
                json.dumps(
                    _measure_stream(args.output_dir, args.streaming_workload, args.size)
                )
            )
            return
        runs = [
            _stream_trial(args.output_dir, args.streaming_workload, args.size)
            for _ in range(args.repeats)
        ]
        print(
            json.dumps(
                {
                    "workload": args.streaming_workload,
                    "size": args.size,
                    "repeats": args.repeats,
                    "median": {k: median(run[k] for run in runs) for k in runs[0]},
                }
            )
        )
        return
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
