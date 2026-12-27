# Report rendering

By default, Reporter stores an ordered list of TypstContent objects. A Prelude can
supply initial markup. A document factory supplies metadata, with
PlainDocument as the default. TestReporter adds a test-specific prelude.

In this mode, each component returns Typst markup through get_content_string(). The
reporter encodes one component at a time into a UTF-8 byte buffer.
See the [large report measurements](performance.md) for the tradeoffs.
Reporter.create_report() compiles the combined UTF-8 bytes with the PDF
directory as the Typst root by default. Pass `compile_pdf=False` to save only
the `.typ` source without invoking Typst. Before compiling, it atomically saves
those bytes beside the PDF, appending `.typ` to the full filename. If the filesystem
rejects the destination as too long, the same temporary file is renamed to
`reportl-<hash>.typ` using the SHA-256 digest of the filesystem-encoded PDF
filename. Other write errors propagate. The returned
`Report.source` points to this copy. Distinct PDF names keep separate
sources, including when compilation fails.

Both reporters surface Typst diagnostics through the original
`typst.TypstError`. The displayed error identifies the saved source
and includes the compiler's diagnostic when available. Locations in
included files still refer to those files. Package resolution and source
write errors occur before the compiler runs.

The public `plain_text()` helper emits a Typst string expression in markup
mode. A terminating semicolon keeps adjacent punctuation in markup mode.
It escapes quotes, backslashes and control characters using Typst
string syntax. Existing components interpolate the result just like other
markup, so callers can combine literal data with trusted formatting.
Use it only in markup fields, outside quoted strings and code expressions.

Table reads each pandas column's array in order and pairs values by row without
converting them to a shared numeric type. It omits the index and treats
headers and cells as trusted Typst markup. The renderer passes body cells as
separate table arguments so only the header repeats across pages. Zero rows produce a header-only
table. Zero columns raise `ValueError` before compilation.

To add a component, implement get_content_string() returning a string,
pass the object to add_custom_content(), then test its markup and PDF.
See the [extension guide](customization.md) and
[custom library example](../examples/custom_library.py) for a reusable
component, inlined styles and test function overrides.

`TestReporter` embeds the bundled `typst/components/test-report.typ` to render
its summary, verdicts and diagnostic messages offline. In default mode,
each `create_report()` counts the
verdict components in the ordered content list. Diagnostics never contribute.
The first present status in `ERROR > FAIL > INCONCLUSIVE > NONE > PASS` wins,
with `NONE` for an empty report. An explicit `final_verdict` overrides only
the status. The template derives the total and the percentage of non-`NONE`
results that passed from the five counts, with `N/A` for a zero denominator.

## Streaming source

With `streaming=True`, the reporter opens a private file beside the requested
output before rendering the prelude and document settings. Each addition
writes UTF-8 fragments through a 64 KiB buffer on the calling thread.
The caller waits for writes, and completed components are released.
The default mode still supports editing a DataFrame before rendering and
generating multiple snapshots.

The stream consumes `iter_content()` when available. Tables emit each header
and cell in order. A text iterator produces one paragraph even when it yields
many pieces. A generator or write failure during rendering closes the stream
and discards the incomplete file. A context manager also handles early exits.
As with other temporary files, an abrupt process termination may leave files
behind.

`TestReporter` records the position of the summary and keeps five counters.
When publishing it copies the prefix and body around the final summary in
bounded blocks. Allow space beside the destination for two copies of the
new source during this step, in addition to any previous report.

`create_report()` closes and atomically publishes the file once using the
same naming rules. Optional compilation reads this path with the PDF
directory as root. The source survives a compiler failure. Use a distinct
output name for each concurrent writer.

Chart shortcuts in streaming mode and explicit `Chart(streaming=True)`
consume one-shot data during rendering. They use temporary binary columns
for replay and temporary SQLite indexes for category and bar spacing
checks. Bar series that share one coordinate iterator reuse the saved numeric
column or category positions. Scratch files use the system temporary directory and are released
after each chart. The line sampler uses the first minimum and maximum of
each group in original order and selects corresponding error values.
A prebuilt ordinary chart still owns its lists. Both paths emit the same
Lilaq arrays in pieces. Package resolution happens on the first chart
in streaming mode, including charts in a test prelude or figure and reports
with PDF compilation disabled.

## Theme settings

The packaged templates in `typst/templates/` (Lab and Brief) use set and show-set rules
on native Typst elements, preserving navigation and table semantics. They
are opt-in document factories. The sample selects the lab factory by default.

The shared `Theme` and `TextStyle` values produce Typst set and show-set
rules before user settings. With no heading size override, Typst retains
its [built-in heading scale and spacing](https://github.com/typst/typst/blob/main/crates/typst-library/src/model/heading.rs).
Explicit font lists end with Libertinus Serif for installations without
the requested family. Typst may report an unknown font warning.

`TestReportPrelude` binds optional styles and color dictionaries to
the three template functions using Typst's `.with()`. The functions
keep their positional arguments and apply text settings locally. Both
charts and themes use the same validated color and string serialization.

## Running page elements

An optional `PageLayout` embeds `typst/components/pages.typ` after the document settings.
Its contextual show rule reads the paper dimensions and resolves the horizontal
[page margins](https://typst.app/docs/reference/layout/page/), including relative
and inside/outside values. It measures the header and footer grids at that
width. The top and bottom margins grow to fit wrapped text, a logo and a
7 mm gap on each side. Hiding the first page's running elements preserves
those margins. The layout requires a fixed page width and enough remaining
height for the body. Typst reports impossible layouts at compilation.

The logo uses the same `Image` component, quoting rules and compilation root
as other images. When both dimensions are supplied, Typst's `fit: "contain"`
keeps the aspect ratio. Logo boxes are capped at 32% of the content width
and 12% of the page height. Missing images still allow source-only output.

## Document navigation

`add_table_of_contents()` inserts a native
[Typst outline](https://typst.app/docs/reference/model/outline/). Typst
uses the location of each heading for links and page numbers, so repeated
titles need no generated identifiers. Its own title is an unoutlined heading.

The [Typst PDF exporter](https://github.com/typst/typst/blob/main/crates/typst-pdf/src/outline.rs)
includes numbered and unnumbered headings at every level by default.
Omitting `bookmark_depth` emits no settings. A supplied limit disables
automatic bookmarks, then restores Typst's `auto` behavior through the
requested level using a show-set rule. That rule matches resolved levels,
including headings in raw markup. An explicit `bookmarked` value on a
heading takes precedence. Printed depth affects only the outline.

## Charts

Chart implements TypstContent. By default, the Python API in _chart.py copies numeric
inputs when a series is added. The renderer in _lilaq.py builds scoped
Typst expressions and uses figure captions for automatic numbering.
Reporter resolves packages once per chart-bearing report in _packages.py,
including when `compile_pdf=False`.
The Lilaq import namespace is scoped to the current render so Chart overrides
can call super().get_content_string() without passing package settings.
AUTO uses a valid installed companion or normal resolution if absent.
ONLINE bypasses discovery. Both normal paths emit `@preview` and omit
compiler overrides, so Typst uses its cache and can fetch missing packages.
Recompile these files with `typst compile test-report.pdf.typ test-report.pdf`.

OFFLINE and bundled AUTO check the companion version, inventory digest
and every file hash before writing source. A missing or corrupt installation
in OFFLINE requires `pip install --force-reinstall "reportl[offline]"`.
A failed bundled render never retries online. During preparation, quoted
`@preview/` paths in Typst sources become `@reportl/`, including optional
imports outside the built-in chart features. Typst resolves this private
namespace locally and fails on missing dependencies. The compiler's
package path points to the installed bundle. To reproduce that configuration
with the CLI, run the following in the output directory.

```sh
root=$(python -c 'from pathlib import Path; import reportl_typst_packages as p; print(Path(p.__file__).parent / "bundle")')
typst compile --package-path "$root" test-report.pdf.typ test-report.pdf
```

This guarantee covers built-in charts only. Custom content, preludes and
raw Typst can import other packages and need separate network isolation.

The core contains the Typst components, templates and generated pins. The companion contains
Lilaq, Tiptoe, Zero and Elembic with their manifests and license notices.
[The dependency manifest](../packages/dependencies.toml) controls the
versions and archive checksums. See [bundle preparation](../CONTRIBUTING.md#preparing-chart-packages)
for the development and release workflow.

## Images and figures

`Reporter.add_image()` emits a Typst image and can optionally wrap it in a
numbered figure with a caption. `Reporter.add_figure()` wraps any
`TypstContent`, such as the public `Image` content class, in a captioned
figure. Image paths are interpreted relative to the output PDF's directory;
keep the referenced files there when compiling. Image dimensions are Typst
length expressions such as `"80%"` or `"10cm"`. Captions and dimensions accept
trusted Typst markup/expressions, like other report content.
