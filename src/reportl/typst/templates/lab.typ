// Laboratory report. Preserve native headings, tables and figure numbering.
#let lab-rule = rgb("#bfd2dd")
#let lab-ink = rgb("#124e70")
#set heading(numbering: "1.1")
#show heading.where(level: 1): set text(size: 18pt, fill: lab-ink)
#show heading.where(level: 1): set block(
  width: 100%, inset: (bottom: 7pt), stroke: (bottom: 1pt + lab-rule),
)
#show heading.where(level: 2): set text(size: 13pt, fill: lab-ink)
#set par(leading: 0.72em)
#set table(
  inset: (x: 10pt, y: 6pt),
  stroke: (x: none, y: 0.5pt + lab-rule),
  fill: (_, row) => if row == 0 { rgb("#e3f0f5") }
    else if calc.even(row) { rgb("#f5f9fb") },
)
#show table.cell.where(y: 0): set text(weight: "bold", fill: lab-ink)
#show figure.caption: set text(size: 9.5pt, fill: rgb("#36536b"))
#show outline.entry: set par(spacing: 0.85em)
