import shutil
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import typst

from packages.prepare import PREVIEW_CACHE
from reportl import (
    Chart,
    LineStyle,
    Marker,
    PackageMode,
    Prelude,
    Reporter,
    TestReporter,
)


@pytest.fixture
def bundle():
    pytest.importorskip(
        "reportl_typst_packages", reason="requires prepared offline extra"
    )


@pytest.mark.usefixtures("bundle")
@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_offline_charts(tmp_path: Path, reporter, monkeypatch):
    cache = tmp_path / "empty-cache"
    cache.mkdir()
    compile_pdf = typst.compile

    def compile_offline(**kwargs):
        packages = kwargs["package_path"] / "reportl"
        for package in ("lilaq", "tiptoe", "zero", "elembic"):
            assert list((packages / package).glob("*/typst.toml"))
        return compile_pdf(**kwargs, package_cache_path=cache)

    monkeypatch.setattr(typst, "compile", compile_offline)
    report = reporter(tmp_path / "plots.pdf")
    frame = pd.DataFrame({"time": [0, 1, 3], "A": [1, 4, 3], "B": [2, 5, 4]})
    report.add_line_chart(
        data=frame,
        x="time",
        y=["A", "B"],
        title='test "a" #bad()',
        xlabel="s",
        ylabel="°C",
        caption="qa@example.com",
        linestyle="--",
        marker="o",
    )
    report.add_bar_chart(
        data=frame.assign(group=["A", "B", "C"]), x="group", y=["A", "B"]
    )
    report.add_scatter_chart([1, 2, 4], [1, 2, 3], marker=Marker.STAR, xscale="log")
    report.add_area_chart([1, 2, 4], [1, 2, 3], color="#accdee")
    chart = Chart(yscale="log", caption="Limits")
    chart.fill_between([1, 2], [4, 4], [2, 2], label="Band")
    chart.add_line(
        [1, 2], [2, 3], yerr=[0.1, 0.2], label="Data", linestyle=LineStyle.DASH_DOT
    )
    chart.scatter([1, 2], [3, 4], marker="d")
    chart.axhline(2.5, label="Target", linestyle=":")
    report.add_chart(chart)
    assert report.create_report().output.read_bytes().startswith(b"%PDF-")
    assert not list(cache.rglob("typst.toml"))
    text = (tmp_path / "plots.pdf.typ").read_text(encoding="utf-8")
    assert 'label: "A"' in text and 'label: "B"' in text
    assert 'caption: "qa@example.com"' in text
    assert "offset: -0.2" in text and "offset: 0.2" in text
    assert "y2: (2.0,2.0,)" in text


@pytest.mark.usefixtures("bundle")
def test_chart_package_modes_render_identically(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if not (PREVIEW_CACHE / "preview").is_dir():
        pytest.fail("Run python packages/prepare.py to prepare the preview cache")
    online_cache = tmp_path / "online-cache"
    shutil.copytree(PREVIEW_CACHE, online_cache)
    offline_cache = tmp_path / "offline-cache"
    offline_cache.mkdir()
    # A missing cache entry should fail without reaching the registry.
    for key in ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "NO_PROXY"):
        value = "" if key == "NO_PROXY" else "http://127.0.0.1:1"
        monkeypatch.setenv(key, value)
        monkeypatch.setenv(key.lower(), value)
    compile_typst = typst.compile

    def render(mode: PackageMode, cache: Path) -> bytes:
        directory = tmp_path / mode.value
        directory.mkdir()
        report = Reporter(
            directory / "charts.pdf",
            package_mode=mode,
            prelude=Prelude("#set page(height: auto)"),
        )
        report.add_line_chart([1, 2, 3], [3, 5, 4], caption="Line")
        report.add_scatter_chart([1, 2, 3], [3, 5, 4], caption="Scatter")
        report.add_bar_chart(["A", "B", "C"], [3, 5, 4], caption="Bars")
        report.add_area_chart([1, 2, 3], [3, 5, 4], caption="Area")

        with monkeypatch.context() as patch:

            def compile_with_cache(**kwargs: Any) -> None:
                assert ("package_path" in kwargs) == (mode is PackageMode.OFFLINE)
                compile_typst(
                    **kwargs, package_cache_path=cache, ignore_system_fonts=True
                )
                kwargs["output"] = directory / "charts.png"
                compile_typst(
                    **kwargs,
                    package_cache_path=cache,
                    ignore_system_fonts=True,
                    format="png",
                )

            patch.setattr(typst, "compile", compile_with_cache)
            assert report.create_report().output.read_bytes().startswith(b"%PDF-")
        namespace = "preview" if mode is PackageMode.ONLINE else "reportl"
        assert f"@{namespace}/lilaq:" in (directory / "charts.pdf.typ").read_text(
            "utf-8"
        )
        return (directory / "charts.png").read_bytes()

    assert render(PackageMode.ONLINE, online_cache) == render(
        PackageMode.OFFLINE, offline_cache
    )
    assert not list(offline_cache.iterdir())


def test_downsampling_preserves_extrema_and_error_alignment():
    chart = Chart(max_points=4, legend=False)
    chart.plot(range(6), [2, 3, 7, -4, 1, 5], label="unused", yerr=range(6))
    source = chart.get_content_string()
    assert "(2.0,7.0,-4.0,5.0,)" in source
    assert "yerr: (0.0,2.0,3.0,5.0,)" in source
    assert "unused" not in source


@pytest.mark.parametrize("y", [[], [1], [1, float("nan")], [float("inf"), 2]])
def test_invalid_values(y):
    with pytest.raises(ValueError):
        Chart().plot([1, 2], y)


def test_invalid_styles_and_domains():
    with pytest.raises(ValueError, match="data series"):
        Chart().get_content_string()
    with pytest.raises(ValueError, match="negative"):
        Chart().scatter([1], [2], yerr=[-1])
    chart = Chart(yscale="log")
    chart.plot([1, 2], [0, 2])
    with pytest.raises(ValueError, match="positive"):
        chart.get_content_string()
    chart = Chart()
    chart.bar(["A", "B"], [1, 2])
    with pytest.raises(ValueError, match="categories"):
        chart.bar(["B", "A"], [1, 2])
    chart = Chart()
    chart.plot([1, 2], [3, 4], color="red); panic()")
    with pytest.raises(ValueError, match="color"):
        chart.get_content_string()


@pytest.mark.usefixtures("bundle")
@pytest.mark.parametrize("groups", [1, 2])
def test_log_bar_edges_stay_positive(tmp_path: Path, groups: int):
    report = Reporter(tmp_path / "log-bars.pdf")
    chart = Chart(xscale="log")
    for i in range(groups):
        chart.bar([1, 10], [1 + i, 2 + i])
    report.add_chart(chart)
    assert report.create_report().output.read_bytes().startswith(b"%PDF-")
    assert f"width: {1.6 / groups}" in chart.get_content_string()


@pytest.mark.usefixtures("bundle")
def test_shortcuts_render_error_bars(tmp_path: Path):
    report = Reporter(tmp_path / "errors.pdf")
    report.add_line_chart([1, 2], [3, 4], yerr=[0.1, 0.2])
    frame = pd.DataFrame({"x": [1, 2], "a": [2, 3], "b": [4, 5]})
    report.add_scatter_chart(data=frame, x="x", y=["a", "b"], yerr=iter([0.3, 0.4]))
    report.create_report()
    source = (tmp_path / "errors.pdf.typ").read_text(encoding="utf-8")
    assert source.count("yerr: (0.1,0.2,)") == 1
    assert source.count("yerr: (0.3,0.4,)") == 2


def test_reject_ignored_options(tmp_path: Path):
    report = Reporter(tmp_path / "invalid.pdf")
    typo: dict[str, Any] = {"colro": "red"}
    with pytest.raises(TypeError, match="colro"):
        report.add_line_chart([1], [2], **typo)
    with pytest.raises(TypeError, match="yerr"):
        report.add_bar_chart([1], [2], yerr=[0.2])
    with pytest.raises(TypeError, match="max_points"):
        report.add_area_chart([1], [2], max_points=5)


def test_default_chart_does_not_retain_every_coordinate_string():
    import tracemalloc

    if tracemalloc.is_tracing():
        pytest.skip("Requires an isolated tracemalloc peak")
    chart = Chart()
    for _ in range(4):
        chart.plot(range(10000), range(10000))
    tracemalloc.start()
    try:
        source = chart.get_content_string()
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    # Allow for the final string, collected blocks and interpreter overhead.
    assert peak < 5 * len(source)
