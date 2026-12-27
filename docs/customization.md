# Customizing a report

Start with the [seven runnable examples](../examples/README.md) to compare
layouts on the same inspection and try a company logo.

Pick the smallest extension that owns the setting you need. Both reporters
accept the same document hooks.

| Goal | Public API | When it runs |
| --- | --- | --- |
| Choose a document style | `document_factory=lab_template` or `document_factory=brief_template` | Installs bundled rules for headings, tables, paragraphs and figure captions after the prelude. |
| Change fonts, color, a logo or running text | `Theme`, `TextStyle`, `PageLayout`, `Logo` | Shared settings are applied to each document. |
| Define an import or change Typst defaults | `prelude=Prelude(source)` or `Prelude.from_file(path)` | Before the document factory's source and built-in test functions. |
| Add metadata or override a test function | `document_factory` | A zero-argument Python callable constructs one `TypstContent` when the reporter is created. Its markup follows the built-in test functions. |
| Add a reusable block to the body | `add_custom_content(component)` | Default mode calls `get_content_string()` at render time. Streaming mode prefers `iter_content()` at insertion time. |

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

## Where to start with Typst

| Goal | Files |
| --- | --- |
| Make a new document style | Copy [Lab](../src/reportl/typst/templates/lab.typ) or [Brief](../src/reportl/typst/templates/brief.typ) into your project. |
| Define a custom block or override diagnostics | Adapt [field-notes.typ](../src/reportl/typst/field-notes.typ) alongside [its Python example](../examples/custom_library.py). |
| Understand the built-in components | [test-report.typ](../src/reportl/typst/components/test-report.typ) renders test results. [pages.typ](../src/reportl/typst/components/pages.typ) handles running headers and footers. |

For example, copy Lab to `company.typ` in your working directory and
change `lab-ink` to a company color. Preview it with the existing sample.

```sh
uv run reportl-sample --report operations --style-file company.typ --output-dir build/company
```

Use the same file with either reporter by passing
`document_factory=lambda: Prelude.from_file("company.typ")`. Keep your
copy in your project so package upgrades leave your changes intact.

## Stream a custom component

In streaming mode a component may implement just `iter_content()`. Yield
trusted strings in order, including separators. Keep the fragments small
and escape external values as they arrive. The same interface works in
figures, preludes and document factories.

```python
from collections.abc import Iterator
from pathlib import Path
from reportl import Reporter, plain_text


class Readings:
    def iter_content(self) -> Iterator[str]:
        for i in range(10_000):
            yield plain_text(f"Sample #{i}")
            yield "\n\n"

    def get_content_string(self) -> str:
        return "".join(self.iter_content())


with Reporter(Path("readings.pdf"), streaming=True) as report:
    report.add_custom_content(Readings())
    report.create_report(compile_pdf=False)
```

Keep `get_content_string()` for the default mode. If it is the only method,
streaming mode calls it once and needs space for its entire return value.
For a large trusted library, a component can open a UTF-8 file inside
`iter_content()` and yield blocks from `read(65536)`. The existing
`Prelude.from_file()` still takes an immediate copy.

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
functions after the bundled [test components](../src/reportl/typst/components/test-report.typ).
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
