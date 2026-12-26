"""Apply a company theme and running header and footer to the inspection."""

from pathlib import Path

from examples.getting_started import add_inspection
from reportl import Logo, PageLayout, Reporter, TextStyle, Theme

theme = Theme(
    body=TextStyle(font="Libertinus Serif", size=12, color="#263749"),
    heading=TextStyle(color="#00695c"),
)
layout = PageLayout(
    logo=Logo("northbank.svg", width=36, height=28, position="header-left"),
    header="Northbank Facilities",
    header_align="right",
    footer="Maintenance records",
    footer_align="left",
    numbering="1 / 1",
)

if __name__ == "__main__":
    folder = Path("build/examples")
    folder.mkdir(parents=True, exist_ok=True)
    # Typst resolves image paths relative to the output PDF.
    (folder / "northbank.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 28">'
        '<path fill="#00695c" d="M0 26 12 2h9L9 26Z"/>'
        '<path fill="#39ab96" d="M15 26 27 2h9L24 26Z"/></svg>',
        encoding="utf-8",
    )
    report = Reporter(folder / "branded.pdf", theme=theme, page_layout=layout)
    add_inspection(report)
    print(report.create_report().output)
