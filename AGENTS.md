# Working on reportl

Reportl turns Python content into Typst and PDF. Read docs/architecture.md
before changing rendering. The roadmap describes future work only.

- Before editing any files, check the current branch. Create or switch to
  a dedicated branch for the task, including documentation and configuration
  changes. Never develop or commit directly on `main`. Use a pull request
  to merge changes into `main`. Only fast-forward merges are allowed.
  If branches diverge, rebase the task branch onto the latest `main`
  and rerun checks before merging with `git merge --ff-only`.
- Use Python 3.11-compatible syntax and typed interfaces. Keep Reporter,
  Prelude and TestReporter imports and existing call signatures compatible.
- Use Google-style Python docstrings by default. Follow the
  [docstring standard](CONTRIBUTING.md#python-docstrings) for every new or
  changed public API, including objects re-exported from private modules.
  Update docstrings in the same change as behavior or signature changes.
  Check the public import with help() and run Ruff. Ruff alone misses
  some re-exported APIs.
- Use uv sync --locked. Edit pyproject.toml for dependency changes and
  regenerate uv.lock with uv. Never edit the lockfile manually.
- Use Conventional Commits for every commit. Follow the message format
  and breaking change guidance in CONTRIBUTING.md.
- Implement content through TypstContent in src/reportl/_reporter.py.
  Keep test-specific behavior in _testreport.py. Test emitted markup and
  compile representative PDFs in pytest tmp_path directories.
- Keep source templates under src/reportl/typst. Do not commit generated PDFs,
  output.typ or dist artifacts.
- For every new feature, update src/reportl/sample.py in the same change.
  Demonstrate the feature through the public API with self-contained sample
  data. Make the effect easy to identify in the PDF. For behavior with no
  visible output, exercise it in the script and explain what to check.
  Run `uv run reportl-sample` and inspect build/sample/test-report.pdf before handoff.
- Run the Ruff, ty, pytest and build commands in CONTRIBUTING.md before
  handoff. Report failures and untested platforms. Update examples and
  documentation when behavior changes.
