# Release notes

## Unreleased

<!-- version list -->

## v0.3.0

### Features

- Use `Reporter(streaming=True)` or `TestReporter(streaming=True)` to write
  Typst source to disk as you add content. `add_table_rows()` accepts an
  iterator of rows, and streaming charts accept generator-backed series.
  [Streaming example](https://github.com/NoBoringPanda/reportl#stream-large-reports) · [3fb998a](https://github.com/NoBoringPanda/reportl/commit/3fb998a8d71e09ebb24f0d57132d5fdc06da963e)
- Explore seven reporting workflows, including charts, branding, and custom
  Typst libraries. [Examples](https://github.com/NoBoringPanda/reportl/tree/main/examples)

### Bug Fixes

- Check commit emails against the history at the actual push destination ([f1c4dae](https://github.com/NoBoringPanda/reportl/commit/f1c4dae81f61cfaa9fe99b56d5f571182dbd0be1)).
- Preserve the packaged field notes and show all chart readings in the examples ([cfe5ae9](https://github.com/NoBoringPanda/reportl/commit/cfe5ae97f9d5731743ced73b20d2caac5423dff8)).

## v0.2.0

This first public release generates PDF reports and editable Typst source
from Python. Install with `python -m pip install reportl` on Python 3.11 or
later. Run `reportl-sample --report operations` for a one-page example.

### Reports and test results

- Combine pandas tables, images, captions, page breaks and custom Typst
  content. Use `plain_text()` for literal data.
- Summarize test verdicts and pass rates, add diagnostic messages and
  navigate the report with a table of contents and PDF bookmarks.
- Use `result.source` to locate the Typst file saved beside each PDF.

### Charts and offline use

Create scatter, line, area and bar charts from sequences or DataFrames.
The core package downloads chart dependencies on first use. To bundle
them locally, install `python -m pip install "reportl[offline]"` and run
`reportl-sample --package-mode offline`. See the
[installation guide](https://github.com/NoBoringPanda/reportl/blob/main/docs/installation.md)
for disconnected machines.
