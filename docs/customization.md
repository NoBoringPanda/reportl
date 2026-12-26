# Customizing a report

Pick the smallest extension that owns the setting you need. Both reporters
accept the same document hooks.

| Goal | Public API | When it runs |
| --- | --- | --- |
| Choose a document style | `document_factory=lab_template` or `document_factory=brief_template` | Installs bundled rules for headings, tables, paragraphs and figure captions after the prelude. |
| Change fonts, color, a logo or running text | `Theme`, `TextStyle`, `PageLayout`, `Logo` | Shared settings are applied to each document. |
| Define an import or change Typst defaults | `prelude=Prelude(source)` or `Prelude.from_file(path)` | Before the document factory's source and built-in test functions. |
| Add metadata or override a test function | `document_factory` | A zero-argument Python callable constructs one `TypstContent` when the reporter is created. Its markup follows the built-in test functions. |
| Add a reusable block to the body | `add_custom_content(component)` | Each render calls `component.get_content_string()` at its position in the report. |

`TypstContent` is a structural protocol. A class with a
`get_content_string() -> str` method satisfies it without inheritance.
Include separators such as a trailing newline and treat the result as
trusted Typst. Escape external data with `plain_text()` in markup fields.
A `Report` is the return value of `create_report()` and holds paths to
the output and saved source.

The bundled factories return ordinary `Prelude` objects. For example, to
add your own rules after the lab template, return
`Prelude(lab_template().get_content_string() + "#set par(justify: true)\n")`
from a factory. Later Typst rules can override earlier theme and prelude
settings. Neither built-in factory sets the running header or footer.

## Add metadata

```python
from pathlib import Path
from reportl import PlainDocument, Reporter


def measurements() -> PlainDocument:
    doc = PlainDocument()
    doc.add_title("Pump inspection")
    doc.add_author("Facilities")
    return doc


report = Reporter(Path("pumps.pdf"), document_factory=measurements)
report.add_text("All seals dry.")
report.create_report()
```

`PlainDocument.add_title()` accepts trusted markup. Its `add_author()`
inserts a trusted string inside quotes, so escape embedded quotes and
backslashes. The `TestReporter` constructor accepts a literal author and
applies a nonempty title or author after custom document metadata.

## Load a local library

Run `uv run python examples/custom_library.py` from the checkout. The
[example](../examples/custom_library.py) pairs a Python observation with
a [field-note library](../src/reportl/typst/field-notes.typ). Inspect
`build/examples/field-notes.pdf` to see the equipment note and diagnostic
using the same green rule. To try it on all four diagnostic types, run
`uv run reportl-sample --style-file src/reportl/typst/field-notes.typ --output-dir build/field`.

`Prelude.from_file()` reads UTF-8 once and appends a newline when needed.
The saved source contains the definitions. Relative paths in Typst
`read`, `image`, `import` and `include` expressions still start at the
PDF directory. Keep related assets there. For a multi-file library that
should remain external, use a Typst import in a prelude and keep its files
beside the output. Only load trusted code.

## Customize test-specific blocks

A document factory can return a `Prelude` that redefines one or more
functions after the bundled [test template](../src/reportl/typst/report.typ).
Keep the positional arguments below. A function can save the original
binding and call it from a wrapper.

| Function | Arguments |
| --- | --- |
| `report-verdict(label, body)` | An uppercase outcome string and the description as content. |
| `report-callout(kind, body)` | A lowercase diagnostic kind and the message as content. |
| `report-summary(title, author, status, counts)` | Title content, literal author, uppercase status, then five counts in PASS, FAIL, INCONCLUSIVE, ERROR, NONE order. |

```typst
#let original-verdict = report-verdict
#let report-verdict(label, body) = original-verdict(label, [*Bench 3* · #body])
```

These functions exist only in `TestReporter`. An explicit `page_layout`
measures and replaces the running elements after the factory's markup.
A factory that changes the paper size or side margins should do so before
emitting any visible content.
