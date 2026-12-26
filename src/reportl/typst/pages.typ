// Measure both running regions once in the document's page and font context.
#let report-pages(
  header: "", footer: "", header-align: left, footer-align: right,
  numbering: none, first: true, logo: none, position: "", style: (:), body,
) = context {
  let (w, h) = if page.flipped {
    (page.height, page.width)
  } else {
    (page.width, page.height)
  }
  assert(w != auto, message: "PageLayout needs a fixed page width")
  let height = if h == auto { w } else { h }
  let default-margin = calc.min(w, height) * (2.5 / 21)
  let margin(edge, extent, alternate: "") = {
    let m = page.margin
    if type(m) == dictionary {
      m = m.at(edge, default: m.at(alternate, default: auto))
    }
    if m == auto { default-margin } else { m.length.to-absolute() + extent * m.ratio }
  }
  let width = w - margin("left", w, alternate: "inside") - margin("right", w, alternate: "outside")
  let mark = if logo != none { logo(32% * width, 12% * height) }
  let band(region, caption, alignment, number: none) = {
    set text(..style)
    set par(justify: false, leading: 0.5em)
    let columns = (1fr,)
    let cells = (align(alignment, caption),)
    if number != none {
      if caption == "" {
        cells = (align(alignment, number),)
      } else {
        columns.push(auto)
        cells.push(align(right, number))
      }
    }
    if position == region + "-left" {
      columns.insert(0, auto)
      cells.insert(0, mark)
    } else if position == region + "-right" {
      columns.push(auto)
      cells.push(mark)
    }
    grid(columns: columns, column-gutter: 10pt, align: horizon, ..cells)
  }
  let upper = band("header", header, header-align)
  let number = if numbering != none {
    context counter(page).display(numbering, both: numbering == "1 / 1")
  }
  let lower = band("footer", footer, footer-align, number: number)
  let gap = 7mm
  let top-space = calc.max(margin("top", height), measure(upper, width: width).height + 2 * gap)
  let bottom-space = calc.max(margin("bottom", height), measure(lower, width: width).height + 2 * gap)
  assert(h == auto or top-space + bottom-space + 2 * text.size < h,
    message: "Header and footer leave too little room for the report body")
  set page(
    margin: (top: top-space, bottom: bottom-space),
    header-ascent: gap, footer-descent: gap, numbering: numbering,
    header: context if first or here().page() > 1 { upper },
    footer: context if first or here().page() > 1 { lower },
  )
  body
}
