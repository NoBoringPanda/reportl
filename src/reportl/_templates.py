"""Bundled document factories for common report styles."""

from importlib.resources import files

from ._reporter import Prelude


def _template(name: str) -> Prelude:
    path = files("reportl").joinpath("typst").joinpath("templates").joinpath(name)
    return Prelude(path.read_text(encoding="utf-8"))


def lab_template() -> Prelude:
    """Load the numbered laboratory report style for either reporter.

    Pass this function as document_factory for numbered headings, ruled
    sections, alternating table rows and compact captions. The template
    leaves paper size and running page elements to the caller.

    Returns:
        A prelude containing the bundled laboratory styles.

    Examples:
        >>> from pathlib import Path
        >>> from reportl import TestReporter, lab_template
        >>> report = TestReporter(Path("bench.pdf"), document_factory=lab_template)
    """
    return _template("lab.typ")


def brief_template() -> Prelude:
    """Load the unnumbered brief style for either reporter.

    Pass this function as document_factory for prominent section titles,
    a warm accent and compact tables. The template leaves paper size and
    running page elements to the caller.

    Returns:
        A prelude containing the bundled brief styles.

    Examples:
        >>> from pathlib import Path
        >>> from reportl import Reporter, brief_template
        >>> report = Reporter(Path("brief.pdf"), document_factory=brief_template)
    """
    return _template("brief.typ")
