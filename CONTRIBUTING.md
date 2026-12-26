# Developing reportl

## Branch workflow

Do all development on a dedicated branch, including fixes, documentation
and configuration changes. Before editing, run `git branch --show-current`.
Switch to the existing branch for your task or create one from `main` with
`git switch -c <branch-name> main`. Commit on that branch and open a pull
request into `main`. Never commit directly to `main`.

## Keep personal emails out of Git

Use your GitHub noreply address for both author and committer. Copy it
from GitHub email settings. Run these commands once per checkout, replacing
the example address with yours.

```sh
git config --local user.email "12345+username@users.noreply.github.com"
python3 tools/check_git_emails.py --install
```

The local hooks require Python 3 on PATH. They check the effective Git
identities before committing and the actual commit metadata before pushing,
including rebased or imported commits. For a new branch, the hook queries
`main` at the actual push URL. For an existing branch it uses the branch's
current remote tip. If the destination has no baseline or Git cannot
verify it locally, the hook checks the full history reachable from the
pushed commit. The installer leaves existing custom hooks in place and
stops on a conflict. CI checks the commits added by each PR or main push.
Install the hooks before working because CI runs after publication.

## Fast-forward merges

Only fast-forward merges are allowed. Configure each clone with
`git config --local merge.ff only` and `git config --local pull.ff only`.

Fetch the latest `origin/main` before merging. If it is not an ancestor of
the PR head, rebase the task branch onto `origin/main`, update the PR and
rerun checks. Once the PR meets all review and CI requirements, update
`main` with `git merge --ff-only <PR-head-SHA>` and push normally. Never
force-push `main`. The resulting tip must match the reviewed commit exactly.
GitHub's squash and rebase buttons create new commit IDs.

## Local checks

Install uv and Git. Run `uv run tests` from the repository root for the full
suite. The local reportl-dev package provides this pytest shortcut only in
development environments. Use the following commands for all checks.

```sh
uv sync --locked
uv run --locked pre-commit install
uv run --locked pre-commit run --all-files
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked ty check
uv run --locked pytest --cov=reportl --cov-report=term-missing --cov-report=xml
uv build
uvx twine check --strict dist/*
```

Use `uv run ruff format .` to apply formatting. For intentional dependency
upgrades run `uv lock --upgrade`, review the diff and commit the lockfile.
Use `uv run --python 3.15 --locked pytest` to check the newest CI interpreter.

CI runs on pull requests, main pushes and
manual dispatch. Linux runs tests on Python 3.11 through 3.15. After checks
pass, CI builds once and tests the wheel on Linux, Windows and macOS.
With registry access blocked, each platform renders the operations brief
from the core wheel and the full acceptance sample from the offline extra.
Download distributions from a successful Actions run within 14 days.
The workflow does not publish to PyPI.

## PDF regression tests

The [visual checks](tests/test_visual.py) compile PDFs under pytest's
`tmp_path` with a fixed date and Typst's bundled fonts. PDFium rasterizes
the result at 72 dpi. The tests compare the page count, dimensions and
per-pixel RGB differences with [reviewed PNGs](tests/visual). They allow
minor anti-aliasing variation. The full suite includes the classic test
summary, the operations brief and every page of the offline acceptance sample.

After [preparing the chart packages](#preparing-chart-packages), run
`uv run --locked --extra offline pytest tests/test_visual.py`. Failures
report paths to the actual and amplified difference images. CI retains
these images for seven days. Inspect the PDF and the differences before
updating references for an intentional layout change.

```sh
uv run --locked --extra offline pytest tests/test_visual.py --update-visuals
uv run --locked --extra offline pytest tests/test_visual.py
```

Review the changed PNGs in Git. If an intentional change removes a page,
remove its obsolete reference as well. Keep generated PDFs out of Git.

## Python docstrings

Google style is the default for Python docstrings throughout reportl.
Document every new or changed customer-facing API in the same PR, including
public objects defined in underscore-prefixed modules. Write for someone
using `help()` from the public import path.

- Start with a one-line summary ending in a period. Use an action verb
  for functions and methods. Separate further details with a blank line.
- Use `Args:` for each caller-supplied argument in signature order, including
  keyword-only options. Omit `self` and `cls`. Explain meaningful defaults,
  constraints and units. Rely on annotations for types.
- Use `Returns:` for a meaningful result or `Yields:` for generated values.
  Omit a return section for methods that only return `None`. Use `Raises:`
  for exceptions callers can act on and explain when each occurs.
- Explain class purpose and public state in the class docstring using
  `Attributes:` where needed. Document constructor arguments on explicit
  `__init__` methods. Describe generated constructor fields on the class.
  Document properties at their definition and enum choices on the enum.
- Explain relevant side effects, path resolution and whether strings accept
  trusted Typst markup or literal data. Include a short public API example
  for non-obvious behavior. Omit irrelevant sections.

For example, the following docstring could describe `reportl.plain_text`.

```python
"""Encode literal text for a Typst markup field.

Apply once before combining user data with trusted markup.

Args:
    value: Text to display literally, including Typst punctuation.

Returns:
    A Typst expression that displays the original text.

Examples:
    >>> from reportl import plain_text
    >>> label = plain_text("#1")
"""
```

Run `uv run --locked ruff check .` for style checks and inspect the public
API with `help()` for completeness and accuracy.

## API reference

The site includes the public imports in `reportl.__all__` and the runnable
examples in `reportl.sample`. Keep the export list and examples current.
Build and preview it locally with the following commands.

```sh
uv run --locked --group docs pytest tests/test_docstrings.py tests/test_api_docs.py
uv run --locked --group docs pdoc --docformat google --no-show-source -o build/api reportl reportl.sample
uv run --locked python -m http.server 8000 --bind 127.0.0.1 --directory build/api
```

Open [the local site](http://127.0.0.1:8000/). The tests check exported
objects, public methods, example code and relative links. PR checks also
provide an `api-reference` artifact for 14 days. Extract the entire archive
to preserve navigation and search.

To host the reference, review the intended audience first. A Pages site
can be public even when its repository is private. Choose **GitHub Actions**
as the [Pages source](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
and restrict the `github-pages` environment to `main` with the desired
reviewers. Run **API documentation** on `main`. Leave **deploy** unchecked
to download a preview. Select **deploy** for a reviewed commit to publish
the site. Only the deployment job receives Pages and identity permissions.
The deployment environment links to the resulting site.

## Commit messages

Use Conventional Commits for every commit. Write a short imperative summary
in the form `type(scope): description`. The scope is optional.

- `feat(reports): add verdicts to test reports`
- `fix: preserve custom page settings`
- `docs: explain how to generate the sample PDF`

Use `feat` for new features and `fix` for bug fixes. Other types include
`docs`, `test`, `refactor`, `build`, `ci` and `chore`. For breaking changes,
add `!` before the colon and explain the migration in a `BREAKING CHANGE:`
footer.

## Preparing a release

A maintainer starts **Prepare release** from Actions on `main`. Leave
**prepare** unchecked for a read-only preview. The log records the selected
SHA, previous core tag and proposed version. No change ends the run without
creating a branch. Preparation opens a PR and stops before tagging or
publishing.

### Version policy

Python Semantic Release reads Conventional Commits since the latest
reachable core tag `vX.Y.Z`. Apply the highest bump once.

| Change | From 0.2.0 | From 1.2.0 |
| --- | --- | --- |
| `!` or `BREAKING CHANGE:` | 0.3.0 | 2.0.0 |
| `feat` | 0.3.0 | 1.3.0 |
| `fix` or `perf` | 0.2.1 | 1.2.1 |
| Only docs, tests, CI, chores, builds or internal refactoring | No bump | No bump |

Include a `BREAKING CHANGE:` paragraph with migration instructions even
when using `!`. A maintainer chooses when to move to 1.0. Keep handwritten
upgrade instructions under [Unreleased](CHANGELOG.md#unreleased), above
`<!-- version list -->`. Preparation moves them into the new section.
The offline companion has its own version. Follow [Preparing chart
packages](#preparing-chart-packages) when the bundle changes.

### First release

Before the first release, check Git tags, GitHub releases and the PyPI
listings for both packages. If a release already exists, identify its
source and reconcile the version history before continuing.

If nothing shipped, review `git log --reverse`, including older commit
subjects, and [the curated first notes](tools/first_release.md). Select
**first** for the untagged 0.2.0 milestone. The first PR explicitly sets
the version and refreshes the lock. Once the approved commit has been
fast-forwarded and tagged `v0.2.0`, leave **first** unchecked for all
subsequent runs.

### Local rehearsal

Use a fresh disposable clone with full history. From the repository root,
run the following commands after verifying the first release boundary.
Omit `--first` on both commands once a core tag exists.

```sh
work=$(mktemp -d)
git clone --branch main "$(git remote get-url origin)" "$work"
cd "$work"
git fetch origin --tags
uv run --locked --group release python tools/release.py --first
uv run --locked --group release python tools/release.py --first --prepare
git diff --cached
uv run --locked --group release pytest tests/test_release.py
```

The second invocation stages files on `release/X.Y.Z` without committing,
pushing or tagging. PSR runs on the disposable local main before the branch
switch. Review the diff, run [local checks](#local-checks) and build both
wheels in a clean dist directory. For the first milestone run
`uv run --locked python tools/check_release.py dist v0.2.0` and
`bash tools/check_install.sh`. Substitute the previewed tag for later runs.
Discard the disposable clone after review.

### Opening and recovering a release PR

Configure the Actions secret `RELEASE_PR_TOKEN` with a repository-scoped
fine-grained token with Contents and Pull requests read/write access.
Only the final step receives it so PR events can trigger CI. Protect main
against direct writes. After preview, select **prepare** with the same
inputs. Review the base SHA again, finalize the notes on the PR branch
and check that CI ran on the latest head.

Retry from the same base to reuse the open PR and preserve reviewer edits.
A push without a PR can be resumed if the parent and tree still match.
If main moved, save reviewer edits, close the stale PR, retire its branch
and regenerate from updated main. Reapply relevant edits and repeat CI
and review. Investigate unexpected tags, mismatched metadata or conflicting
branches before retrying. Never overwrite an existing tag. Follow the
[fast-forward procedure](#fast-forward-merges) only after approval and
passing CI on the exact commit. Tagging, GitHub releases and package
publication remain separate maintainer actions.

## Preparing chart packages

The default test run uses no registry and skips PDF tests that need the
optional chart bundle. To exercise those tests and build both wheels, run
the following from the repository root with Python 3.11 or newer.

```sh
uv sync --locked
uv run --locked python packages/prepare.py
uv run --locked --extra offline pytest
uv run --locked --extra offline reportl-sample --package-mode offline
uv build
uv build packages --wheel --out-dir dist
uvx twine check --strict dist/*
bash tools/check_install.sh
```

Preparation downloads the pinned archives from the Typst registry. Supply
`--archives DIR` to reuse local copies named as in
[dependencies.toml](packages/dependencies.toml). Each archive must match
its reviewed SHA-256 before extraction. A failed check stops preparation.
Keep the generated bundle out of Git. If AUTO or OFFLINE reports a damaged
development installation, rerun preparation and sync with `--extra offline`.
ONLINE uses Typst's normal cache even when the extra is installed.

Preparation also keeps the unmodified packages in `build/typst-preview-cache`.
The chart parity test uses that cache for ONLINE and starts OFFLINE with an
empty cache. It uses Typst to render all four built-in chart types and
compares PNG output so PDF timestamps do not affect the result. To rerun
just this test after preparation, use
`uv run --locked --extra offline pytest tests/test_charts.py -k render_identically`.

For upgrades, review archive contents, licenses, entry points and imports
before changing the manifest and hashes. Bump the companion version and
the matching core extra pin together, run `uv lock`, regenerate and commit
`src/reportl/_pins.py`, and repeat the checks above. Use a dist directory
with one version of each artifact. The install check needs registry access
for the initial cold render. It creates isolated environments outside the
checkout, blocks registry access via a rejecting proxy for subsequent
renders and saves comparison pages under build/comparison.

Publish the verified companion wheel before the corresponding core release.

## Rehearsing on TestPyPI

Use the **TestPyPI rehearsal** workflow on `main` after merging the release
PR. Enter the core version without a leading `v`. Select
**include_companion** for the first upload or a new companion version.
Each upload job receives only its own files. If the companion upload
fails, the core upload is blocked.
The test workflow has no production destination.

Register each distribution separately under the account's publishing
settings on each index. Use owner `NoBoringPanda` and repository `reportl`.

Pending projects cannot share the same repository, workflow and
environment on one index. Give each package its own environment.

| Index | Workflow filename | reportl-typst-packages | reportl |
| --- | --- | --- | --- |
| TestPyPI | `testpypi.yml` | `testpypi` | `testpypi-core` |
| PyPI | `pypi.yml` | `pypi` | `pypi-core` |

The production filename is reserved for a separate manual workflow.
Keep the environments restricted to `main`. Require maintainer approval
for production. TestPyPI and PyPI have separate accounts and permissions.
Before uploading, check both projects for an existing version. File names
cannot be reused. For later core releases with an unchanged companion,
reuse the verified companion on the index and upload only new artifacts.
