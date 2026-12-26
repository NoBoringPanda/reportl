"""Resolve built-in chart dependencies once per report."""

import hashlib
import json
from enum import StrEnum
from importlib import metadata, util
from pathlib import Path

from ._pins import BUNDLE_VERSION, INVENTORY_SHA256


class PackageMode(StrEnum):
    """Choose how built-in charts resolve Typst packages.

    This setting does not restrict imports in custom Typst source.

    Attributes:
        AUTO: Default ("auto"). Use the installed bundle if present.
            An invalid bundle raises RuntimeError during rendering. If
            absent, use ONLINE resolution.
        ONLINE: "online" bypasses the bundle. Typst checks its cache
            and may download missing packages.
        OFFLINE: "offline" requires the matching verified bundle from
            pip install "reportl[offline]". Missing or invalid bundles
            raise RuntimeError without an online retry.
    """

    AUTO = "auto"
    ONLINE = "online"
    OFFLINE = "offline"


def resolve_packages(mode: PackageMode) -> Path | None:
    if mode is PackageMode.ONLINE:
        return None

    spec = util.find_spec("reportl_typst_packages")
    try:
        version = metadata.version("reportl-typst-packages")
    except metadata.PackageNotFoundError:
        if spec is None:
            if mode is PackageMode.AUTO:
                return None
            raise RuntimeError(
                'Offline charts require pip install "reportl[offline]"'
            ) from None
        version = None

    try:
        if version != BUNDLE_VERSION or spec is None or spec.origin is None:
            raise ValueError(f"expected version {BUNDLE_VERSION}, found {version}")
        root = Path(spec.origin).parent / "bundle"
        inventory = (root / "inventory.json").read_bytes()
        if hashlib.sha256(inventory).hexdigest() != INVENTORY_SHA256:
            raise ValueError("invalid inventory")
        for name, expected in json.loads(inventory).items():
            if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
                raise ValueError(f"checksum mismatch for {name}")
        return root
    except (OSError, ValueError) as error:
        raise RuntimeError(
            f"Invalid reportl-typst-packages ({error}). "
            'Run pip install --force-reinstall "reportl[offline]"'
        ) from error
