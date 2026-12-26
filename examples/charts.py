"""Plot the same temperature readings four ways."""

from pathlib import Path

from examples.getting_started import temperature_readings
from reportl import Reporter


def add_charts(report: Reporter) -> None:
    """Plot the cooling-loop trial using DataFrame columns and sequences.

    Args:
        report: Destination for two pages of charts.
    """
    readings = temperature_readings()
    report.add_heading("Cooling loop inspection")
    report.add_line_chart(
        data=readings,
        x="Time (min)",
        y=["Supply (°C)", "Return (°C)"],
        xlabel="Time (min)",
        ylabel="Temperature (°C)",
        marker="o",
        legend=False,
        caption="Supply (lower blue line) and return (upper orange line)",
    )
    time = readings["Time (min)"].tolist()
    supply = readings["Supply (°C)"]
    outlet = readings["Return (°C)"]
    report.add_bar_chart(
        [f"{minute} min" for minute in time],
        (outlet - supply).round(1).tolist(),
        ylabel="Difference (°C)",
        caption="Temperature rise across the loop",
    )
    report.add_page_break()
    report.add_heading("Return temperature")
    report.add_scatter_chart(
        time,
        outlet.tolist(),
        xlabel="Time (min)",
        ylabel="Temperature (°C)",
        caption="Individual return readings",
    )
    report.add_area_chart(
        time,
        (24 - outlet).round(1).tolist(),
        xlabel="Time (min)",
        ylabel="Margin (°C)",
        caption="Remaining margin below the 24 °C limit",
    )


if __name__ == "__main__":
    folder = Path("build/examples")
    folder.mkdir(parents=True, exist_ok=True)
    report = Reporter(folder / "charts.pdf")
    add_charts(report)
    print(report.create_report().output)
