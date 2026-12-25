"""Shared, relocatable paths for the strix-ja tooling (everything lives in the repo)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / ".strix-src"  # shallow clone of usestrix/strix
VENV = ROOT / ".venv"
VENV_PY = VENV / "Scripts" / "python.exe"
BIN = ROOT / "bin"
BUILD = ROOT / "build"
GO_DIR = ROOT / ".go"
GOCACHE = ROOT / ".gocache"
GOPATH = ROOT / ".gopath"
PYTHON_DIR = ROOT / ".python"
MEMORY = ROOT / "i18n" / "ja.json"
STRINGS = ROOT / "tools" / "strings.json"


def find_go() -> str | None:
    local = GO_DIR / "bin" / ("go.exe" if os.name == "nt" else "go")
    if local.is_file():
        return str(local)
    return shutil.which("go")


def find_uv() -> str | None:
    return shutil.which("uv")


def go_env() -> dict[str, str]:
    env = os.environ.copy()
    go = find_go()
    if go:
        env["PATH"] = str(Path(go).parent) + os.pathsep + env.get("PATH", "")
    env["CGO_ENABLED"] = "0"
    env["GOCACHE"] = str(GOCACHE)
    env["GOPATH"] = str(GOPATH)
    return env
