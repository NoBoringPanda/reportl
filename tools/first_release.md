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
