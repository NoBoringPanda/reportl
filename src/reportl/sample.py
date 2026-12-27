"""Generate an instrument acceptance report or a depot operations brief.

Use `create_test_report` for the chart and verdict example, or
`create_operations_brief` for a chart-free page. Both builders return a
`reportl.Report` with the PDF and Typst paths.

Examples:
    >>> from pathlib import Path
    >>> from reportl.sample import create_operations_brief
    >>> result = create_operations_brief(Path("lighting.pdf"), compile_pdf=False)
    >>> result.source.name
    'lighting.pdf.typ'
"""

import argparse
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from math import exp, sin
from pathlib import Path

import pandas as pd
import typst

from reportl import (
    Chart,
    Image,
    LineStyle,
    Logo,
    Marker,
    PackageMode,
    PageLayout,
    PlainDocument,
    Prelude,
    Report,
    Reporter,
    TestReporter,
    TextStyle,
    Theme,
    TypstContent,
    Verdict,
    brief_template,
    lab_template,
    plain_text,
)


@dataclass(frozen=True)
class DecisionBox:
    """A custom report component for a decision and its supporting evidence.

    Attributes:
        label: Literal decision label.
        body: Literal explanation.
    """

    label: str
    body: str

    def get_content_string(self) -> str:
        """Format the note using the report's base font.

        Returns:
            A shaded Typst block with the supplied text escaped.
        """
        return (
            '#block(width: 100%, inset: 14pt, radius: 4pt, fill: rgb("#fbf1e1"))[\n'
            '#text(size: 10pt, weight: "bold", fill: rgb("#864321"))'
            f"[{plain_text(self.label)}]\n\n{plain_text(self.body)}\n]\n"
        )


def main(argv: Sequence[str] | None = None) -> None:
    """Generate the selected sample in a new or existing output directory.

    Args:
        argv: Command-line arguments without the script name. Omit to use
            the arguments passed to the sample command.
    """
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    parser.add_argument(
        "--report",
        choices=("test", "operations"),
        default="test",
        help="Choose the acceptance test or the chart-free operations brief",
    )
    parser.add_argument(
        "--package-mode",
        choices=list(PackageMode),
        default=PackageMode.AUTO,
        help="Use the bundle if installed (auto), Typst's cache and registry "
        "(online), or require the bundle for charts (offline)",
    )
    styles = parser.add_mutually_exclusive_group()
    styles.add_argument(
        "--template",
        choices=("lab", "brief"),
        help="Override the report’s default document style",
    )
    styles.add_argument(
        "--style-file",
        type=Path,
        help="Inline a trusted UTF-8 Typst library instead of the bundled template",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("build/sample"),
        help="Directory for sample output (default: %(default)s)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--typst-only",
        action="store_true",
        help="Save Typst source and assets without compiling the PDF",
    )
    mode.add_argument(
        "--show-compile-error",
        action="store_true",
        help="Demonstrate a Typst error and show where to find the faulty source",
    )
    args = parser.parse_args(argv)
    test = args.report == "test"
    filename = "test-report.pdf" if test else "operations.pdf"
    output = args.output_dir.resolve() / filename
    output.parent.mkdir(parents=True, exist_ok=True)
    if args.show_compile_error:
        example = Reporter(output.with_name("diagnostic.pdf"))
        example.add_text("Full-load voltage: #voltage()")
        try:
            example.create_report()
        except typst.TypstError as error:
            print(error)
            print(
                "Find #voltage() in the saved source. Replace it with 4.62 V in add_text()."
            )
            return
        raise RuntimeError("The invalid example unexpectedly compiled.")

    template = args.template or ("lab" if test else "brief")
    factory = (
        partial(Prelude.from_file, args.style_file)
        if args.style_file
        else {"lab": lab_template, "brief": brief_template}[template]
    )

    if test:
        result = create_test_report(
            output,
            package_mode=PackageMode(args.package_mode),
            document_factory=factory,
            compile_pdf=not args.typst_only,
        )
    else:
        result = create_operations_brief(
            output,
            document_factory=factory,
            compile_pdf=not args.typst_only,
        )
    if not args.typst_only:
        print(result.output)
    print(result.source)


def create_test_report(
    output: Path,
    *,
    package_mode: PackageMode = PackageMode.AUTO,
    document_factory: Callable[[], TypstContent] = lab_template,
    compile_pdf: bool = True,
) -> Report:
    """Write the power supply acceptance sample with self-contained data.

    Args:
        output: PDF path in an existing directory. The sample writes its
            SVG assets next to this file.
        package_mode: Chart package policy. AUTO prefers the installed bundle.
        document_factory: Trusted style library, defaulting to lab_template.
        compile_pdf: Compile a PDF as well as writing the source by default.

    Returns:
        Paths for the requested PDF and generated Typst source.
    """
    logo_path = output.parent / "bench-logo.svg"
    logo_path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 48">'
        '<rect width="120" height="48" rx="8" fill="#124e70"/>'
        '<path d="M12 26H34L46 10L63 38L76 20H108" fill="none" '
        'stroke="#79e3cd" stroke-width="5"/></svg>',
        encoding="utf-8",
    )
    # Streaming writes each section immediately. Check that the summary on
    # page one still counts the five verdicts added after the measurements.
    report = TestReporter(
        output,
        streaming=True,
        package_mode=package_mode,
        document_factory=document_factory,
        bookmark_depth=2,
        page_layout=PageLayout(
            header="Northbank Instruments   /   Qualification lab   /   PS-042",
            header_align="right",
            footer="Bench 3     •     Acceptance test",
            footer_align="left",
            logo=Logo(logo_path.name, width=60, height=24),
            numbering="1 / 1",
            show_on_first_page=False,
        ),
        theme=Theme(
            body=TextStyle(size=11, color="#263749"),
            heading=TextStyle(color="#124e70"),
            summary=TextStyle(size=11, color="#123c54"),
            verdict=TextStyle(size=10),
            callout=TextStyle(color="#203043"),
            verdict_colors={
                "PASS": "#bce7d7",
                "FAIL": "#ffcebf",
                "ERROR": "#ffc4c7",
                "INCONCLUSIVE": "#fbe4b6",
                "NONE": "#e4ebf0",
            },
            callout_colors={
                "warning": "#bc700f",
                "error": "#c3424a",
                "info": "#176a98",
                "trace": "#64768c",
            },
        ),
        title="Power supply acceptance test",
        author="qa@example.com",
    )
    report.add_text(
        "*Northbank Instruments*  /  Qualification lab  /  Bench 3  /  Unit PS-042"
    )
    report.add_custom_content(
        DecisionBox(
            "Release on hold",
            "The 5 V supply delivered 4.62 V at 2 A. Both sweeps fell below "
            "the 4.75 V minimum. Probe T1 also stopped responding, so the "
            "thermal check could not be completed.",
        )
    )
    report.add_text(
        "*Scope.* Bench 3 tested output regulation, ripple and temperature "
        "at 23 °C. The operator deferred the endurance run pending a retest."
    )
    report.add_text(
        "*Next action.* The lab team will verify cable losses and repeat the "
        "full-load reading with a second meter before returning the unit to design."
    )
    report.add_table_of_contents(title="Test sections", depth=1)
    report.add_text(
        "_Reading the summary._ The probe error takes priority over the "
        "failed voltage check. Use the PDF bookmarks to open individual measurements."
    )
    report.add_page_break()
    report.add_heading("Bench results")
    report.add_text(
        "Sample run *PS-042* · Bench 3 · Ambient temperature 23 °C. "
        "The supply fell below the _4.75 V minimum_ at full load."
    )
    report.add_heading("Measurements", level=2)
    report.add_table_rows(
        columns=["Load", "Current", "Voltage", "Limit"],
        rows=(
            (load, current, voltage, "4.75–5.25 V")
            for load, current, voltage in (
                ("Idle", "0.0 A", "5.03 V"),
                ("Half", "1.0 A", "4.96 V"),
                ("Full", "2.0 A", "*4.62 V*"),
            )
        ),
    )
    report.add_heading("Voltage by measurement ID", level=2)
    report.add_table(
        pd.DataFrame(
            {
                "Measurement ID": [9007199254740992, 9007199254740993],
                "Voltage (V)": [4.96, 4.62],
            }
        )
    )
    report.add_heading("Individual checks", level=2)
    report.add_text(
        "Five checks were scheduled. One of the four checks with a result "
        "passed (25%). The skipped endurance test is included in the total."
    )
    report.add_verdict(Verdict.PASS, "Idle and half-load readings were within range.")
    report.add_verdict(Verdict.FAIL, "Full-load voltage was *0.13 V* below the limit.")
    report.add_verdict(Verdict.INCONCLUSIVE, "Ripple capture ended too early.")
    report.add_verdict(Verdict.ERROR, "The temperature probe did not respond.")
    report.add_verdict(Verdict.NONE, "The endurance test was skipped.")

    report.add_page_break()
    report.add_heading("Run diagnostics")
    report.add_text("The bench recorded these events during run *PS-042*.")
    report.add_info("09:00 · The operator started the load sweep on bench 3.")
    report.add_trace("09:02 · Meter reading at full load: `VOUT = 4.62 V`.")
    report.add_warning("09:03 · Only 3 of 10 requested ripple samples arrived.")
    report.add_error("09:04 · Probe T1 timed out after three attempts.")
    probe_log = 'T1 [#3] *TIMEOUT* @bench "no response"'
    report.add_text(f"*Literal probe log:* {plain_text(probe_log)}")
    report.add_heading("Follow-up", level=2)
    report.add_text(
        "Check the load connections, reconnect probe T1 and repeat the sweep "
        "before starting the endurance test."
    )
    report.add_table(
        pd.DataFrame(
            {
                "Check": ["Voltage", "Ripple", "Temperature"],
                "Owner": ["Lab team", "Bench operator", "Lab team"],
                "Evidence needed": [
                    "Both terminal readings",
                    "10 consecutive samples",
                    "Probe T1 response",
                ],
            }
        )
    )
    report.add_page_break()
    report.add_heading("Visual evidence")
    report.add_text(
        "The meter records output voltage at the supply terminals. The load "
        "is connected on a separate pair of leads. Readings are taken after a "
        "30-second dwell at each current setting."
    )
    image_path = output.parent / "load-sweep.svg"
    image_path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="240" '
        'viewBox="0 0 640 240"><rect width="640" height="240" fill="#eef5f8"/>'
        '<path d="M70 45V190H580" fill="none" stroke="#333" stroke-width="4"/>'
        '<path d="M80 65L220 78L360 105L500 150L565 180" fill="none" '
        'stroke="#155b89" stroke-width="8"/><path d="M80 145H565" fill="none" '
        'stroke="#b23b27" stroke-width="4" stroke-dasharray="12 8"/>'
        '<text x="90" y="220" font-size="20">Increasing load</text></svg>',
        encoding="utf-8",
    )
    report.add_image(
        image_path.name,
        width="80%",
        height="5cm",
        caption="Measured voltage falls below the minimum at full load.",
    )
    setup = output.parent / "bench-layout.svg"
    setup.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 215">'
        '<rect width="640" height="215" fill="#eef5f8"/>'
        '<path d="M170 125H470M170 160H470M230 125V55H250M410 160V55H390" '
        'fill="none" stroke="#286582" stroke-width="4"/>'
        '<g fill="#124e70"><rect x="30" y="95" width="140" height="95" rx="8"/>'
        '<rect x="470" y="95" width="140" height="95" rx="8"/>'
        '<rect x="250" y="25" width="140" height="60" rx="8"/></g>'
        '<g fill="white" text-anchor="middle" font-family="Libertinus Serif" font-size="24">'
        '<text x="100" y="150">PS-042</text><text x="540" y="150">Load</text>'
        '<text x="320" y="62">Meter</text></g></svg>',
        encoding="utf-8",
    )
    report.add_figure(
        Image(setup.name, width="90%"),
        caption="Bench 3 connections for the repeat measurement.",
    )
    report.add_text(
        "*Retest.* Record the supply terminal voltage and load terminal "
        "voltage separately to isolate the drop along the leads."
    )
    report.add_page_break()
    report.add_heading("Load sweep")
    report.add_text("The output crosses the lower limit between 1.5 A and 2.0 A.")
    current = [0, 0.5, 1, 1.5, 2]
    voltage = [5.03, 5.01, 4.96, 4.84, 4.62]
    sweep = Chart(xlabel="Load (A)", ylabel="Output (V)", caption="Voltage under load")
    sweep.fill_between(current, [5.25] * 5, [4.75] * 5, label="Target", color="#97d7c6")
    sweep.plot(
        current,
        voltage,
        label="Measured",
        marker=Marker.CIRCLE,
        color="#155b89",
        yerr=[0.02] * 5,
    )
    sweep.axhline(4.75, label="Minimum", color="#b23b27", linestyle=LineStyle.DASHED)
    report.add_chart(sweep)
    report.add_heading("Deviation from nominal voltage", level=2)
    readings = pd.DataFrame(
        {"Load": current, "Run A": voltage, "Run B": [5.02, 5.00, 4.95, 4.81, 4.60]}
    )
    report.add_bar_chart(
        ["Idle", "Half", "Full"],
        [30, 40, 380],
        xlabel="Load condition",
        ylabel="Deviation (mV)",
        caption="Absolute deviation from 5 V",
    )

    report.add_page_break()
    report.add_heading("Run comparison")
    report.add_text(
        "Run B repeated the same five load settings. The largest difference "
        "between runs was 30 mV at 1.5 A. Both readings at 2 A were below the limit."
    )
    report.add_line_chart(
        data=readings,
        x="Load",
        y=["Run A", "Run B"],
        xlabel="Load (A)",
        ylabel="Output (V)",
        caption="Repeat measurements",
        marker="s",
    )
    report.add_heading("Short-term noise", level=2)
    report.add_scatter_chart(
        [0, 2, 3, 7, 9, 10],
        [3, 5, 4, 8, 7, 5],
        yerr=[0.3, 0.4, 0.3, 0.5, 0.5, 0.4],
        color="teal",
        xlabel="Time (ms)",
        ylabel="Noise (mV)",
        caption="Individual samples at full load",
    )

    report.add_page_break()
    report.add_heading("Transient response")
    report.add_text(
        "The simulated load step illustrates a decaying transient. The linear "
        "view shows the initial excursion. The log view retains the smaller "
        "peaks as the signal settles."
    )

    # This dense series exercises buffered source generation. In the saved
    # UTF-8 file, check that the full area data precedes the sampled line.
    times = [i / 100 for i in range(1001)]
    amplitude = [100 * exp(-t / 1.5) * (1 + 0.3 * sin(7 * t)) for t in times]
    report.add_area_chart(
        times,
        amplitude,
        xlabel="Time (ms)",
        ylabel="Deviation (mV)",
        caption="Recovery after a load step",
    )
    detail = Chart(
        streaming=True,
        title="Settling envelope",
        xlabel="Time (ms)",
        ylabel="Deviation (mV)",
        yscale="log",
        max_points=120,
        caption="Log scale with peak-preserving sampling",
    )
    detail.add_line(iter(times), iter(amplitude), color="#155b89")
    report.add_chart(detail)
    return report.create_report(compile_pdf=compile_pdf)


def create_operations_brief(
    output: Path,
    *,
    document_factory: Callable[[], TypstContent] = brief_template,
    compile_pdf: bool = True,
) -> Report:
    """Write a one-page lighting trial brief without using chart packages.

    Args:
        output: PDF path in an existing directory.
        document_factory: Trusted style library, defaulting to brief_template.
        compile_pdf: Compile a PDF as well as writing the source by default.

    Returns:
        Paths for the requested PDF and generated Typst source.
    """
    doc = PlainDocument()
    doc.add_title("Riverside depot lighting trial")
    doc.add_author("Operations planning")
    report = Reporter(
        output,
        prelude=Prelude(doc.get_content_string()),
        document_factory=document_factory,
        theme=Theme(body=TextStyle(size=11, color="#3c3330")),
        page_layout=PageLayout(
            header="RIVERSIDE DEPOT    /    OPERATIONS BRIEF",
            footer="Facilities team   •   June review",
            footer_align="left",
            numbering=None,
            style=TextStyle(size=9, color="#984627"),
        ),
    )
    readings = pd.DataFrame(
        {
            "Zone": ["Dispatch", "Loading bays", "Storage"],
            "Before (kWh)": [4280, 3560, 2160],
            "Trial (kWh)": [3460, 3130, 2210],
        }
    )
    change = readings["Trial (kWh)"] - readings["Before (kWh)"]
    savings = -change.sum()
    reduction = savings / readings["Before (kWh)"].sum()
    readings["Change (kWh)"] = change.map("{:+,}".format)
    report.add_heading("Lighting trial")
    report.add_text(
        "New occupancy schedules cut lighting use by "
        f"*{savings:,} kWh ({reduction:.0%})* across three zones. Dispatch "
        "accounted for most of the reduction. Storage use rose slightly."
    )
    report.add_custom_content(
        DecisionBox(
            "Recommendation",
            "Keep the new schedules in dispatch and the loading bays. "
            "Repeat the storage trial after moving the sensor away from the aisle.",
        )
    )
    report.add_heading("Meter readings", level=2)
    report.add_table(readings)
    report.add_text(
        "The meters recorded two consecutive four-week periods with the "
        "same shift pattern. Total consumption fell from 10,000 to 8,800 kWh."
    )
    report.add_heading("Why storage changed", level=2)
    report.add_text(
        "The storage sensor also covers the forklift aisle. The night team "
        "logged 18 light activations while the storage area was empty. "
        "The next trial will track those events separately."
    )
    report.add_heading("Next review", level=2)
    report.add_text(
        "Facilities will compare four more weeks of readings and the night "
        "shift log on 28 June. The target for storage is below 2,160 kWh."
    )
    return report.create_report(compile_pdf=compile_pdf)


if __name__ == "__main__":
    main()
