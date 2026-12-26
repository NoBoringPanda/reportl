"""Rehearse release preparation with real PSR and local Git repositories."""

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from tools import release

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(
    not shutil.which("semantic-release"), reason="requires uv --group release"
)


def git(*args: str) -> str:
    return release.run("git", *args)


def commit(message: str) -> None:
    git("add", ".")
    git("commit", "--allow-empty", "-qm", message)
    git("update-ref", "refs/remotes/origin/main", "HEAD")


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    for name in (
        "pyproject.toml",
        "uv.lock",
        ".gitignore",
        "packages/pyproject.toml",
        "src/reportl/_pins.py",
        "tools/first_release.md",
    ):
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / path, path)
    for directory in ("tools/reportl-dev", "tools/release_templates"):
        shutil.copytree(ROOT / directory, directory)
    project = release.PROJECT.read_text()
    actual = tomllib.loads(project)["project"]["version"]
    release.PROJECT.write_text(
        project.replace(f'version = "{actual}"', 'version = "0.1.0"', 1)
    )
    release.run("uv", "lock")
    release.NOTES.write_text(
        "# Release notes\n\n## Unreleased\n\n"
        "[Offline](docs/installation.md#install-on-a-disconnected-machine)\n\n"
        f"{release.MARKER}\n"
    )
    git("init", "-q", "-b", "main")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.org")
    git("remote", "add", "origin", "https://github.com/example/reportl.git")
    commit("Initial commit")
    return work


def baseline(version: str) -> None:
    project = release.PROJECT
    project.write_text(
        project.read_text().replace('version = "0.1.0"', f'version = "{version}"', 1)
    )
    release.run("uv", "lock")
    commit("chore: establish baseline")
    git("tag", f"v{version}")


@pytest.mark.parametrize(
    ("messages", "expected"),
    [
        (["fix: repair"], "0.2.1"),
        (["perf: speed up"], "0.2.1"),
        (["feat: add"], "0.3.0"),
        (["fix!: remove"], "0.3.0"),
        (["fix: remove\n\nBREAKING CHANGE: Switch methods."], "0.3.0"),
        (
            [
                f"{kind}: housekeeping"
                for kind in ("docs", "test", "ci", "chore", "build", "refactor")
            ],
            "0.2.0",
        ),
    ],
)
def test_preview(repo: Path, messages: list[str], expected: str) -> None:
    baseline("0.2.0")
    for message in messages:
        commit(message)
    assert release.preview(False)[2] == expected
    assert not git("status", "--porcelain")
    if "!" in messages[0]:
        with pytest.raises(SystemExit, match="migration footer"):
            release.prepare(False, "0.2.0", expected)


def test_prepare_outputs(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    baseline("0.2.0")
    output = repo.parent / "outputs"
    output.touch()
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    command = (sys.executable, str(ROOT / "tools/release.py"), "--prepare")
    commit("docs: explain configuration")
    assert "No release needed" in release.run(*command)
    assert output.read_text() == ""
    assert git("branch", "--show-current") == "main"
    assert not git("status", "--porcelain")

    commit("fix: repair configuration")
    base = git("rev-parse", "HEAD")
    release.run(*command)
    assert output.read_text() == f"version=0.2.1\nbase={base}\n"


def test_mixed_release(repo: Path) -> None:
    baseline("1.2.0")
    previous = "\n\n## v1.2.0\n\nPreviously reviewed.\n"
    release.NOTES.write_text(release.NOTES.read_text().rstrip() + previous)
    commit("feat: new feature")
    commit("fix: small repair")
    commit("perf: speed up")
    commit("fix!: remove one\n\nBREAKING CHANGE: Use A.")
    commit("fix: remove two\n\nBREAKING CHANGE: Use B.")
    base, current, version = release.preview(False)
    assert version == "2.0.0"
    release.prepare(False, current, version)
    notes = release.NOTES.read_text()
    for part in (
        "### Breaking Changes",
        "Use A.",
        "Use B.",
        "### Features",
        "### Bug Fixes",
        "### Performance Improvements",
        "docs/installation.md#install-on-a-disconnected-machine",
    ):
        assert notes.count(part) == 1
    assert notes.endswith(previous)
    assert git("tag") == "v1.2.0"
    assert git("rev-parse", "HEAD") == base
    assert git("branch", "--show-current") == "release/2.0.0"


@pytest.mark.parametrize("change", ["manifest", "inventory"])
def test_bundle_change_needs_version_bump(repo: Path, change: str) -> None:
    baseline("0.2.0")
    if change == "manifest":
        Path("packages/dependencies.toml").write_text("# new bundle")
    else:
        pins = Path("src/reportl/_pins.py")
        pins.write_text(
            pins.read_text().replace(release.inventory_digest("HEAD"), "a" * 64)
        )
    commit("fix: update bundle")
    with pytest.raises(SystemExit, match="Bump the changed companion"):
        release.preview(False)


def test_boundary(repo: Path) -> None:
    with pytest.raises(SystemExit, match="Verify release history"):
        release.preview(False)
    baseline("0.2.0")
    git("tag", "v0.3.0")
    with pytest.raises(SystemExit, match="Latest core tag"):
        release.preview(False)


def test_first_release_retry(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    remote = repo.parent / "remote.git"
    git("init", "--bare", str(remote))
    git("remote", "set-url", "origin", str(remote))
    git("push", "origin", "main")
    gh = repo.parent / "gh"
    gh.write_text("""#!/bin/sh
case "$1 $2" in
'auth setup-git') ;;
'pr list') if test -f ../prs; then cat ../prs; fi ;;
'pr create') printf 'example\\trelease/0.2.0\\turl\\n' >> ../prs ;;
*) exit 1 ;;
esac
""")
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", str(repo.parent) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("GITHUB_REPOSITORY", "example/reportl")
    script = str(ROOT / "tools/release_pr.sh")
    for attempt in range(2):
        if attempt:
            clone = repo.parent / "retry"
            git("clone", "-b", "main", str(remote), str(clone))
            monkeypatch.chdir(clone)
        base, current, version = release.preview(True)
        monkeypatch.setenv("BASE", base)
        monkeypatch.setenv("VERSION", version)
        release.prepare(True, current, version)
        assert release.NOTES.read_text().count("## v0.2.0") == 1
        assert not git("tag")
        release.run("bash", script)
        if not attempt:
            release.NOTES.write_text(release.NOTES.read_text() + "Review edit.\n")
            git("commit", "-am", "docs: review notes")
            git("push", "origin", "HEAD")
            reviewed = git("rev-parse", "HEAD")
    assert (repo.parent / "prs").read_text().count("url") == 1
    assert git("rev-parse", "origin/release/0.2.0") == reviewed
    assert git("rev-parse", "origin/main") == base
    git("switch", "main")
    git("restore", "--staged", "--worktree", ".")
    git("branch", "-D", "release/0.2.0")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.org")
    commit("docs: move main")
    git("push", "origin", "main")
    monkeypatch.setenv("BASE", git("rev-parse", "HEAD"))
    release.prepare(True, current, version)
    with pytest.raises(subprocess.CalledProcessError):
        release.run("bash", script)
