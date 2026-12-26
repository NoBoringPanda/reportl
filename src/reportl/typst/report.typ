#let report-colors = (
    "NONE": gray,
    "PASS": green,
    "FAIL": red,
    "INCONCLUSIVE": gray,
    "ERROR": red,
  )

#let report-verdict(label, body, style: (:), colors: (:)) = {
  set text(..style)
  let palette = report-colors + colors
  block(width: 100%,
    stroke: 1pt + silver,
    inset: 8pt,
    radius: 4pt,
    fill: white,
  )[
    #grid(
      columns: (auto, 1fr),
      align: (center, left),
      grid.cell(inset: 4pt, fill: palette.at(label), text(weight: "bold")[#label]),
      grid.cell(inset: 4pt, body),
    )
  ]
}

#let report-callout(kind, body, style: (:), colors: (:)) = {
  set text(..style)
  let defaults = (
    "warning": (rgb("#a66a00"), rgb("#fff2cc")),
    "info": (blue, rgb("#cce1ff")),
    "error": (red, rgb("#ffcccc")),
    "trace": (gray, rgb("#eeeeee")),
  )
  let palette = if kind in colors {
    let accent = colors.at(kind)
    (accent, accent.lighten(88%))
  } else {
    defaults.at(kind)
  }
  block(width: 100%,
    stroke: 1pt + palette.at(0),
    inset: 8pt,
    radius: 4pt,
    fill: palette.at(1),
  )[#strong(upper(kind)) #h(0.6em) #body]
}

#let report-summary(title, author, status, counts, style: (:), colors: (:)) = {
  set text(..style)
  let palette = report-colors + colors
  let title-size = if "size" in style { 1.4em } else { 16pt }
  let today = datetime.today().display()
  let (passed, failed, inconclusive, errors, skipped) = counts
  let total = counts.sum()
  let assessed = total - skipped
  let rate = if assessed == 0 { "N/A" } else {
    str(calc.round(100 * passed / assessed, digits: 1)) + "%"
  }
  table(
    columns: (1fr, 1fr, auto),
    align: center + horizon,
    stroke: 0.6pt + silver,
    inset: 8pt,
    table.cell(colspan: 3, text(size: title-size, weight: "bold", title)),
    today, author,
    table.cell(fill: palette.at(status), strong(status)),
    table.cell(colspan: 3)[
      *Total: #total* #h(1fr) Pass rate: #rate

      PASS: #passed  ·  FAIL: #failed  ·  INCONCLUSIVE: #inconclusive  ·
      ERROR: #errors  ·  NONE: #skipped
    ],
  )
}
