"""Literal text in Typst markup fields."""

import json
from pathlib import Path

import pandas as pd
import pytest
import typst

from reportl import Reporter, TestReporter, Verdict, plain_text


def test_plain_text_markup() -> None:
    assert plain_text("") == '#"";'
    assert plain_text('München "A"\\B\n') == r'#"München \"A\"\\B\n";'


@pytest.mark.parametrize("reporter", [Reporter, TestReporter])
def test_literal_and_raw_content(tmp_path: Path, reporter: type[Reporter]) -> None:
    report = reporter(tmp_path / "literal.pdf")
    value = '"] #panic("oops") // [ *bold* $x$ @lab <tag> \\ °C'
    literal = plain_text(value)
    report.add_heading(literal)
    report.add_text(f"*Reading* {literal}")
    report.add_table(pd.DataFrame({literal: [literal]}))
    if isinstance(report, TestReporter):
        report.add_warning(literal)
        report.add_verdict(Verdict.FAIL, literal)

    result = report.create_report()
    assert result.output.read_bytes().startswith(b"%PDF-")
    source = result.source.read_bytes()
    assert f"#par([*Reading* {literal}])".encode() in source
    (heading,) = json.loads(typst.query(source, "heading"))
    assert heading["body"] == {"func": "text", "text": value}


def test_control_characters_round_trip() -> None:
    value = "".join(map(chr, range(32))) + r"\u{41}"
    source = f"#heading([{plain_text(value)}])".encode()
    (heading,) = json.loads(typst.query(source, "heading"))
    assert heading["body"]["text"] == value


@pytest.mark.parametrize("suffix", [".log", "; next"])
def test_adjacent_punctuation(tmp_path: Path, suffix: str) -> None:
    report = Reporter(tmp_path / "punctuation.pdf")
    report.add_text(f"{plain_text('sensor')}{suffix}")
    result = report.create_report()

    expected = f"#par([sensor{suffix}])".encode()
    assert typst.compile(result.source.read_bytes(), format="png") == typst.compile(
        expected, format="png"
    )
