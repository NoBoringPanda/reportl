"""Test `reportl`."""


def test_import_reportl():
    from pathlib import Path

    from reportl import Reporter

    assert Reporter(Path(""))


def test_import_prelude():
    from reportl import Prelude

    assert Prelude("")
