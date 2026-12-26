"""Add verdicts and a diagnostic to the cooling-loop inspection."""

from pathlib import Path

from examples.getting_started import add_inspection
from reportl import TestReporter, Verdict

if __name__ == "__main__":
    folder = Path("build/examples")
    folder.mkdir(parents=True, exist_ok=True)
    report = TestReporter(
        folder / "checks.pdf", title="Pump 3 acceptance", author="Facilities"
    )
    add_inspection(report)
    report.add_verdict(Verdict.PASS, "Return temperature stayed below 24 °C.")
    report.add_verdict(Verdict.PASS, "No leaks detected.")
    report.add_info("Trial completed at normal operating pressure.")
    print(report.create_report().output)
