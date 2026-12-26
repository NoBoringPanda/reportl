"""Check the API visible through reportl, including private-module re-exports."""

import doctest
import inspect
import re
from collections.abc import Iterator
from dataclasses import is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import pytest

import reportl
from reportl import sample
from reportl._chart import ChartOptions
from reportl._reporter import DocumentContent, PlainDocument, Report, TypstContent


def public_api() -> Iterator[tuple[str, Any]]:
    exports = {
        name: obj
        for name, obj in vars(reportl).items()
        if not name.startswith("_") and not inspect.ismodule(obj)
    }
    for cls in (Report, TypstContent, DocumentContent, PlainDocument):
        exports[cls.__name__] = cls
    for name, obj in vars(sample).items():
        if (
            not name.startswith("_")
            and getattr(obj, "__module__", None) == sample.__name__
        ):
            exports[f"sample.{name}"] = obj

    for name, obj in exports.items():
        yield name, obj
        if not inspect.isclass(obj):
            continue
        # Inspect inherited methods only at their definition, including aliases
        # and overrides. Dataclasses and protocols can generate __init__.
        for key, member in vars(obj).items():
            if key == "__init__":
                if is_dataclass(obj) or obj is TypstContent:
                    continue
            elif key.startswith("_"):
                continue
            if isinstance(member, (classmethod, staticmethod)):
                member = member.__func__
            if inspect.isfunction(member) or isinstance(member, property):
                yield f"{name}.{key}", member


def section_names(doc: str, section: str) -> list[str]:
    body = doc.partition(f"\n{section}:\n")[2].split("\n\n")[0]
    return re.findall(r"^    (\*{0,2}\w+):", body, re.MULTILINE)


def check_docstring(obj: Any) -> None:
    # inspect.getdoc() can silently borrow documentation from a base class.
    assert obj.__doc__, "Missing docstring"
    doc = inspect.cleandoc(obj.__doc__)
    assert doc.splitlines()[0].endswith(".")
    if isinstance(obj, property):
        return
    if inspect.isclass(obj):
        if issubclass(obj, Enum):
            assert section_names(doc, "Attributes") == list(obj.__members__)
        elif is_dataclass(obj):
            assert section_names(doc, "Attributes") == list(
                inspect.signature(obj).parameters
            )
        return

    signature = inspect.signature(obj)
    if signature.return_annotation not in (None, inspect.Signature.empty):
        assert "\nReturns:\n" in doc
    params = signature.parameters.values()
    prefixes = {
        inspect.Parameter.VAR_KEYWORD: "**",
        inspect.Parameter.VAR_POSITIONAL: "*",
    }
    expected = [
        prefixes.get(param.kind, "") + param.name
        for param in params
        if param.name not in ("self", "cls")
    ]
    assert section_names(doc, "Args") == expected, "Argument mismatch"


@pytest.mark.parametrize(
    "obj", [pytest.param(obj, id=name) for name, obj in public_api()]
)
def test_public_docstring(obj: Any) -> None:
    check_docstring(obj)


def test_chart_shortcut_options() -> None:
    # Unpack exposes the union, but each shortcut accepts a different subset.
    line_only = {"max_points", "linestyle"}
    point_options = {"marker", "yerr"}
    for kind in ("line", "scatter", "area", "bar"):
        method = getattr(reportl.Reporter, f"add_{kind}_chart")
        options = (
            inspect.cleandoc(method.__doc__).split("**options:")[1].split("\n\n")[0]
        )
        expected = set(ChartOptions.__annotations__)
        if kind != "line":
            expected -= line_only
        if kind in ("area", "bar"):
            expected -= point_options
        assert (
            set(re.findall(r"\w+", options)) & ChartOptions.__annotations__.keys()
            == expected
        )


def test_docstring_regressions(monkeypatch: pytest.MonkeyPatch) -> None:
    method = reportl.Reporter.add_image
    doc = inspect.cleandoc(method.__doc__ or "")
    monkeypatch.setattr(method, "__doc__", None)
    with pytest.raises(AssertionError, match="Missing docstring"):
        check_docstring(method)
    monkeypatch.setattr(method, "__doc__", doc.replace("width:", "size:"))
    with pytest.raises(AssertionError, match="Argument mismatch"):
        check_docstring(method)


def test_public_examples(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    for name, obj in (("reportl", reportl), ("reportl.sample", sample), *public_api()):
        example = doctest.DocTestParser().get_doctest(
            inspect.cleandoc(obj.__doc__ or ""), {}, name, None, 0
        )
        doctest.DebugRunner().run(example)
