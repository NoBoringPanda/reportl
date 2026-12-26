# Publish to PyPI

Run **TestPyPI rehearsal** first. After verifying the installation, open
**Actions → Publish to PyPI → Run workflow** on `main`. Versions come from
the two `pyproject.toml` files. No release manifest needs updating.

| Selection | Files | Approval order |
| --- | --- | --- |
| `both` | Companion wheel, then core wheel and source archive | `pypi`, then `pypi-core` |
| `companion` | Offline package wheel only | `pypi` |
| `core` | Core wheel and source archive | `pypi-core` |

For each approval, review the filenames and SHA-256 values in the build
summary. The workflow compares fresh builds with TestPyPI and stops on
a mismatch or an existing target version. A failed companion upload blocks
the core. If the companion already shipped, choose `core` to verify its
published wheel and upload only the new core files.

Verify the installation before tagging or creating a GitHub release.
Neither action happens automatically.
