# reportl

Generate PDF reports from Python with Typst and pandas. Requires Python 3.11 or newer.

Install with `python -m pip install reportl` or use
`python -m pip install "reportl[offline]"` to bundle the dependencies for
built-in charts. See the [installation guide](https://github.com/NoBoringPanda/reportl/blob/main/docs/installation.md) for a
disconnected installation and sample verification.

Browse the [API reference](https://github.com/NoBoringPanda/reportl/blob/main/CONTRIBUTING.md#api-reference) for the public
classes, methods and sample builders. The CI artifact `api-reference`
contains a searchable copy that opens locally from `index.html`.

## One inspection, three layouts

Choose `Reporter` for a general document or `TestReporter` for automatic
verdicts and a results summary. Both accept the same layout options.
Here are excerpts from the same inspection rendered three ways.

| Default | Lab | Brief |
| --- | --- | --- |
| ![Plain headings and a grid table](https://raw.githubusercontent.com/NoBoringPanda/reportl/main/docs/images/default.png) | ![Numbered blue headings and striped rows](https://raw.githubusercontent.com/NoBoringPanda/reportl/main/docs/images/lab.png) | ![Unnumbered headings with warm accents and a compact table](https://raw.githubusercontent.com/NoBoringPanda/reportl/main/docs/images/brief.png) |
| Omit `document_factory` | `document_factory=lab_template` | `document_factory=brief_template` |

From a checkout, run `uv sync --locked` and then
`uv run python -m examples.templates`. Open the three PDFs in
`build/examples/`. Each uses the same [inspection function](https://github.com/NoBoringPanda/reportl/blob/main/examples/getting_started.py).

```python
from pathlib import Path
from examples.getting_started import add_inspection
from reportl import Reporter, brief_template, lab_template

folder = Path("build/examples")
folder.mkdir(parents=True, exist_ok=True)
for name, template in [
    ("default", None),
    ("lab", lab_template),
    ("brief", brief_template),
]:
    report = Reporter(folder / f"{name}.pdf", document_factory=template)
    add_inspection(report)
    report.create_report()
```

### Seven runnable examples

Follow the [walkthrough](https://github.com/NoBoringPanda/reportl/blob/main/examples/README.md) or start with any example.

| Goal | Run from the repository root |
| --- | --- |
| 1. [Write a first report](https://github.com/NoBoringPanda/reportl/blob/main/examples/getting_started.py) | `uv run python -m examples.getting_started` |
| 2. [Add test results](https://github.com/NoBoringPanda/reportl/blob/main/examples/checks.py) | `uv run python -m examples.checks` |
| 3. [Plot graphs and charts](https://github.com/NoBoringPanda/reportl/blob/main/examples/charts.py) | `uv run python -m examples.charts` |
| 4. [Place images and figures](https://github.com/NoBoringPanda/reportl/blob/main/examples/images.py) | `uv run python -m examples.images` |
| 5. [Compare templates](https://github.com/NoBoringPanda/reportl/blob/main/examples/templates.py) | `uv run python -m examples.templates` |
| 6. [Apply company branding](https://github.com/NoBoringPanda/reportl/blob/main/examples/branding.py) | `uv run python -m examples.branding` |
| 7. [Define a custom Typst component](https://github.com/NoBoringPanda/reportl/blob/main/examples/custom_library.py) | `uv run python -m examples.custom_library` |

Only the chart example may need a download on first use. See the [chart options](#charts).

## Quick start with the installed package

This standalone example needs only `reportl` and its dependencies.

```python
from pathlib import Path
import pandas as pd
from reportl import Reporter

report = Reporter(Path("measurements.pdf"))
report.add_heading("Measurements")
report.add_text("Values recorded at noon.")
report.add_table(pd.DataFrame({"Sensor ID": [17, 18], "Temperature": [21.5, 22.1]}))
result = report.create_report()
print(result.source)  # measurements.pdf.typ
```

To save the Typst source without compiling a PDF, pass `compile_pdf=False`.
The sample command also supports `uv run reportl-sample --typst-only`.

```python
result = report.create_report(compile_pdf=False)
print(result.source)  # measurements.pdf.typ
```

Tables preserve column order and omit the DataFrame index. Integer IDs
stay integers alongside decimal readings. A frame with no rows produces
a header-only table. A frame with no columns raises `ValueError` during
rendering, which happens immediately in streaming mode.

Create the output directory first. Reports with distinct PDF names can run
concurrently in the same directory. Each compiles its own source.
Each render saves its Typst source beside the PDF by appending `.typ` to
the full filename. If that name is too long for the filesystem, reportl
uses a shorter `reportl-<hash>.typ` name. Use `result.source` to locate
either file. Rendering the same PDF again replaces its source, even
if compilation fails.

## Full sample reports

After installation, run `reportl-sample` to generate a test report.

Run `uv run reportl-sample` from a checkout to generate
`build/sample/test-report.pdf` and its adjacent `test-report.pdf.typ`. The sample
shows an acceptance decision, test results, diagnostics, bench diagrams
and all four built-in chart types. The [simple example](https://github.com/NoBoringPanda/reportl/blob/main/examples/simple_example.py)
uses the same [report builder](https://github.com/NoBoringPanda/reportl/blob/main/src/reportl/sample.py).

Run `uv run reportl-sample --report operations` for a second, chart-free example.
It writes a one-page lighting trial brief to `build/sample/operations.pdf`.
Both examples use fictional data and write a separate Typst source beside
the PDF. Try `--typst-only` to inspect the markup without compiling it.

To check isolation, run the example above in the sample output directory.
Confirm that `measurements.pdf.typ` contains the measurements and
`test-report.pdf.typ` still contains the sample test results.

### Stream large reports

Use `streaming=True` with `Reporter` or `TestReporter` to write the source
as you add content. For example, generate one table from a million rows
without building a DataFrame.

```python
from pathlib import Path
from reportl import Reporter

with Reporter(Path("measurements.pdf"), streaming=True) as report:
    report.add_heading("Measurements")
    report.add_table_rows(
        columns=["Sample", "Reading"],
        rows=((i, i % 53) for i in range(1_000_000)),
    )
    result = report.create_report(compile_pdf=False)
print(result.source)
```

Each addition consumes its input on the calling thread. You can release or
change a DataFrame after `add_table()` returns. Pass an iterable of strings to
`add_text()` for a single paragraph, or provide
[custom fragments](docs/customization.md#stream-a-custom-component).
Chart shortcuts accept generators. For several series on one chart, use
`Chart(streaming=True)` and pass it to `add_chart()` once.

Call `create_report()` once to publish the complete source. A second call
or a later addition raises `RuntimeError`. Leaving the block before publication
discards temporary output. Outside a block, use `close()` to cancel.
A failure while writing leaves any earlier source in place. If PDF compilation
fails, the new source is available for diagnosis.

Memory depends on the largest input chunk, cell and fixed report settings.
Data already held by your code and PDF compilation have separate costs.
Charts and test summaries can require extra temporary disk space. See the
[streaming measurements](docs/performance.md#streaming-measurements).

### Finding a Typst compilation error

Run `uv run reportl-sample --show-compile-error` to see an intentional error.
Open `build/sample/diagnostic.pdf.typ` at the reported line. Typst marks
`voltage` in `#voltage()` because the example never defines that function.
To print the measurement directly, use `report.add_text("Full-load voltage: 4.62 V")`
in your Python code. The next render overwrites any edits to the generated file.

Both reporters raise `typst.TypstError`. Printing the exception shows the
saved source path and compiler message, plus the location, excerpt and
hints when Typst supplies them. A failure to resolve the offline bundle
before compilation raises `RuntimeError` with installation instructions.

### Mixing plain text and Typst

Strings in markup fields still accept raw Typst. Use `plain_text()` on each
external value before inserting it into trusted markup. For example, this
prints a bold label followed by the exact meter message, including the stars.

```python
from reportl import plain_text

message = "Meter #3 [*LOW*] @bench"
report.add_text(f"*Reading:* {plain_text(message)}")
```

Both reporters accept the result in paragraphs, headings, table headers
and cells, and figure captions. It also works in test titles, verdicts and
diagnostic messages. Pass ordinary strings directly for chart labels,
chart captions, image paths and the test report author. These fields
already take literal values. Keep code such as preludes and image width
expressions trusted.


See the [walkthrough](https://github.com/NoBoringPanda/reportl/blob/main/examples/README.md), [contribution guide](https://github.com/NoBoringPanda/reportl/blob/main/CONTRIBUTING.md),
[architecture](https://github.com/NoBoringPanda/reportl/blob/main/docs/architecture.md) and [roadmap](https://github.com/NoBoringPanda/reportl/blob/main/docs/roadmap.md).
The [large-report benchmark](https://github.com/NoBoringPanda/reportl/blob/main/docs/performance.md) covers construction,
source generation, compilation and memory use.

MIT licensed.

## Test reports

```python
from pathlib import Path
from reportl import TestReporter, Verdict

report = TestReporter(Path("checks.pdf"), title="Device checks", author="QA")
report.add_verdict(Verdict.PASS, "*Voltage* within range.")
report.add_info("Measured at room temperature.")
report.create_report()
```

The author is literal text, so email addresses work directly. Page settings
in a custom prelude or document factory override the test report defaults.

By default, the overall verdict is calculated from individual results using
the priority `ERROR > FAIL > INCONCLUSIVE > NONE > PASS`. A report without
individual verdicts has status `NONE`. Each render counts every
`add_verdict` once. The total includes all five categories. The pass rate
is the percentage of non-`NONE` results that passed, including errors and
inconclusive results in the denominator. It shows `N/A` if there are no
such results.

Pass `final_verdict=Verdict.PASS` (or another verdict) to override the
calculated status. Explicitly passing `Verdict.NONE` keeps the summary
at `NONE`. Overrides leave the statistics unchanged. Use `add_warning`, `add_info`, `add_error` and
`add_trace` for diagnostic messages. These accept trusted Typst markup just
like verdict descriptions.

## Report templates

To build your own style, see [which Typst files to copy](https://github.com/NoBoringPanda/reportl/blob/main/docs/customization.md#where-to-start-with-typst).

Use the built-in document factories with either reporter. `lab_template`
numbers headings and adds blue rules and alternating table rows.
`brief_template` uses unnumbered sections, warm accents and compact tables.
Omit the factory to keep the original style.

```python
from pathlib import Path
from reportl import Reporter, brief_template

report = Reporter(Path("brief.pdf"), document_factory=brief_template)
report.add_heading("Quarterly review")
report.add_text("All three stations are back in service.")
report.create_report()
```

Compare `uv run reportl-sample` with
`uv run reportl-sample --template brief --output-dir build/sample-brief`.
Both styles are bundled with the core package.

## Themes

Pass the same `Theme` to either reporter. An empty theme keeps the original
styles. Each `TextStyle` accepts a literal font family, size in points and
a named chart color or `#RRGGBB`. Missing families fall back to the bundled
Libertinus Serif. Omit the heading size to preserve the level hierarchy.

```python
from pathlib import Path
from reportl import TestReporter, TextStyle, Theme

theme = Theme(
    body=TextStyle(font="Source Serif 4", size=11, color="#263749"),
    heading=TextStyle(color="#124e70"),
    summary=TextStyle(size=11),
    verdict=TextStyle(size=10),
    callout=TextStyle(color="navy"),
    verdict_colors={"PASS": "#bce7d7", "FAIL": "#ffcebf"},
    callout_colors={"warning": "#bc700f"},
)
report = TestReporter(Path("inspection.pdf"), title="Inspection", theme=theme)
report.add_heading("Power supply")
report.add_verdict("PASS", "Voltage within range.")
report.add_warning("Replace the probe before the next inspection.")
report.create_report()
```

Test-specific options affect only `TestReporter`. Use the five uppercase
verdict values for background colors and `warning`, `info`, `trace` or
`error` for callout accents. The template lightens the accent for the
background. Choose colors that keep the text readable. A custom prelude
can override the shared text and heading settings.

## Headers, footers and logos

Pass `page_layout` to replace the running text and numbering. Both reporters
measure the header and footer after applying your page settings. Create the
output directory and put `logo.svg` there before compiling this example.

```python
from pathlib import Path
from reportl import Logo, PageLayout, Reporter

layout = PageLayout(
    header="Northbank Instruments   /   Inspection #4",
    header_align="right",
    logo=Logo("logo.svg", width=72, height=28, position="header-left"),
    footer="Quality team",
    footer_align="left",
    numbering="1 / 1",
    show_on_first_page=False,
)
report = Reporter(Path("inspection.pdf"), page_layout=layout)
report.add_heading("Inspection")
report.add_page_break()
report.add_heading("Findings")
report.create_report()
```

Running text is literal. Choose `left`, `center` or `right` alignment.
Use `numbering="1"` for the page number alone, `"i"` or `"I"` for Roman
numerals, or `None` to hide numbers. Hiding the first page's running
elements preserves page counts and margins. Put a logo on either edge
of the header or footer, for example `position="footer-right"`. Its box
uses points and shrinks to fit the page, preserving the image's proportions.
The [sample](https://github.com/NoBoringPanda/reportl/blob/main/src/reportl/sample.py) writes its own SVG.

## Custom Typst libraries

Use `Prelude.from_file("company.typ")` as a prelude for shared settings.
To override test functions, pass
`document_factory=lambda: Prelude.from_file("company.typ")`. See the
[extension guide](https://github.com/NoBoringPanda/reportl/blob/main/docs/customization.md) and
[field inspection example](https://github.com/NoBoringPanda/reportl/blob/main/examples/custom_library.py).

## Contents and bookmarks

Both reporters can insert a linked table of contents wherever you call
`add_table_of_contents()`. Numbered and unnumbered headings are included.
The contents title is excluded from its own entries.

```python
from pathlib import Path
from reportl import Reporter

report = Reporter(Path("survey.pdf"), bookmark_depth=2)
report.add_table_of_contents(title="Sections", depth=1)
report.add_page_break()
report.add_heading("Results")
report.add_heading("Measurements", level=2)
report.add_heading("Raw log", level=2, outlined=False, bookmarked=True)
report.create_report()
```

The printed list includes only Results. The PDF sidebar also includes
Measurements and Raw log. Omit either depth to keep Typst's default of
all outlined levels. Use `bookmark_depth=0` to turn off automatic bookmarks
and `title=None` to omit the printed title. A heading's `bookmarked` option
overrides the document setting. Heading and title strings accept trusted
Typst markup, including the result of `plain_text()`.

## Charts

Both reporters accept Python sequences and DataFrame column names. The
plotting methods follow familiar Matplotlib conventions. Lilaq renders
the charts in Typst. Install with `pip install reportl` to let Typst
download pinned chart packages on first use and reuse its cache.

Install `pip install "reportl[offline]"` to include all built-in chart
dependencies. For disconnected installations, [prepare a wheelhouse](https://github.com/NoBoringPanda/reportl/blob/main/docs/installation.md#install-on-a-disconnected-machine)
first. Both reporters accept the same keyword-only option.

```python
from pathlib import Path
from reportl import PackageMode, TestReporter

report = TestReporter(Path("sweep.pdf"), package_mode=PackageMode.OFFLINE)
report.add_line_chart([0, 1, 2], [5.0, 4.9, 4.6], caption="Supply voltage")
report.create_report()
```

- `PackageMode.AUTO` defaults to the installed bundle when available and
  uses normal Typst resolution when absent.
- `PackageMode.ONLINE` ignores the bundle and can work with a warm cache.
- `PackageMode.OFFLINE` requires the bundle for built-in charts and fails
  before compilation if it is missing. Raw Typst, custom components and
  preludes may still access the network. Isolate them separately.

Reports without charts skip package resolution. AUTO and OFFLINE reject
incompatible or damaged bundles. Run
`pip install --force-reinstall "reportl[offline]"` to repair the installation.
The selected package mode also applies to chart imports when you pass
`compile_pdf=False`. With the bundle selected, the source imports `@reportl`
and can be [compiled offline](https://github.com/NoBoringPanda/reportl/blob/main/docs/architecture.md#charts).

Use the [sample](https://github.com/NoBoringPanda/reportl/blob/main/docs/installation.md#verify-the-installation-with-the-sample)
to compare modes and inspect the generated Typst imports.

### Plotting examples

```python
from pathlib import Path

import pandas as pd

from reportl import Chart, Reporter

report = Reporter(Path("sweep.pdf"))
df = pd.DataFrame({"load": [0, 1, 2], "A": [5.0, 4.9, 4.6], "B": [5.0, 4.8, 4.7]})
report.add_line_chart(data=df, x="load", y=["A", "B"], xlabel="Load (A)", ylabel="V")
report.add_bar_chart(["Idle", "Full"], [5.0, 4.6], caption="Output voltage")

chart = Chart(title="Run A", xlabel="Load (A)", ylabel="Voltage (V)")
chart.plot(df["load"], df["A"], marker="o", label="Measured")
chart.axhline(4.75, color="red", linestyle="--", label="Minimum")
report.add_chart(chart)
report.create_report()
```

- Use `add_line_chart`, `add_scatter_chart`, `add_bar_chart` or
  `add_area_chart` with `x` and `y`. With `data=df`, pass one X column
  and one or more Y columns. Multiple Y columns supply legend labels.
- Combine `plot` (also `add_line`), `scatter`, `bar`, `fill_between` and
  `axhline` on a Chart. Use `fill_between(x, upper, lower)` for a tolerance
  band. Pass symmetric errors as `yerr` to `plot`, `scatter`,
  `add_line_chart` or `add_scatter_chart`. Supply one error per observation.
  Multiple DataFrame series share the same errors.
- Use `label` for a legend entry, `legend=False` to hide the legend and
  `caption` for a numbered figure. Labels, titles and captions are literal.
  Choose colors by name or `#RRGGBB`, markers with `o`, `s`, `d` or `*`,
  and line styles with `-`, `--`, `:` or `-.`. The Marker and LineStyle
  enums also work.
- Supply equal-length, finite numeric coordinates in plotting order.
  Clean missing values first. Categorical bars use unique strings in the
  same order across series. Use `xscale="log"` or `yscale="log"` only for
  positive coordinates and bounds.
- Set `max_points=500` to reduce dense lines before serialization. Each line
  retains its endpoints and local minima and maxima in consecutive groups
  of observations. Other plot types keep all points. The default keeps all
  samples. See [the sample](https://github.com/NoBoringPanda/reportl/blob/main/src/reportl/sample.py) for all four chart types.

## Images and figures

Add a local image directly, optionally with a caption and width:

```python
from pathlib import Path
from reportl import Image, Reporter

report = Reporter(Path("measurements.pdf"))
report.add_image("load-sweep.svg", width="80%", caption="Voltage under load")
report.add_figure(Image("sensor-layout.svg", width="60%"), caption="Sensor layout")
report.create_report()
```

Image paths are relative to the output PDF's directory. Keep the image files
there when the report is compiled. Pass `height="4cm"` alone or with a
width to `add_image()` or `Image`. With both bounds, the whole image fits
inside the box without stretching. `add_figure()` can also wrap any custom
`TypstContent`. Captions and dimensions accept trusted Typst syntax.
The [sample](https://github.com/NoBoringPanda/reportl/blob/main/src/reportl/sample.py) includes a self-contained SVG example.
