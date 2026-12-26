# Install reportl

Use Python 3.11 or newer. Run the commands in the environment where you
want to generate reports.

## Choose an installation

Install the core for reports without charts or to let Typst download chart
packages on demand.

```sh
python -m pip install reportl
```

Install the offline extra to include the pinned Typst packages for all
built-in charts.

```sh
python -m pip install "reportl[offline]"
```

Both reporters accept the keyword argument `package_mode`. The default,
`PackageMode.AUTO`, uses a valid installed bundle when available and
otherwise uses Typst's normal resolution. `PackageMode.ONLINE` uses Typst's
cache and fetches missing chart packages. `PackageMode.OFFLINE` requires
the bundle for built-in charts and fails before compilation if it is
missing or damaged. Reports without charts skip bundle validation.

The offline guarantee applies to built-in charts. Raw Typst, custom
components, and preludes can contain other imports. If the entire render
must be disconnected, run it with network access blocked.

## Install on a disconnected machine

On a connected machine with the same OS, CPU architecture, and Python
version as the target, download the core, its companion, and all Python
dependencies as wheels. Replace `<version>` with the reportl release you
intend to install. Use a fresh wheelhouse for that release.

```sh
python -m pip download --only-binary=:all: --dest wheelhouse "reportl[offline]==<version>"
```

Copy the entire wheelhouse directory to the disconnected machine. Install
or upgrade from that directory using the same release version.

```sh
python -m pip install --upgrade --no-index --find-links wheelhouse "reportl[offline]==<version>"
```

If reportl reports a damaged bundle, repeat the install command with
`--force-reinstall`. Keep the wheelhouse so you can repair the environment
while disconnected.

## Verify the installation with the sample

Run the sample through the installed Python package. It generates
`test-report.pdf` and `test-report.pdf.typ` in the selected directory.

```sh
python -m reportl.sample --package-mode offline --output-dir build/sample-offline
```

The report shows line and bar charts on the load sweep page, a scatter
chart on the run comparison page, and an area chart on the transient
response page. Check for the summary and linked contents on the cover,
then the logo and page count on each subsequent page. In
`test-report.pdf.typ`, the Lilaq import starts with
`@reportl/lilaq:`. Run this check after disconnecting to verify that the
built-in charts work without registry access.

To exercise Typst's normal resolution, run the same sample in online mode.

```sh
python -m reportl.sample --package-mode online --output-dir build/sample-online
```

The chart content should match. The online source imports Lilaq from
`@preview/lilaq:`, and Typst can reuse packages after the cache is warm.
Separate output directories keep both PDFs and both sources for comparison.

From a checkout, `uv run reportl-sample` uses auto mode and writes to
`build/sample`. For offline mode, follow the
[bundle preparation instructions](../CONTRIBUTING.md#preparing-chart-packages)
before running `uv run --locked --extra offline reportl-sample --package-mode offline`.

### Try the chart-free example

Run `python -m reportl.sample --report operations` with the core package
alone to generate `build/sample/operations.pdf`. Its lighting trial uses
three zones and two four-week periods. The one-page brief shows the
1,200 kWh reduction, meter readings and follow-up recommendation.
Use `--template lab` to compare the numbered style or `--typst-only`
to inspect the source. Both examples use fictional data.
