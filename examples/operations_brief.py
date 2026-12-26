"""Generate a one-page operations brief without downloading chart packages."""

from pathlib import Path

from reportl.sample import create_operations_brief

if __name__ == "__main__":
    folder = Path("build/sample")
    folder.mkdir(parents=True, exist_ok=True)
    report = create_operations_brief(folder / "operations.pdf")
    print(report.output)
    print(report.source)
