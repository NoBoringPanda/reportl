"""Generate PDF reports and editable Typst source from Python.

Start with `Reporter` for documents or `TestReporter` for verdicts and
diagnostic messages. Use `plain_text` for literal data in markup fields.
The `reportl.sample` module contains complete, runnable examples.

Examples:
    >>> from pathlib import Path
    >>> from reportl import Reporter, brief_template
    >>> report = Reporter(Path("survey.pdf"), document_factory=brief_template)
    >>> report.add_heading("Measurements")
    >>> report.add_text("Three stations reported data.")
"""

from ._chart import Chart as Chart
from ._chart import LineStyle as LineStyle
from ._chart import Marker as Marker
from ._packages import PackageMode as PackageMode
from ._page import Logo as Logo
from ._page import PageLayout as PageLayout
from ._reporter import Image as Image
from ._reporter import PlainDocument as PlainDocument
from ._reporter import Prelude as Prelude
from ._reporter import Report as Report
from ._reporter import Reporter as Reporter
from ._reporter import TypstContent as TypstContent
from ._reporter import plain_text as plain_text
from ._templates import brief_template as brief_template
from ._templates import lab_template as lab_template
from ._testreport import TestReporter as TestReporter
from ._testreport import Verdict as Verdict
from ._theme import TextStyle as TextStyle
from ._theme import Theme as Theme

__all__ = [
    "Chart",
    "Image",
    "LineStyle",
    "Logo",
    "Marker",
    "PackageMode",
    "PageLayout",
    "PlainDocument",
    "Prelude",
    "Report",
    "Reporter",
    "TestReporter",
    "TextStyle",
    "Theme",
    "TypstContent",
    "Verdict",
    "brief_template",
    "lab_template",
    "plain_text",
]
