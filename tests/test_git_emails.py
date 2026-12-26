"""Exercise the installed privacy hooks in disposable repositories."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

CHECK = Path(__file__).resolve().parents[1] / "tools/check_git_emails.py"


@pytest.mark.parametrize("role", ["AUTHOR", "COMMITTER"])
def test_git_email_hooks(tmp_path: Path, role: str) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")

    def run(*args: str, blocked: bool = False) -> None:
        result = subprocess.run(
            args, check=False, cwd=tmp_path, env=env, capture_output=True, text=True
        )
        if blocked:
            assert result.returncode != 0
            assert f"for the {role.lower()}" in result.stderr
            assert "private@example.org" not in result.stderr
        else:
            assert result.returncode == 0, result.stderr

    run("git", "init", "-b", "main")
    run("git", "init", "--bare", "remote.git")
    run("git", "remote", "add", "origin", "remote.git")
    run("git", "config", "user.name", "Example")
    run("git", "config", "user.email", "123+tester@users.noreply.github.com")
    commit = ("git", "commit", "--allow-empty", "-m", "test")
    # A previous release can contain legacy identities.
    key = f"GIT_{role}_EMAIL"
    env[key] = "private@example.org"
    run(*commit)
    run("git", "push", "origin", "main")
    run(sys.executable, str(CHECK), "--install")
    run(*commit, blocked=True)
    del env[key]
    run(*commit)
    run("git", "push", "origin", "HEAD:refs/heads/topic")
    # Simulate importing a commit created outside the hooks.
    env[key] = "private@example.org"
    run("git", "-c", "core.hooksPath=empty-hooks", *commit[1:])
    del env[key]
    run(*commit)
    run("git", "push", "origin", "HEAD:refs/heads/topic", blocked=True)
    run("git", "push", "origin", "HEAD:refs/heads/new", blocked=True)
    run(sys.executable, str(CHECK), "origin/main", "HEAD", blocked=True)
    run("git", "push", "origin", "--delete", "topic")
