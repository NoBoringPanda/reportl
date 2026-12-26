#!/usr/bin/env python3
"""Check raw author and committer addresses before committing or sharing history."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path


def _git(*args: str) -> str:
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args], encoding="utf-8", errors="replace"
    ).strip()


def _check(label: str, author: str, committer: str) -> bool:
    valid = True
    for role, address in (("author", author), ("committer", committer)):
        if not re.fullmatch(
            r"[^@\s<>]+@users\.noreply\.github\.com|noreply@github\.com",
            address,
            re.IGNORECASE | re.ASCII,
        ):
            print(
                f"{label}: use a GitHub noreply address for the {role}.",
                file=sys.stderr,
            )
            valid = False
    return valid


def _identity(role: str) -> str:
    ident = _git("var", f"GIT_{role}_IDENT")
    return ident.rpartition("<")[2].partition(">")[0]


def _history(head: str, base: str | None) -> bool:
    revisions = [head]
    if base:
        revisions.append("^" + base)
    log = _git("log", "--format=%H%x00%ae%x00%ce", *revisions, "--")
    valid = True
    for line in log.splitlines():
        commit, author, committer = line.split("\0")
        if not _check(commit[:12], author, committer):
            valid = False
    return valid


def _push() -> bool:
    valid = True
    for line in sys.stdin:
        _, head, _, base = line.split()
        if not head.strip("0"):  # Ref deletion
            continue
        if not base.strip("0"):
            # A new branch has no remote tip. Exclude published main history.
            base = _git("branch", "-r", "--list", "origin/main", "--format=%(refname)")
        if not _history(head, base):
            valid = False
    return valid


def _install() -> None:
    if _git("rev-parse", "--is-bare-repository") != "false":
        raise SystemExit("Install in a working checkout.")
    hooks = Path(_git("rev-parse", "--git-path", "hooks"))
    if (
        hooks.resolve()
        != Path(_git("rev-parse", "--git-common-dir")).resolve() / "hooks"
    ):
        raise SystemExit("Custom hooks directory configured. Install hooks manually.")
    hooks.mkdir(exist_ok=True)
    source = Path(__file__).read_bytes()
    for name in ("prepare-commit-msg", "pre-push"):
        target = hooks / name
        if target.exists() and target.read_bytes() == source:
            continue
        with target.open("xb") as stream:
            stream.write(source)
        target.chmod(0o755)


def _main() -> bool:
    hook = Path(__file__).name
    if hook == "prepare-commit-msg":
        return _check("Commit", _identity("AUTHOR"), _identity("COMMITTER"))
    if hook == "pre-push":
        return _push()
    if sys.argv[1:] == ["--install"]:
        _install()
        return True
    if len(sys.argv) == 3:
        base, head = sys.argv[1:]
        return _history(head, base if base.strip("0") else None)
    raise SystemExit("Usage: check_git_emails.py --install | BASE HEAD")


if __name__ == "__main__":
    sys.exit(0 if _main() else 1)
