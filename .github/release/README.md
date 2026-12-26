# Promote a tested distribution

Use **Actions → Publish one package to PyPI** on `main`. Each run publishes
one distribution after review. Enter the package version without a leading
`v`. The two version numbers can differ.

1. For a new offline bundle, choose `reportl-typst-packages`. Check the
   wheel name and SHA-256 in the verification summary against the successful
   TestPyPI run. Only then approve the `pypi` deployment.
2. Check the companion on PyPI. For a core release, start a separate run
   for `reportl`. Verify the wheel and source archive before approving
   `pypi-core`. The core requires the pinned companion wheel on PyPI.
3. Verify installation before tagging or creating a GitHub release. This
   workflow does neither. If a partial upload fails, inspect the index
   before retrying. Existing versions are blocked.

For each rehearsal, update `rehearsal.json` in a reviewed PR. Record the
successful TestPyPI run ID, its full source commit and SHA-256 values from
its verified artifacts. Check those hashes against TestPyPI. Retain the
published companion hash when only the core changes. Changes outside
`.github/` after the rehearsal require a new rehearsal. The production
workflow downloads the exact files from TestPyPI, so it remains usable
after the GitHub rehearsal artifacts expire.
