"""Verify fresh builds against the selected package index before publishing."""

import hashlib
import json
import sys
import tomllib
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen


def hashes(index: str, package: str, version: str) -> dict[str, str]:
    """Get release hashes, treating only an HTTP 404 as absent."""
    try:
        with urlopen(f"https://{index}/pypi/{package}/{version}/json", timeout=30) as r:
            files = json.load(r)["urls"]
    except HTTPError as error:
        if error.code == 404:
            return {}
        raise
    if not files or any(f["yanked"] for f in files):
        raise SystemExit(f"Empty or yanked release on {index}: {package} {version}")
    return {f["filename"]: f["digests"]["sha256"] for f in files}


def verify(selection: str) -> None:
    """Require rehearsed bytes and check both destinations before any upload."""
    if selection not in {"both", "companion", "core"}:
        raise SystemExit("Unknown package selection")
    for kind, directory in (("companion", "packages"), ("core", ".")):
        if kind == "core" and selection == "companion":
            continue
        project = tomllib.loads((Path(directory) / "pyproject.toml").read_text())[
            "project"
        ]
        name, version = project["name"], project["version"]
        stem = f"{name.replace('-', '_')}-{version}"
        expected = {f"{stem}-py3-none-any.whl"}
        if kind == "core":
            expected.add(f"{stem}.tar.gz")
        local = {
            filename: hashlib.sha256((Path("dist") / filename).read_bytes()).hexdigest()
            for filename in expected
        }
        published = hashes("pypi.org", name, version)
        if selection == "core" and kind == "companion":
            if published != local:
                raise SystemExit("Publish the matching companion wheel on PyPI first")
            continue
        if published:
            raise SystemExit(f"{name} {version} already exists on PyPI")
        if hashes("test.pypi.org", name, version) != local:
            raise SystemExit(f"Build does not match TestPyPI for {name} {version}")
        for filename, digest in sorted(local.items()):
            print(f"- `{filename}` SHA-256 `{digest}`")


if __name__ == "__main__":
    verify(sys.argv[1])
