"""Resolve bundled resource paths in dev and inside a PyInstaller bundle.

When frozen, PyInstaller extracts bundled data under ``sys._MEIPASS`` (set for
both one-file and one-dir builds). In development the resources live inside the
``inventory`` package directory.
"""

from __future__ import annotations

import sys
from pathlib import Path

_PKG_DIR = Path(__file__).resolve().parent  # .../inventory


def resource_path(*parts: str) -> Path:
    """Path to a bundled resource, e.g. resource_path("seed_data.json")."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        return base.joinpath("inventory", *parts)
    return _PKG_DIR.joinpath(*parts)
