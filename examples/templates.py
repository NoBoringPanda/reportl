"""Compare three layouts without changing a single reading."""

from pathlib import Path

from examples.getting_started import add_inspection
from reportl import Reporter, brief_template, lab_template

if __name__ == "__main__":
    folder = Path("build/examples")
    folder.mkdir(parents=True, exist_ok=True)
    for name, template in [
        ("default", None),
        ("lab", lab_template),
        ("brief", brief_template),
    ]:
        report = Reporter(folder / f"{name}.pdf", document_factory=template)
        add_inspection(report)
        print(report.create_report().output)
