# Seven ways to build an inspection report

Run `uv sync --locked` once from the repository root. Each command below
runs independently and saves a PDF and its Typst source in `build/examples/`.
Only the chart example needs chart packages. If you installed reportl
from PyPI, start with the [standalone example](../README.md#quick-start-with-the-installed-package).
The `examples` modules live in the checkout.

## 1. Write a first report

```sh
uv run python -m examples.getting_started
```

Open `inspection.pdf`. The [script](getting_started.py) puts the headings,
temperature table and maintenance note in one function, `add_inspection`.
The caller chooses the file and layout before adding any content.

```python
from pathlib import Path
from examples.getting_started import add_inspection
from reportl import Reporter

report = Reporter(Path("inspection.pdf"))
add_inspection(report)
report.create_report()
```

To adapt this to your project, move your existing `add_heading`, `add_text`
and `add_table` calls into a function like `add_inspection`. Keep the
report constructor and `create_report()` outside it.

## 2. Add test results

```sh
uv run python -m examples.checks
```

Open `checks.pdf`. The [test example](checks.py) passes a `TestReporter`
to the same function and appends two verdicts and an information box.
The summary shows two passes and a 100% pass rate. Change the second
`Verdict.PASS` to `Verdict.FAIL` and rerun to see the overall result
change to FAIL and the pass rate drop to 50%. The information box
doesn't count as a test.

## 3. Plot the temperature readings

```sh
uv run python -m examples.charts
```

Open `charts.pdf`. The [chart example](charts.py) reads the same
[DataFrame](getting_started.py) as the inspection table. Pass column names
to plot multiple series. The caption identifies the lines so the legend
can stay hidden and leave the final reading visible.

```python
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
```

![Supply and return temperatures over 30 minutes](../docs/images/chart.png)

The bar chart shows the difference between the two temperatures. Page two
plots individual return readings and shades the remaining margin below
24 °C. Try changing the last reading in `temperature_readings()` and rerun
both the inspection and chart examples.

Typst may download chart packages on first use. For disconnected machines,
see the [offline installation guide](../docs/installation.md). To draw a
reference line or combine series, see [plotting examples](../README.md#plotting-examples).

## 4. Place images and numbered figures

```sh
uv run python -m examples.images
```

Open `images.pdf`. The [image example](images.py) copies the
[pump schematic](assets/pump.svg) beside the PDF so Typst can find it.
Compare the small inline image with the larger numbered figure below
the readings.

```python
report.add_image("pump.svg", width="45%")
report.add_figure(
    Image("pump.svg", width="90%"),
    caption="Pump 3 supplies the load through the blue line.",
)
```

![Numbered figure showing supply and return flow](../docs/images/figure.png)

To use your own image, change the asset path in the script. You can also
pass `caption` directly to `add_image()` for a numbered image.
[More sizing options](../README.md#images-and-figures) include a fixed
height or a box that preserves the image proportions.

## 5. Compare templates

```sh
uv run python -m examples.templates
```

The [comparison script](templates.py) changes only the filename and
`document_factory`. Pass the template function itself, without parentheses.

| PDF | Setting | Preview of the same readings |
| --- | --- | --- |
| `default.pdf` | Omit the factory or use `None` | ![Default grid table](../docs/images/default.png) |
| `lab.pdf` | `document_factory=lab_template` | ![Numbered headings and alternating rows](../docs/images/lab.png) |
| `brief.pdf` | `document_factory=brief_template` | ![Compact table with warm accents](../docs/images/brief.png) |

Try changing the last return temperature in [one place](getting_started.py)
and rerun the comparison. All three tables will show the new reading.
To restyle the test report, import `lab_template` from `reportl` and add
`document_factory=lab_template` to the `TestReporter` constructor in
[checks.py](checks.py). Leave the verdicts and inspection function alone.

## 6. Apply company branding

```sh
uv run python -m examples.branding
```

Open `branded.pdf` beside `default.pdf`. The [branding example](branding.py)
uses `Theme` for green headings and 12-point body text. `PageLayout` places
a logo and company name above the inspection and a record label and page
count below it. The script writes its own SVG beside the PDF. To use your
own logo, put it in that directory and change the filename in `Logo`.

You can combine these settings with a template. Run the branding example
first so the logo is available, then try this from the checkout.

```python
from pathlib import Path
from examples.branding import layout, theme
from examples.getting_started import add_inspection
from reportl import Reporter, lab_template

report = Reporter(
    Path("build/examples/branded-lab.pdf"),
    document_factory=lab_template,
    theme=theme,
    page_layout=layout,
)
add_inspection(report)
report.create_report()
```

Lab sets its own heading colors and sizes, so its blue headings take
precedence over the green theme. The logo, footer and body text still
use the company settings. See [themes](../README.md#themes) and
[page layout](../README.md#headers-footers-and-logos) for more options.

## 7. Define a custom Typst component

```sh
uv run python -m examples.custom_library
```

Open `field-notes.pdf`. This [shorter inspection](custom_library.py)
introduces a new kind of content, an `Observation` for Pump 3.
The Python component escapes the asset and note with `plain_text()`.
The [Typst library](../src/reportl/typst/field-notes.typ) draws both the
observation and the built-in information box with a green rule.

Change `field-ink` in the library and rerun the script to recolor both
blocks without editing the Python data. Edit the library directly because
each render replaces the generated `.pdf.typ` file. Only load trusted
Typst code. The [customization guide](../docs/customization.md) explains
how to override individual functions while keeping the built-in summary.

## Longer examples

Run `uv run reportl-sample` for the [acceptance report with charts](simple_example.py)
or `uv run reportl-sample --report operations` for a [one-page brief](operations_brief.py).
Both write to `build/sample/`. See the [installation guide](../docs/installation.md)
for offline chart support.
