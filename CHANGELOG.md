# Release notes

## Unreleased

Chart dependencies have moved from the core wheel to the optional
`reportl-typst-packages` companion wheel. With a core-only installation,
the first built-in chart render can contact the Typst registry. Typst
reuses packages from its cache on subsequent runs. Existing chart calls
still work, and reports without charts need only the core.

**Before upgrading a disconnected installation that renders charts,
prepare a wheelhouse for the target release.** Download `reportl[offline]`
and its dependencies using the same OS, CPU architecture, and Python version
as the target. Transfer the wheelhouse and install the extra with
`--no-index`. Follow the
[disconnected installation commands](docs/installation.md#install-on-a-disconnected-machine).

The default `PackageMode.AUTO` uses the bundle when it is installed.
Pass `package_mode=PackageMode.OFFLINE` to either reporter to require it
and catch missing or damaged installations before chart compilation.
After upgrading, run the
[offline sample](docs/installation.md#verify-the-installation-with-the-sample)
while disconnected and confirm that all four chart types render.

<!-- version list -->
