"""Verify the public API reference, including its relative Pages links."""

import inspect
import subprocess
import sys
from html.parser import HTMLParser
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

import reportl


def test_public_exports() -> None:
    assert set(reportl.__all__) == {
        name
        for name, obj in vars(reportl).items()
        if not name.startswith("_") and not inspect.ismodule(obj)
    }


class Page(HTMLParser):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.links: list[str] = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if value and name == "id":
                self.ids.add(value)
            if value and name == "href":
                self.links.append(value)


@pytest.mark.skipif(find_spec("pdoc") is None, reason="requires uv --group docs")
def test_api_site(tmp_path: Path) -> None:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pdoc",
            "--docformat",
            "google",
            "--no-show-source",
            "--output-directory",
            str(tmp_path),
            "reportl",
            "reportl.sample",
        ],
        check=True,
    )
    assert "url=./reportl.html" in (tmp_path / "index.html").read_text(encoding="utf-8")
    assert (tmp_path / "search.js").stat().st_size
    pages = {path: Page(path) for path in tmp_path.rglob("*.html")}
    api = pages[tmp_path / "reportl.html"]
    assert set(reportl.__all__) <= api.ids
    for name in reportl.__all__:
        cls = getattr(reportl, name)
        if inspect.isclass(cls):
            for method, obj in vars(cls).items():
                if method.startswith("_"):
                    continue
                if inspect.isfunction(obj) or isinstance(
                    obj, (property, classmethod, staticmethod)
                ):
                    assert f"{name}.{method}" in api.ids
    assert {"create_test_report", "create_operations_brief", "main"} <= pages[
        tmp_path / "reportl" / "sample.html"
    ].ids

    for source, page in pages.items():
        for link in page.links:
            target = urlsplit(link)
            if target.scheme or target.netloc:
                continue
            path = (
                (source.parent / unquote(target.path)).resolve()
                if target.path
                else source
            )
            assert path in pages, (source.name, link)
            if target.fragment:
                assert unquote(target.fragment) in pages[path].ids, (source.name, link)
