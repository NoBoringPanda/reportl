"""Use a Typst library and a Python component to format field observations."""

from dataclasses import dataclass
from pathlib import Path

from reportl import Prelude, Report, TestReporter, TypstContent, plain_text

LIBRARY = Path(__file__).resolve().parents[1] / "src/reportl/typst/field-notes.typ"


def field_document() -> TypstContent:
    """Load field-note styles after TestReporter's built-in definitions.

    Returns:
        The inline library that defines field-note and replaces report-callout.
    """
    return Prelude.from_file(LIBRARY)


@dataclass
class Observation:
    """Field note with literal data from the operator.

    Attributes:
        asset: Equipment identifier.
        note: Observation recorded at the bench.
    """

    asset: str
    note: str

    def get_content_string(self) -> str:
        """Render both values as literal data for the library function.

        Returns:
            A field-note call in Typst markup.
        """
        return f"#field-note([{plain_text(self.asset)}], [{plain_text(self.note)}])\n"


def create_inspection(output: Path) -> Report:
    """Write a small inspection report using the field-note style.

    Args:
        output: PDF path in an existing directory.

    Returns:
        The generated PDF and source paths.
    """
    report = TestReporter(
        output,
        title="Cooling loop inspection",
        author="Facilities team",
        document_factory=field_document,
    )
    report.add_heading("West plant room")
    report.add_custom_content(Observation("Pump #3", "Seal dry after 30 minutes."))
    report.add_verdict("PASS", "Return temperature stayed below 24 °C.")
    report.add_info("Next inspection due after 500 operating hours.")
    return report.create_report()


if __name__ == "__main__":
    folder = Path("build/examples")
    folder.mkdir(parents=True, exist_ok=True)
    print(create_inspection(folder / "field-notes.pdf").output)
