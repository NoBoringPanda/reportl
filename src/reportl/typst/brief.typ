// Project brief. Use unnumbered sections, warm accents and compact tables.
#let brief-ink = rgb("#3c3330")
#let brief-accent = rgb("#984627")
#set heading(numbering: none)
#set par(leading: 0.78em)
#show heading.where(level: 1): set text(size: 22pt, fill: brief-ink)
#show heading.where(level: 1): set block(
  inset: (left: 10pt), stroke: (left: 3pt + brief-accent),
)
#show heading.where(level: 2): set text(size: 13pt, fill: brief-accent)
#set table(
  stroke: none, inset: (x: 9pt, y: 5pt),
  fill: (_, row) => if row == 0 { rgb("#f3e5d9") }
    else if calc.even(row) { rgb("#faf6f0") },
)
#show table.cell.where(y: 0): set text(weight: "bold", fill: brief-ink)
#show figure.caption: set text(size: 9pt, fill: brief-accent)
