"""Generate the same acceptance report as the sample command."""

from pathlib import Path

from reportl.sample import create_test_report

if __name__ == "__main__":
    folder = Path("build/sample")
    folder.mkdir(parents=True, exist_ok=True)
    report = create_test_report(folder / "test-report.pdf")
    print(report.output)
    print(report.source)
