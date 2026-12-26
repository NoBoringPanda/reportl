// A custom library for a TestReporter document factory.
#let field-ink = rgb("#234d46")
#show heading: set text(fill: field-ink)
#let field-note(code, body) = block(
  width: 100%, inset: 10pt, stroke: (left: 2pt + field-ink),
  fill: field-ink.lighten(92%),
)[
  #text(size: 9pt, weight: "bold", fill: field-ink, code)
  #h(0.7em) #body
]

// Keep the built-in verdict and summary, replacing just the diagnostics.
#let report-callout(kind, body) = field-note(upper(kind), body)
