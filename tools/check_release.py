"""Cross-check a clean release build against the proposed core tag."""

import sys
import tarfile
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path

from release import NOTES, project_version, require


def check_metadata(data: bytes, name: str, version: str) -> None:
    metadata = BytesParser().parsebytes(data)
    require(
        metadata["Name"] == name and metadata["Version"] == version,
        f"Expected {name} {version}",
    )


def check_build(dist: Path, tag: str) -> None:
    version = project_version()
    require(
        tag == f"v{version}" and NOTES.read_text().splitlines().count(f"## {tag}") == 1,
        "Release tag or heading mismatch",
    )
    companion = tomllib.loads(Path("packages/pyproject.toml").read_text())["project"]
    for name, expected in [
        ("reportl", version),
        (companion["name"], companion["version"]),
    ]:
        (wheel,) = dist.glob(f"{name.replace('-', '_')}-*.whl")
        with zipfile.ZipFile(wheel) as archive:
            check_metadata(
                archive.read(f"{name.replace('-', '_')}-{expected}.dist-info/METADATA"),
                name,
                expected,
            )
    (source,) = dist.glob("reportl-*.tar.gz")
    with tarfile.open(source) as sdist:
        metadata = sdist.extractfile(f"reportl-{version}/PKG-INFO")
        if metadata is None:
            raise SystemExit("Missing sdist metadata")
        check_metadata(metadata.read(), "reportl", version)


if __name__ == "__main__":
    check_build(Path(sys.argv[1]), sys.argv[2])
