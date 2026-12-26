"""Opt-in local regeneration of reviewed PDF page images."""

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--update-visuals",
        action="store_true",
        help="Replace the reference PNGs in tests/visual with the current PDF pages",
    )
