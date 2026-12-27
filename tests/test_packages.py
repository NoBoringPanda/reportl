import hashlib
import json
from importlib.machinery import ModuleSpec
from pathlib import Path
from unittest.mock import Mock

import pytest
import typst

from reportl import Chart, PackageMode, Reporter, TestReporter, _packages
from reportl._pins import BUNDLE_VERSION, LILAQ_VERSION


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    root = tmp_path / "bundle"
    root.mkdir()
    data = root / "example.typ"
    data.write_bytes(b"content")
    inventory = json.dumps(
        {data.name: hashlib.sha256(data.read_bytes()).hexdigest()}
    ).encode()
    (root / "inventory.json").write_bytes(inventory)
    monkeypatch.setattr(
        _packages, "INVENTORY_SHA256", hashlib.sha256(inventory).hexdigest()
    )
    spec = ModuleSpec(
        "reportl_typst_packages", None, origin=str(tmp_path / "__init__.py")
    )
    monkeypatch.setattr(_packages.util, "find_spec", lambda name: spec)
    monkeypatch.setattr(_packages.metadata, "version", lambda name: BUNDLE_VERSION)
    return root


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
@pytest.mark.parametrize("mode", list(PackageMode))
@pytest.mark.parametrize("installed", [False, True])
@pytest.mark.parametrize("compile_pdf", [False, True])
def test_modes(reporter, mode, installed, compile_pdf, bundle, monkeypatch, tmp_path):
    if not installed:
        monkeypatch.setattr(_packages.util, "find_spec", lambda name: None)
        monkeypatch.setattr(
            _packages.metadata,
            "version",
            Mock(side_effect=_packages.metadata.PackageNotFoundError),
        )
    compiler = Mock()
    monkeypatch.setattr(typst, "compile", compiler)
    report = reporter(tmp_path / "test.pdf", package_mode=mode)
    report.add_line_chart([1, 2], [3, 4])
    if not installed and mode is PackageMode.OFFLINE:
        with pytest.raises(RuntimeError, match=r'pip install "reportl\[offline\]"'):
            report.create_report(compile_pdf=compile_pdf)
        compiler.assert_not_called()
        return
    result = report.create_report(compile_pdf=compile_pdf)
    bundled = installed and mode is not PackageMode.ONLINE
    source = result.source.read_text(encoding="utf-8")
    namespace = "reportl" if bundled else "preview"
    assert f"@{namespace}/lilaq:{LILAQ_VERSION}" in source
    if not compile_pdf:
        compiler.assert_not_called()
        assert not result.output.exists()
    else:
        compiler.assert_called_once()
        options = compiler.call_args.kwargs
        if bundled:
            assert options["package_path"] == bundle
        else:
            assert "package_path" not in options


@pytest.mark.parametrize("mode", list(PackageMode))
@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_plain_report_never_resolves_packages(tmp_path, reporter, mode, monkeypatch):
    monkeypatch.setattr(_packages.util, "find_spec", Mock(side_effect=AssertionError))
    report = reporter(tmp_path / "plain.pdf", package_mode=mode)
    report.add_text("plain")
    assert report.create_report().output.read_bytes().startswith(b"%PDF-")


@pytest.mark.parametrize("damage", ["version", "missing", "checksum", "inventory"])
def test_invalid_bundle(bundle: Path, damage, monkeypatch):
    if damage == "version":
        monkeypatch.setattr(_packages.metadata, "version", lambda name: "0.0.0")
    elif damage == "missing":
        (bundle / "example.typ").unlink()
    elif damage == "checksum":
        (bundle / "example.typ").write_bytes(b"changed")
    else:
        (bundle / "inventory.json").write_bytes(b"{}")
    for mode in (PackageMode.AUTO, PackageMode.OFFLINE):
        with pytest.raises(RuntimeError, match="force-reinstall"):
            _packages.resolve_packages(mode)
    assert _packages.resolve_packages(PackageMode.ONLINE) is None


def test_no_online_retry(bundle, monkeypatch, tmp_path):
    compile_pdf = Mock(side_effect=RuntimeError("compile failed"))
    monkeypatch.setattr(typst, "compile", compile_pdf)
    report = Reporter(tmp_path / "report.pdf")
    report.add_line_chart([1, 2], [3, 4])
    with pytest.raises(RuntimeError, match="compile failed"):
        report.create_report()
    compile_pdf.assert_called_once()


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_invalid_mode(reporter):
    with pytest.raises(ValueError, match="PackageMode"):
        reporter(Path("report.pdf"), package_mode="bad")


def test_mixed_modes_share_directory(bundle, monkeypatch, tmp_path):
    online = Reporter(tmp_path / "online.pdf", package_mode=PackageMode.ONLINE)
    offline = Reporter(tmp_path / "offline.pdf", package_mode=PackageMode.OFFLINE)
    for report in (online, offline):
        report.add_line_chart([1, 2], [3, 4])

    def compile_pdf(*, input, output, **kwargs):
        if output == offline.report_file:
            # Interleave a second render before consuming the offline source.
            online.create_report()
            assert kwargs["package_path"] == bundle
            assert b"@reportl/lilaq:" in input
            assert b"@preview/" not in input
        else:
            assert b"@preview/lilaq:" in input

    monkeypatch.setattr(typst, "compile", compile_pdf)
    result = offline.create_report()
    assert b"@reportl/lilaq:" in result.source.read_bytes()
    assert b"@preview/lilaq:" in (tmp_path / "online.pdf.typ").read_bytes()


@pytest.mark.parametrize("mode", list(PackageMode))
def test_chart_override_without_arguments(mode, bundle, monkeypatch, tmp_path):
    class CustomChart(Chart):
        def get_content_string(self) -> str:
            return "// custom chart\n" + super().get_content_string()

    chart = CustomChart()
    chart.plot([1, 2], [3, 4])
    report = Reporter(tmp_path / "custom.pdf", package_mode=mode)
    report.add_chart(chart)
    compile_pdf = Mock()
    monkeypatch.setattr(typst, "compile", compile_pdf)
    report.create_report()
    source = compile_pdf.call_args.kwargs["input"]
    assert b"// custom chart" in source
    namespace = "preview" if mode is PackageMode.ONLINE else "reportl"
    assert f"@{namespace}/lilaq:".encode() in source
    assert "@preview/lilaq:" in chart.get_content_string()


@pytest.mark.parametrize("mode", list(PackageMode))
@pytest.mark.parametrize("streaming", [False, True])
def test_chart_prelude(mode, streaming, bundle, monkeypatch, tmp_path):
    chart = Chart(streaming=streaming)
    chart.plot(range(3), range(3))
    compiler = Mock()
    monkeypatch.setattr(typst, "compile", compiler)
    with TestReporter(
        tmp_path / "prelude.pdf", streaming=streaming, package_mode=mode, prelude=chart
    ) as report:
        result = report.create_report()
    namespace = "preview" if mode is PackageMode.ONLINE else "reportl"
    assert f"@{namespace}/lilaq:" in result.source.read_text(encoding="utf-8")
    assert compiler.call_args.kwargs.get("package_path") == (
        None if mode is PackageMode.ONLINE else bundle
    )


def test_streaming_chart_prelude_checks_invalid_bundle(bundle, tmp_path):
    (bundle / "inventory.json").write_bytes(b"{}")
    chart = Chart()
    chart.plot(range(3), range(3))
    with pytest.raises(RuntimeError, match="force-reinstall"):
        TestReporter(
            tmp_path / "bad.pdf",
            streaming=True,
            package_mode=PackageMode.OFFLINE,
            prelude=chart,
        )
    assert list(tmp_path.iterdir()) == [bundle]
