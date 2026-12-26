"""Write a cooling-loop inspection with the default layout."""

from pathlib import Path

import pandas as pd

from reportl import Reporter


def temperature_readings() -> pd.DataFrame:
    """Return the trial readings used by both the table and the charts."""
    return pd.DataFrame(
        {
            "Time (min)": [0, 15, 30],
            "Supply (°C)": [17.2, 17.4, 17.5],
            "Return (°C)": [21.0, 22.3, 23.1],
        }
    )


def add_inspection(report: Reporter) -> None:
    """Add the same inspection to any report.

    Args:
        report: Destination for the headings, readings and maintenance note.
    """
    report.add_heading("Cooling loop inspection")
    report.add_text("West plant room · Pump 3 · 30-minute trial")
    report.add_heading("Temperature readings", level=2)
    report.add_table(temperature_readings())
    report.add_heading("Maintenance", level=2)
    report.add_text("The seal stayed dry. Check it again after 500 operating hours.")


if __name__ == "__main__":
    folder = Path("build/examples")
    folder.mkdir(parents=True, exist_ok=True)
    report = Reporter(folder / "inspection.pdf")
    add_inspection(report)
    print(report.create_report().output)
