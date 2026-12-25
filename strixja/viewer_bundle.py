"""Pick the Japanese overlay of the web viewer bundle when it matches the installed Strix."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OVERLAY = ROOT / "viewer-static"
META = ROOT / "viewer.json"


def localized_viewer_dir() -> Path | None:
    if not (OVERLAY / "index.html").is_file() or not META.is_file():
        return None
    try:
        meta = json.loads(META.read_text(encoding="utf-8"))
        from importlib.metadata import version

        installed = version("strix-agent")
    except Exception:
        return None
    if str(meta.get("strix_version")) != installed:
        return None  # bundle changed: fall back to the stock English viewer
    return OVERLAY
