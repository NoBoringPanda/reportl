"""Reject incomplete or stale companion wheels."""

import json
import sys
from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface  # ty: ignore[import-not-found]

sys.path.insert(0, str(Path(__file__).parent))
from prepare import BUNDLE, PINS, digest, pins


class BundleHook(BuildHookInterface):
    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        if version == "editable":
            return
        inventory = BUNDLE / "inventory.json"
        if not inventory.exists() or pins(inventory) != PINS.read_text("utf-8"):
            raise ValueError("Run python packages/prepare.py before building")
        for name, expected in json.loads(inventory.read_bytes()).items():
            if digest(BUNDLE / name) != expected:
                raise ValueError(f"Corrupt bundle file: {name}")
