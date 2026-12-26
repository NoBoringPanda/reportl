"""Preview or stage a core release in a disposable, full checkout of main."""

import argparse
import os
import re
import subprocess
import tomllib
from pathlib import Path

PROJECT = Path("pyproject.toml")
NOTES = Path("CHANGELOG.md")
MARKER = "<!-- version list -->"
VERSION = r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"


def run(*args: str) -> str:
    return subprocess.check_output(args, text=True).strip()


def psr_version(*flags: str) -> str:
    # PSR writes a version even for a no-op. Only this wrapper owns step outputs.
    env = os.environ.copy()
    env.pop("GITHUB_OUTPUT", None)
    return subprocess.check_output(
        ["semantic-release", "version", *flags], text=True, env=env
    ).strip()


def inventory_digest(ref: str) -> str:
    pins = run("git", "show", f"{ref}:src/reportl/_pins.py")
    match = re.search(r'^INVENTORY_SHA256 = "([0-9a-f]{64})"$', pins, re.MULTILINE)
    if not match:
        raise SystemExit(f"Invalid inventory digest at {ref}")
    return match[1]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def project_version() -> str:
    project = tomllib.loads(PROJECT.read_text())["project"]
    companion = tomllib.loads(Path("packages/pyproject.toml").read_text())["project"]
    pin = f"reportl-typst-packages=={companion['version']}"
    require(
        project["optional-dependencies"]["offline"] == [pin], "Offline pin mismatch"
    )
    version = project["version"]
    require(bool(re.fullmatch(VERSION, version)), "Expected a stable core version")
    run("uv", "lock", "--check")
    return version


def version_key(version: str) -> tuple[int, ...]:
    require(bool(re.fullmatch(VERSION, version)), f"Invalid stable version {version}")
    return tuple(map(int, version.split(".")))


def preview(first: bool) -> tuple[str, str, str]:
    base = run("git", "rev-parse", "HEAD")
    require(
        run("git", "branch", "--show-current") == "main"
        and base == run("git", "rev-parse", "origin/main")
        and run("git", "rev-parse", "--is-shallow-repository") == "false"
        and not run("git", "status", "--porcelain"),
        "Require a clean full checkout of origin/main",
    )
    current = project_version()
    notes = NOTES.read_text()
    require(
        notes.count(MARKER) == notes.count("## Unreleased") == 1,
        "Invalid changelog markers",
    )
    tags = run(
        "git", "tag", "--list", "v[0-9]*", "--sort=-version:refname"
    ).splitlines()
    print(f"Base {base}, previous tag {tags[0] if tags else 'none'}", flush=True)
    if not tags:
        require(
            first and current == "0.1.0" and not notes.split(MARKER)[1].strip(),
            "Verify release history before requesting the first 0.2.0 release",
        )
        return base, current, "0.2.0"
    tag = tags[0]
    require(
        not first
        and tag == f"v{current}"
        and tag in run("git", "tag", "--merged", "HEAD").splitlines(),
        "Latest core tag must match main and project metadata",
    )
    released = tomllib.loads(run("git", "show", f"{tag}:pyproject.toml"))
    require(released["project"]["version"] == current, "Tagged metadata mismatch")
    bundle_changes = run(
        "git",
        "diff",
        "--name-only",
        tag,
        "HEAD",
        "--",
        "packages/dependencies.toml",
        "packages/reportl_typst_packages",
    )
    if bundle_changes or inventory_digest(tag) != inventory_digest("HEAD"):
        old = tomllib.loads(run("git", "show", f"{tag}:packages/pyproject.toml"))
        new = tomllib.loads(Path("packages/pyproject.toml").read_text())
        require(
            version_key(new["project"]["version"])
            > version_key(old["project"]["version"]),
            "Bump the changed companion",
        )
    next_version = psr_version("--print")
    require(
        version_key(next_version) >= version_key(current), "PSR proposed a downgrade"
    )
    if next_version != current:
        require(f"v{next_version}" not in tags, "Tag exists")
        require(
            f"## v{next_version}" not in notes.splitlines(), "Duplicate release heading"
        )
    return base, current, next_version


def prepare(first: bool, current: str, version: str) -> None:
    original = NOTES.read_text()
    top, previous = original.split(MARKER)
    header, handwritten = top.split("## Unreleased")
    heading = f"## v{version}"
    require(heading not in previous.splitlines(), "Duplicate release heading")
    if first:
        PROJECT.write_text(
            PROJECT.read_text().replace(
                f'version = "{current}"', f'version = "{version}"', 1
            )
        )
        curated = Path("tools/first_release.md").read_text()
        NOTES.write_text(
            f"{header}## Unreleased\n\n{MARKER}\n\n{heading}\n\n{handwritten.strip()}\n\n{curated}"
        )
    else:
        messages = run(
            "git", "log", "--no-merges", "--format=%B%x00", f"v{current}..HEAD"
        )
        for message in messages.split("\0"):
            if re.match(r"\w+(?:\([^)]*\))?!:", message.strip()):
                require(
                    bool(re.search(r"^BREAKING CHANGE: +\S", message, re.MULTILINE)),
                    "Missing BREAKING CHANGE migration footer",
                )
        psr_version(
            "--no-commit",
            "--no-tag",
            "--no-push",
            "--no-vcs-release",
            "--skip-build",
        )
    run("git", "switch", "-c", f"release/{version}")
    run("uv", "lock")
    require(
        project_version() == version, "Generated project version differs from preview"
    )
    updated = NOTES.read_text()
    require(
        updated.splitlines().count(heading) == 1
        and updated.startswith(f"{header}## Unreleased\n\n{MARKER}\n\n{heading}\n")
        and updated.rstrip().endswith(previous.rstrip())
        and (not handwritten.strip() or updated.count(handwritten.strip()) == 1),
        "Check generated heading, handwritten notes and previous releases",
    )
    run("git", "add", "CHANGELOG.md", "pyproject.toml", "uv.lock")
    require(
        set(run("git", "diff", "--cached", "--name-only").splitlines())
        == {"CHANGELOG.md", "pyproject.toml", "uv.lock"},
        "Unexpected staged release files",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--first", action="store_true", help="Confirm no release ever shipped"
    )
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    base, current, version = preview(args.first)
    if current == version:
        print("No release needed")
    else:
        print(f"Proposed v{version}")
        if args.prepare:
            prepare(args.first, current, version)
            if output := os.getenv("GITHUB_OUTPUT"):
                with open(output, "a") as stream:
                    print(f"version={version}\nbase={base}", file=stream)
