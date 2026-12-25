"""Pick the Japanese-rebuilt Go TUI binary when it matches the installed Strix version."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
META = ROOT / "bin" / "tui.json"


def localized_tui_command() -> list[str] | None:
    try:
        from strix.interface.tui.sidecar import package_version, tui_executable, tui_source_dir
    except Exception:
        return None
    source = tui_source_dir()
    if (source / "go.mod").is_file() and shutil.which("go"):
        return None  # source checkout: keep the stock `go run` path
    if not META.is_file():
        return None
    try:
        meta = json.loads(META.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    binary = ROOT / "bin" / str(meta.get("binary") or tui_executable())
    if not binary.is_file():
        return None
    if str(meta.get("strix_version")) != package_version():
        # Protocol may have changed: fall back to the stock binary until rebuilt.
        return None
    return [str(binary)]
