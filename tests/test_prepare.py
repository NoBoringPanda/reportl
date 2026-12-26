import io
import tarfile
import tomllib
from pathlib import Path

import pytest

from packages.prepare import HERE, digest, extract
from reportl._pins import BUNDLE_VERSION, LILAQ_VERSION, MANIFEST_SHA256


def test_manifest_matches_generated_pins():
    manifest = HERE / "dependencies.toml"
    assert digest(manifest) == MANIFEST_SHA256
    assert (
        tomllib.loads(manifest.read_text("utf-8"))["lilaq"]["version"] == LILAQ_VERSION
    )
    project = tomllib.loads((HERE.parent / "pyproject.toml").read_text("utf-8"))[
        "project"
    ]
    assert project["optional-dependencies"]["offline"] == [
        f"reportl-typst-packages=={BUNDLE_VERSION}"
    ]


def test_checksum_before_extraction(tmp_path: Path):
    archive = tmp_path / "bad.tar.gz"
    archive.write_bytes(b"not an archive")
    with pytest.raises(ValueError, match="SHA-256"):
        extract(archive, tmp_path / "dest", "test", {"sha256": "0" * 64})


@pytest.mark.parametrize("name", ["../outside", "/absolute", "symlink"])
def test_reject_unsafe_members(tmp_path: Path, name: str):
    archive = tmp_path / "unsafe.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        member = tarfile.TarInfo(name)
        if name == "symlink":
            member.type = tarfile.SYMTYPE
            member.linkname = "../outside"
        tar.addfile(member, io.BytesIO())
    with pytest.raises(ValueError, match="archive"):
        extract(archive, tmp_path / "dest", "test", {"sha256": digest(archive)})
    assert not (tmp_path / "outside").exists()
