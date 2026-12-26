"""Place a schematic directly and as a numbered figure."""

from pathlib import Path
from shutil import copyfile

from examples.getting_started import add_inspection
from reportl import Image, Reporter

if __name__ == "__main__":
    folder = Path("build/examples")
    folder.mkdir(parents=True, exist_ok=True)
    # Typst resolves image paths relative to the PDF.
    asset = Path(__file__).parent / "assets/pump.svg"
    copyfile(asset, folder / asset.name)

    report = Reporter(folder / "images.pdf")
    report.add_image(asset.name, width="45%")
    add_inspection(report)
    report.add_heading("Flow direction", level=2)
    report.add_figure(
        Image(asset.name, width="90%"),
        caption="Pump 3 supplies the load through the blue line.",
    )
    print(report.create_report().output)
