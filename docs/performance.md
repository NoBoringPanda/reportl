# Large reports

Run [the benchmark](../tools/benchmark.py) from a locked development checkout.

```sh
uv run --locked python tools/benchmark.py --sections 1000 --rows 8 --repeats 3 --compare-assembly
uv run --locked python tools/benchmark.py --sections 5000 --source-only --compare-assembly
```

Each section starts on a new page and has a heading, a paragraph, a
three-column DataFrame and one verdict. The workload needs no chart
downloads. Increase `--rows` to investigate long tables. A table can span
pages. The last trial's files remain under `build/benchmark`, or the
specified `--output-dir`.

## Measurements

The script prints medians as JSON. It uses a fresh reporter for each trial
in the same process, so later runs can benefit from caches.

- `build_seconds` covers the Python content and DataFrame construction.
- `source_seconds` covers summary calculation, UTF-8 assembly and atomic
  source replacement via `create_report(compile_pdf=False)`.
- `compile_seconds` covers Typst compiling the same bytes with the same
  root and PDF destination. Reading the source and checking the page count
  are outside the timer. `--source-only` skips this stage.
- `--compare-assembly` separately replays the chart-free components after
  summary calculation, comparing both byte streams with the saved source.
  It times each approach without tracing, then measures peak Python
  allocations during assembly with `tracemalloc` in a separate pass. These
  peaks exclude stored report content, native Typst memory and PDF parsing.

## Example results

Linux arm64, CPython 3.11.2, pandas 3.1.2 and typst 0.15.2. These are
three-run medians with eight rows per section. Hardware, fonts and the
mix of content can change the results.

| Sections | Build (ms) | Save (ms) | Compile (s) | Joined peak (MiB) | Buffered peak (MiB) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 4.6 | 2.6 | 0.107 | 0.21 | 0.10 |
| 500 | 22.3 | 10.9 | 0.551 | 1.00 | 0.45 |
| 1,000 | 42.7 | 21.0 | 1.122 | 1.96 | 0.94 |
| 5,000 | 227.8 | 105.1 | Skipped | 9.80 | 4.62 |

A separate single trial with `--sections 5000 --repeats 1` produced a
5,000-page, 60,590,226-byte PDF. Compilation took 6.28 seconds. The Linux
process peaked at 3.79 GiB resident memory (`resource.getrusage`), including
native compilation and PDF inspection. Allow for that cost when sizing a
worker. The small Python assembly figures describe only one phase.

## Design decisions

Compilation dominated elapsed time for the 1,000-page case. The reporter
now writes each component's UTF-8 bytes to a `BytesIO` buffer. This avoids
retaining all component strings and a second document-sized Unicode
string. The measured 1,000-section assembly time was about 20 ms with
either approach. Many tiny paragraphs can cost a little more CPU due to
per-component encoding. A single large table still builds its own string,
so buffering offers little savings there.

The ordered component list still supports editing a DataFrame before a
render, recounting verdicts and rendering again. The final bytes are
required for the current compiler interface and saved source diagnostics.
Writing directly to a temporary file could reduce source-only memory
further. Compiling from that file would require checking include roots,
diagnostic paths and isolation during concurrent writes. For dense line
plots, reduce points with `max_points` when retaining every sample is
unnecessary. Benchmark actual images and chart workloads separately.
