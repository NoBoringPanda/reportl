"""Stage one reviewed TestPyPI distribution without production credentials."""

import hashlib
import json
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import urlopen


def listing(index: str, package: str, version: str) -> dict[str, dict[str, str]]:
    """Read release file hashes and URLs, treating only 404 as absent."""
    try:
        with urlopen(f"https://{index}/pypi/{package}/{version}/json", timeout=30) as r:
            files = json.load(r)["urls"]
    except HTTPError as error:
        if error.code == 404:
            return {}
        raise
    if not files or any(f["yanked"] for f in files):
        raise SystemExit(f"Empty or yanked release on {index}")
    return {
        f["filename"]: {"hash": f["digests"]["sha256"], "url": f["url"]} for f in files
    }


def stage(package: str, version: str) -> None:
    """Check release order and copy only hash-matched files into a fresh dist."""
    plan = json.loads(Path(__file__).with_name("rehearsal.json").read_bytes())
    source = plan["source"]
    subprocess.run(["git", "merge-base", "--is-ancestor", source, "HEAD"], check=True)
    subprocess.run(
        ["git", "diff", "--exit-code", source, "HEAD", "--", ".", ":(exclude).github"],
        check=True,
    )
    core = tomllib.loads(Path("pyproject.toml").read_text())["project"]
    companion = tomllib.loads(Path("packages/pyproject.toml").read_text())["project"]
    versions = {p["name"]: p["version"] for p in (core, companion)}
    if not version or versions.get(package) != version:
        raise SystemExit("Package or version does not match the reviewed metadata")
    pin = companion["version"]
    if core["optional-dependencies"]["offline"] != [f"reportl-typst-packages=={pin}"]:
        raise SystemExit("Core and companion pins disagree")
    wheel = f"reportl_typst_packages-{pin}-py3-none-any.whl"
    expected = {wheel}
    if package == "reportl":
        published = listing("pypi.org", "reportl-typst-packages", pin)
        if wheel not in published or published[wheel]["hash"] != plan["sha256"][wheel]:
            raise SystemExit("Publish and verify the companion on PyPI first")
        expected = {f"reportl-{version}.tar.gz", f"reportl-{version}-py3-none-any.whl"}
    if listing("pypi.org", package, version):
        raise SystemExit("Version already exists on PyPI")
    files = listing("test.pypi.org", package, version)
    if set(files) != expected:
        raise SystemExit("Unexpected TestPyPI files")
    print(f"TestPyPI run {plan['test_run']} at `{source}`\n")
    output = Path("dist")
    output.mkdir()
    for name in sorted(expected):
        digest = plan["sha256"][name]
        url = files[name]["url"]
        location = urlparse(url)
        if (
            location.scheme != "https"
            or location.hostname != "test-files.pythonhosted.org"
        ):
            raise SystemExit("Unexpected TestPyPI file host")
        with urlopen(url, timeout=30) as response:
            data = response.read()
        if files[name]["hash"] != digest or hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f"Checksum mismatch for {name}")
        (output / name).write_bytes(data)
        print(f"- `{name}` SHA-256 `{digest}`")


if __name__ == "__main__":
    stage(*sys.argv[1:])
