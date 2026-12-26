### Breaking Changes

- After `create_report()`, read `result.source` for the report-specific
  Typst file (normally `<filename>.pdf.typ`). Replace references to the
  shared `output.typ`.

### Features

- Build PDF reports with a configurable prelude, headings, tables, page
  breaks, images, captioned figures and custom Typst content.
- Use `plain_text()` for literal data alongside trusted Typst markup.
- Add scatter, line, area and bar charts from sequences or DataFrames.
- Generate test reports with summaries, verdicts and diagnostic messages.

### Bug Fixes

- Preserve numeric precision in mixed DataFrame tables and punctuation
  after literal text.
- Shorten generated source filenames that would exceed filesystem limits.
