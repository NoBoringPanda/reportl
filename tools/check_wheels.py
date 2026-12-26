"""Run with isolated interpreters in a fresh directory outside the checkout."""

import os
import subprocess
import sys
import tarfile
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib import metadata, util
from pathlib import Path
from unittest.mock import patch

import typst

from reportl import PackageMode, Prelude, Reporter, TestReporter
from reportl.sample import create_operations_brief, create_test_report

kind = sys.argv[1]
dist = Path(sys.argv[2]).resolve()
cache = Path(kind + "-cache").resolve()
cache.mkdir()
compiler = typst.compile


def inspect_archives() -> None:
    (core,) = dist.glob("reportl-*.whl")
    (companion,) = dist.glob("reportl_typst_packages-*.whl")
    (source,) = dist.glob("reportl-*.tar.gz")
    assert "reportl-sample" in metadata.distribution("reportl").entry_points.names
    command = Path(sys.executable).parent / (
        "reportl-sample.exe" if os.name == "nt" else "reportl-sample"
    )
    subprocess.run(
        [command, "--report", "operations", "--output-dir", "cli"], check=True
    )
    assert Path("cli/operations.pdf").read_bytes().startswith(b"%PDF-")
    with zipfile.ZipFile(core) as wheel, tarfile.open(source) as sdist:
        assert not any(
            Path(item).parts[1] in {".codex", ".github", ".vscode", "AGENTS.md"}
            for item in sdist.getnames()
            if len(Path(item).parts) > 1
        )
        source_files = {name.partition("/")[2] for name in sdist.getnames()}
        assert "examples/templates/field-notes.typ" in source_files
        for prefix, files in (("", set(wheel.namelist())), ("src/", source_files)):
            for path in (
                "typst/components/pages.typ",
                "typst/components/test-report.typ",
                "typst/templates/lab.typ",
                "typst/templates/brief.typ",
                "py.typed",
            ):
                required = f"{prefix}reportl/{path}"
                assert required in files, f"Missing {required}"
            assert not any("/bundle/" in n or "/typst/packages/" in n for n in files)
    for artifact in (core, companion):
        with zipfile.ZipFile(artifact) as wheel:
            assert any(
                n.endswith(".dist-info/licenses/LICENSE.txt") for n in wheel.namelist()
            )
    with zipfile.ZipFile(companion) as wheel:
        assert "reportl_typst_packages/bundle/inventory.json" in wheel.namelist()
        for name in ("lilaq", "zero", "tiptoe", "elembic"):
            for part in ("/LICENSE", "/typst.toml", "/src/"):
                assert any(
                    f"/reportl/{name}/" in n and part in n for n in wheel.namelist()
                )


def render(mode: PackageMode, label: str) -> None:
    report = Reporter(
        Path(label + ".pdf"),
        prelude=Prelude("#set page(height: auto)"),
        package_mode=mode,
    )
    for add in (
        report.add_line_chart,
        report.add_scatter_chart,
        report.add_bar_chart,
        report.add_area_chart,
    ):
        add([1, 2, 3], [3, 5, 4])
    with patch.object(
        typst,
        "compile",
        side_effect=lambda **kw: compiler(**kw, package_cache_path=cache),
    ) as call:
        assert report.create_report().output.read_bytes().startswith(b"%PDF-")
        kwargs = dict(call.call_args.kwargs)
        assert ("package_path" in kwargs) == (kind == "offline")
        kwargs.pop("output")
        png = compiler(
            kwargs["input"],
            package_path=kwargs.get("package_path"),
            package_cache_path=cache,
            format="png",
        )
        assert isinstance(png, bytes)
        Path(label + ".png").write_bytes(png)


class RejectProxy(BaseHTTPRequestHandler):
    attempts = 0

    def do_CONNECT(self) -> None:
        RejectProxy.attempts += 1
        self.send_error(403)


def disconnected() -> None:
    if kind == "online":
        brief = create_operations_brief(Path("operations.pdf"))
        assert brief.output.read_bytes().startswith(b"%PDF-")
        assert "brief-accent" in brief.source.read_text(encoding="utf-8")
        render(PackageMode.ONLINE, "warm")
        assert Path("warm.png").read_bytes() == Path("cold.png").read_bytes()
        return
    sample = create_test_report(Path("sample.pdf"), package_mode=PackageMode.OFFLINE)
    assert sample.output.read_bytes().startswith(b"%PDF-")
    source = sample.source.read_text(encoding="utf-8")
    assert "@reportl/lilaq:" in source and "lab-rule" in source
    for asset in ("bench-logo.svg", "load-sweep.svg", "bench-layout.svg"):
        assert asset in source and Path(asset).is_file()
    render(PackageMode.OFFLINE, "offline")
    render(PackageMode.AUTO, "auto")
    assert Path("offline.png").read_bytes() == Path("cold.png").read_bytes()
    assert not list(cache.rglob("typst.toml"))
    from importlib import import_module

    module = import_module("reportl_typst_packages")
    assert module.__file__ is not None
    root = Path(module.__file__).parent / "bundle"
    assert root.is_relative_to(Path(sys.prefix))
    (manifest,) = root.glob("reportl/tiptoe/*/typst.toml")
    manifest.unlink()
    for mode in (PackageMode.AUTO, PackageMode.OFFLINE):
        try:
            render(mode, "damaged")
        except RuntimeError as error:
            assert 'pip install --force-reinstall "reportl[offline]"' in str(error)
        else:
            raise AssertionError("Accepted damaged bundle")
    try:
        compiler(Path("offline.pdf.typ"), package_path=root, package_cache_path=cache)
    except typst.TypstError as error:
        assert "tiptoe" in str(error)
    else:
        raise AssertionError("Resolved missing local import")


if kind == "online":
    inspect_archives()
    assert util.find_spec("reportl_typst_packages") is None
    TestReporter(Path("plain.pdf"), package_mode=PackageMode.OFFLINE).create_report()
    try:
        render(PackageMode.OFFLINE, "absent")
    except RuntimeError as error:
        assert 'pip install "reportl[offline]"' in str(error)
    else:
        raise AssertionError("Missing bundle accepted")
    render(PackageMode.AUTO, "cold")
    assert len(list(cache.rglob("typst.toml"))) >= 4

with HTTPServer(("127.0.0.1", 0), RejectProxy) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    proxy = f"http://127.0.0.1:{server.server_port}"
    for key in ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "NO_PROXY"):
        os.environ[key] = os.environ[key.lower()] = "" if key == "NO_PROXY" else proxy
    try:
        compiler(b'#import "@preview/lilaq:0.7.0"', package_cache_path=Path("probe"))
    except typst.TypstError:
        assert RejectProxy.attempts > 0
    else:
        raise AssertionError("Registry block ineffective")
    RejectProxy.attempts = 0
    disconnected()
    assert RejectProxy.attempts == 0
    server.shutdown()
