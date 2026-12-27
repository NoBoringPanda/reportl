"""Streaming must release inputs, preserve source and publish only complete reports."""

import gc
import weakref
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest
import typst
from pypdf import PdfReader

from reportl import (
    Chart,
    PackageMode,
    Prelude,
    Reporter,
    TestReporter,
    Verdict,
    _reporter,
    _stream,
    plain_text,
)
from reportl._chart import ChartOptions


class Fragments:
    def iter_content(self) -> Iterator[str]:
        yield "*hello"
        yield " world*"


class Both(Fragments):
    def get_content_string(self) -> str:
        raise AssertionError("stream should use fragments")


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_stream_lifetime(tmp_path: Path, reporter: type[Reporter]) -> None:
    path = tmp_path / "run.pdf"
    previous = tmp_path / "run.pdf.typ"
    previous.write_bytes(b"old")
    with reporter(path, streaming=True) as report:
        report.add_heading(iter(["Meas", "urements"]))
        report.add_text(["", "a", "", "é" * 100000])
        report.add_text(iter(["", ""]))
        frame = pd.DataFrame({"n": [1]})
        ref = weakref.ref(frame)
        report.add_table(frame)
        frame.iloc[0, 0] = 2
        del frame
        item = Both()
        previous_item = weakref.ref(item)
        report.add_custom_content(item)
        del item
        gc.collect()
        assert previous_item() is None and ref() is None
        assert report._contents == []
        assert previous.read_bytes() == b"old"
        assert any(
            p.stat().st_size >= 65536 for p in tmp_path.iterdir() if p != previous
        )
        result = report.create_report(compile_pdf=False)
        assert not path.exists()
        with pytest.raises(RuntimeError, match="closed"):
            report.add_text("too late")
        with pytest.raises(RuntimeError, match="closed"):
            report.create_report()
    assert result.source == previous
    assert list(tmp_path.iterdir()) == [previous]
    assert previous.read_text().endswith(
        "#heading(depth: 1, [Measurements])#par([a"
        + "é" * 100000
        + "])\n#table(columns: 1,table.header([n],),[1])*hello world*"
    )


@pytest.mark.parametrize("override", [None, Verdict.INCONCLUSIVE])
@pytest.mark.parametrize("count", [0, 10, 2500])
def test_test_report_equivalence(
    tmp_path: Path, override: Verdict | None, count: int
) -> None:
    def build(streaming: bool) -> bytes:
        with TestReporter(
            tmp_path / "test.pdf",
            title="Ω",
            author='a"b',
            final_verdict=override,
            streaming=streaming,
            prelude=Prelude("#let x = 1\n"),
        ) as report:
            for i in range(count):
                report.add_verdict(list(Verdict)[i % 5], iter(["a", "b"]))
            report.add_error(["one", " diagnostic"])
            report.add_warning("warning")
            report.add_trace("trace")
            report.add_info("info")
            return report.create_report(compile_pdf=False).source.read_bytes()

    assert build(True) == build(False)


def test_one_pass_content(tmp_path: Path) -> None:
    class Rows:
        started = False

        def __iter__(self) -> Iterator[tuple[int, str]]:
            assert not self.started
            self.started = True
            yield (9007199254740993, "a")
            yield (1, "b")

    with Reporter(
        tmp_path / "report.pdf",
        streaming=True,
        prelude=Fragments(),
        document_factory=Fragments,
    ) as report:
        rows = Rows()
        report.add_table_rows(columns=["n", "v"], rows=rows)
        assert rows.started
        report.add_table_rows(["empty"], iter([]))
        report.add_figure(Fragments(), caption=iter(["raw", " text"]))
        report.add_text([plain_text('#"'), plain_text("\\")])
        source = report.create_report(compile_pdf=False).source.read_text()
    assert source == (
        "*hello world**hello world*#table(columns: 2,table.header([n],[v],),[9007199254740993],[a],[1],[b])"
        "#table(columns: 1,table.header([empty],))"
        "#figure([\n*hello world*], caption: [raw text])\n"
        + "#par(["
        + plain_text('#"')
        + plain_text("\\")
        + "])\n"
    )


def test_abandon_and_constructor_failure(tmp_path: Path) -> None:
    with Reporter(tmp_path / "x.pdf", streaming=True) as report:
        report.add_text("abandoned")
    report.close()
    with pytest.raises(RuntimeError):
        report.create_report()
    with pytest.raises(ValueError):
        Reporter(tmp_path / "x.pdf", streaming=True, bookmark_depth=-1)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("columns,row", [([], []), (["a"], []), (["a"], [1, 2])])
def test_row_validation(tmp_path: Path, columns: list[str], row: list[int]) -> None:
    report = Reporter(tmp_path / "x.pdf", streaming=True)
    with pytest.raises(ValueError):
        report.add_table_rows(columns, [row])
    assert not list(tmp_path.iterdir())


def test_generator_failure(tmp_path: Path) -> None:
    def broken() -> Iterator[str]:
        yield "a" * 200000
        raise LookupError("incomplete")

    path = tmp_path / "x.pdf.typ"
    path.write_bytes(b"old")
    report = Reporter(tmp_path / "x.pdf", streaming=True)
    with pytest.raises(LookupError):
        report.add_text(broken())
    with pytest.raises(RuntimeError):
        report.create_report()
    assert list(tmp_path.iterdir()) == [path]
    assert path.read_bytes() == b"old"


@pytest.mark.parametrize("failure", ["write", "copy", "replace"])
def test_io_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    target = tmp_path / "x.pdf.typ"
    target.write_bytes(b"old")
    report = TestReporter(tmp_path / "x.pdf", streaming=True)
    fail = Mock(side_effect=OSError("full"))
    with pytest.raises(OSError, match="full"):
        if failure == "write":
            assert report._stream
            monkeypatch.setattr(report._stream.file, "write", fail)
            report.add_text("text")
        if failure == "copy":
            monkeypatch.setattr(_stream, "copyfileobj", fail)
        if failure == "replace":
            monkeypatch.setattr(_reporter.Report, "_publish", fail)
        report.create_report()
    assert list(tmp_path.iterdir()) == [target]
    assert target.read_bytes() == b"old"


def test_repeated_default_and_long_name(tmp_path: Path) -> None:
    path = tmp_path / ("z" * 250 + ".pdf")
    normal = Reporter(path)
    normal.add_table_rows(["a"], ((i,) for i in range(3)))
    normal.add_text(iter(["A", "B"]))
    result = normal.create_report(compile_pdf=False)
    expected = result.source.read_bytes()
    assert normal.create_report(compile_pdf=False).source.read_bytes() == expected
    with Reporter(path, streaming=True) as streaming:
        streaming.add_table(pd.DataFrame({"a": range(3)}))
        streaming.add_text("AB")
        actual = streaming.create_report(compile_pdf=False)
    assert result.source == actual.source
    assert actual.source.read_bytes() == expected


def test_compile_from_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "section.typ").write_text("included")
    compiler = Mock(wraps=typst.compile)
    monkeypatch.setattr(typst, "compile", compiler)
    with Reporter(tmp_path / "x.pdf", streaming=True) as report:
        report.add_text('#include "section.typ"')
        result = report.create_report()
    assert compiler.call_args.kwargs["input"] == result.source
    assert result.output.read_bytes().startswith(b"%PDF-")
    with Reporter(tmp_path / "y.pdf", streaming=True) as report:
        report.add_text("#undefinedFunction()")
        with pytest.raises(typst.TypstError) as caught:
            report.create_report()
        assert "y.pdf.typ" in str(caught.value)
        assert "undefinedFunction" in (tmp_path / "y.pdf.typ").read_text()
        with pytest.raises(RuntimeError):
            report.create_report()


@pytest.mark.parametrize("limit", [None, 4, 5, 12, 100000])
def test_chart_parity(
    tmp_path: Path, limit: int | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    resolve = Mock(return_value=None)
    monkeypatch.setattr(_reporter, "resolve_packages", resolve)

    def build(streaming: bool) -> bytes:
        with Reporter(
            tmp_path / "charts.pdf",
            streaming=streaming,
            package_mode=PackageMode.ONLINE,
        ) as report:
            assert not resolve.called
            options: ChartOptions = {"yerr": range(9001)}
            if limit is not None:
                options["max_points"] = limit
            report.add_line_chart(
                range(9001),
                (i % 37 for i in range(9001)),
                **options,
            )
            report.add_bar_chart(iter([9, 0.1, 1, 1, 0.2]), range(5), xscale="log")
            df = pd.DataFrame(
                {"x": [1, 2], "name": ["A", "B"], "A": [1, 3], "B": [3, 4]}
            )
            report.add_bar_chart("name", ["A", "B"], data=df)
            report.add_scatter_chart("x", ["A", "B"], data=df, yerr=iter([0.3, 0.2]))
            report.add_area_chart(range(3), range(3))
            chart = Chart(streaming=streaming, yscale="log", max_points=limit)
            chart.axhline(1)
            chart.fill_between(range(3), [5, 6, 7], iter([3, 3, 3]))
            chart.plot(range(6), [1, 2, 2, 2, 2, 3], yerr=[0.1] * 6)
            report.add_chart(chart)
            report.add_chart(_prebuilt())
            source = report.create_report(compile_pdf=False).source.read_bytes()
            resolve.assert_called_once_with(PackageMode.ONLINE)
            resolve.reset_mock()
            return source

    assert build(True) == build(False)


def _prebuilt() -> Chart:
    chart = Chart()
    chart.bar([1, 1.01, 2], [1, 2, 3])
    return chart


def test_chart_failure_and_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import tempfile

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    report = Reporter(tmp_path / "chart.pdf", streaming=True)
    with pytest.raises(ValueError, match="unique"):
        report.add_bar_chart(iter(["a", "a"]), range(2))
    assert not list(tmp_path.iterdir())


def test_generator_cannot_publish_half_a_component(tmp_path: Path) -> None:
    report = Reporter(tmp_path / "partial.pdf", streaming=True)

    def interrupted() -> Iterator[str]:
        yield "partial"
        report.create_report(compile_pdf=False)

    with pytest.raises(RuntimeError, match="incomplete"):
        report.add_text(interrupted())
    assert not list(tmp_path.iterdir())


def test_disk_failure_releases_chart_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import tempfile

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    report = Reporter(
        tmp_path / "failed.pdf", streaming=True, package_mode=PackageMode.ONLINE
    )
    assert report._stream
    monkeypatch.setattr(report._stream.file, "write", Mock(side_effect=OSError("full")))
    with pytest.raises(OSError, match="full") as error:
        report.add_line_chart(range(10), range(10))
    assert error.value.__traceback__ is not None
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_no_document_readback(
    tmp_path: Path, reporter: type[Reporter], monkeypatch: pytest.MonkeyPatch
) -> None:
    report = reporter(tmp_path / "large.pdf", streaming=True)
    monkeypatch.setattr(_reporter, "_encode_content", Mock(side_effect=AssertionError))
    monkeypatch.setattr(Path, "read_bytes", Mock(side_effect=AssertionError))
    report.add_text("x" * 4096 for _ in range(300))
    assert report.create_report(compile_pdf=False).source.stat().st_size > 1_000_000


def test_table_releases_cells_before_next_batch(tmp_path: Path) -> None:
    class Cell:
        def __str__(self) -> str:
            return "1"

    def rows() -> Iterator[tuple[Cell]]:
        item = Cell()
        check = weakref.ref(item)
        yield (item,)
        del item
        yield (Cell(),)
        gc.collect()
        assert check() is None

    with Reporter(tmp_path / "rows.pdf", streaming=True) as report:
        report.add_table_rows(["n"], rows())
        report.create_report(compile_pdf=False)


def test_late_chart_validation(tmp_path: Path) -> None:
    for x, y in [([], []), ([1], [float("inf")]), ([1], [1, 2])]:
        report = Reporter(tmp_path / "x.pdf", streaming=True)
        with pytest.raises(ValueError):
            report.add_line_chart(iter(x), iter(y))
        assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("streaming", [False, True])
def test_table_paginated_body(tmp_path: Path, streaming: bool) -> None:
    labels = [f"Row{i:02}" for i in range(1, 26)]
    with Reporter(
        tmp_path / "rows.pdf",
        streaming=streaming,
        prelude=Prelude("#set page(width: 200pt, height: 165pt, margin: 10pt)\n"),
    ) as report:
        if streaming:
            report.add_table_rows(["Sample"], ((label,) for label in labels))
        else:
            report.add_table(pd.DataFrame({"Sample": labels}))
        result = report.create_report()
    pages = [page.extract_text().split() for page in PdfReader(result.output).pages]
    assert len(pages) > 1
    assert all(page[0] == "Sample" for page in pages)
    assert [row for page in pages for row in page[1:]] == labels


@pytest.mark.parametrize("coordinates", [[3, 1, 2], ["C", "A", "B"]])
def test_shared_bar_iterator(coordinates: list[int] | list[str]) -> None:
    expected = Chart()
    actual = Chart(streaming=True)
    shared = iter(coordinates)
    for values in ([10, 20, 30], [40, 50, 60]):
        expected.bar(coordinates, values)
        actual.bar(shared, iter(values))
    assert actual.get_content_string() == expected.get_content_string()


@pytest.mark.parametrize("streaming", [True, False])
def test_mixed_bar_coordinates_rejected(streaming: bool) -> None:
    chart = Chart(streaming=streaming)
    chart.bar(["A", "B"], [5, 6])
    with pytest.raises(ValueError, match="Cannot mix"):
        chart.bar([1, 2], [5, 6])
        chart.get_content_string()


def test_shared_coordinates_between_plots_and_bars() -> None:
    values = iter([3, 1, 2])
    chart = Chart(streaming=True)
    chart.plot(values, [1, 2, 3])
    chart.bar(values, [4, 5, 6])
    assert chart.get_content_string().count("(3.0,1.0,2.0,)") == 2
