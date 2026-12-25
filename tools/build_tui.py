"""Patch the Go TUI sources with Japanese strings, build it, and install it.

Usage: python build_tui.py [<tui-source-dir>]
Writes bin/strix-tui.exe and bin/tui.json (records the Strix version it was
built against, so a future Strix update falls back to the stock binary until
the TUI is rebuilt).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

sys.path.insert(0, str(HERE))
import paths  # noqa: E402

DEFAULT_SRC = paths.SRC / "strix" / "interface" / "tui"


def installed_version() -> str:
    from importlib.metadata import version

    return version("strix-agent")


def main() -> None:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SRC
    if not (src / "go.mod").is_file():
        raise SystemExit(f"not a Go TUI source dir: {src}")
    work = paths.BUILD / "tui-ja"
    subprocess.run(
        [sys.executable, str(HERE / "patch_go.py"), str(src), str(work)],
        check=True,
    )
    env = paths.go_env()
    env.update({"GOOS": "windows", "GOARCH": "arm64", "GOFLAGS": "-mod=mod"})
    go = paths.find_go()
    if go is None:
        raise SystemExit("Go toolchain not found: run install.py first")
    out = ROOT / "bin" / "strix-tui.exe"
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [go, "build", "-trimpath", "-ldflags=-s -w", "-o", str(out), "./cmd/strix-tui"],
        cwd=work,
        env=env,
        check=True,
    )
    meta = {
        "strix_version": installed_version(),
        "binary": out.name,
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (ROOT / "bin" / "tui.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print("installed", out, "for strix", meta["strix_version"])


if __name__ == "__main__":
    main()
