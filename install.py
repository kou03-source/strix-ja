"""Set up the Japanese localization for Strix on this machine.

Usage:  python install.py [--force]

Creates everything inside this repository directory (.venv, .strix-src, .go,
bin) and writes the `strix` / `strix-ja-update` launchers into ~/.local/bin.
Requires: git, uv (https://docs.astral.sh/uv/) and network access.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "tools"))
import paths  # noqa: E402

STRIX_REPO = "https://github.com/usestrix/strix.git"
GO_VERSION = "1.27.5"
GO_URL = f"https://go.dev/dl/go{GO_VERSION}.windows-arm64.zip"
FORCE = "--force" in sys.argv


def run(cmd: list[str], **kwargs) -> None:
    print("$", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run(cmd, check=True, **kwargs)


def find_uv() -> str:
    uv = paths.find_uv()
    for candidate in (
        uv,
        str(user_home() / ".local" / "bin" / "uv.exe"),
        r"C:\Users\Kota\.unsloth\studio\uv\uv.exe",
    ):
        if candidate and Path(candidate).is_file():
            return candidate
    raise SystemExit("uv not found. Install it from https://docs.astral.sh/uv/ and re-run.")


def python_env() -> dict[str, str]:
    env = os.environ.copy()
    env["UV_PYTHON_INSTALL_DIR"] = str(paths.PYTHON_DIR)
    return env


def ensure_python(uv: str) -> None:
    paths.PYTHON_DIR.mkdir(parents=True, exist_ok=True)
    run([uv, "python", "install", "cpython-3.12-windows-x86_64-none"], env=python_env())


def ensure_venv(uv: str) -> None:
    if paths.VENV_PY.is_file() and not FORCE:
        return
    if paths.VENV.exists():
        shutil.rmtree(paths.VENV)
    run([uv, "venv", str(paths.VENV), "--python", "cpython-3.12-windows-x86_64-none"], env=python_env())


def ensure_source() -> None:
    if (paths.SRC / ".git").is_dir():
        if FORCE:
            run(["git", "-C", str(paths.SRC), "pull", "--ff-only"])
        return
    run(["git", "clone", "--depth", "1", STRIX_REPO, str(paths.SRC)])


def ensure_go() -> str:
    go = paths.find_go()
    if go:
        return go
    archive = paths.ROOT / ".go.zip"
    print(f"downloading Go {GO_VERSION} (windows/arm64) ...", flush=True)
    urllib.request.urlretrieve(GO_URL, archive)
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(paths.ROOT)
    archive.unlink(missing_ok=True)
    go = paths.find_go()
    if not go:
        raise SystemExit("Go install failed")
    return go


def install_strix(uv: str) -> None:
    run(
        [uv, "pip", "install", "--python", str(paths.VENV_PY), "--reinstall", str(paths.SRC)],
        env=paths.go_env(),
    )


def write_pth() -> None:
    site = next(paths.VENV.glob("Lib/site-packages"))
    (site / "strixja.pth").write_text(str(paths.ROOT) + "\n", encoding="utf-8")


LAUNCHERS = {
    "strix": (
        "#!/usr/bin/env bash\n"
        f'exec "{paths.VENV_PY.as_posix()}" -X utf8 -m strixja.run "$@"\n'
    ),
    "strix.cmd": (
        "@echo off\r\n"
        f'"{paths.VENV_PY}" -X utf8 -m strixja.run %*\r\n'
    ),
    "strix-ja-update": (
        "#!/usr/bin/env bash\n"
        f'exec "{paths.VENV_PY.as_posix()}" -X utf8 "{HERE.as_posix()}/tools/update.py" "$@"\n'
    ),
    "strix-ja-update.cmd": (
        "@echo off\r\n"
        f'"{paths.VENV_PY}" -X utf8 "{HERE}\\tools\\update.py" %*\r\n'
    ),
}


def user_home() -> Path:
    """Real user profile directory.

    Sandboxed shells can point HOME/USERPROFILE at a scratch directory; the
    launchers must land in the real profile so they survive and are on PATH.
    """
    candidates: list[Path] = []
    for var in ("USERPROFILE", "HOME"):
        value = os.environ.get(var)
        if value:
            candidates.append(Path(value))
    username = os.environ.get("USERNAME") or os.environ.get("USER")
    if username and Path("C:/Users").is_dir():
        candidates.append(Path("C:/Users") / username)
    for candidate in candidates:
        if candidate.is_dir() and not (candidate / ".unsloth_sandbox").exists():
            return candidate
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return Path.home()


def write_launchers() -> None:
    bin_dir = user_home() / ".local" / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    for name, body in LAUNCHERS.items():
        target = bin_dir / name
        target.write_text(body, encoding="utf-8", newline="")
        if not name.endswith(".cmd"):
            target.chmod(0o755)
    print(f"launchers written to {bin_dir}")
    path_entries = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    if not any(Path(p).resolve() == bin_dir.resolve() for p in path_entries if Path(p).exists()):
        print(f"NOTE: add {bin_dir} to your PATH to use `strix` from any shell")


def build_tui() -> None:
    run([str(paths.VENV_PY), str(HERE / "tools" / "build_tui.py")])
    run([str(paths.VENV_PY), str(HERE / "tools" / "extract_viewer.py")])
    run([str(paths.VENV_PY), str(HERE / "tools" / "build_viewer.py")])


def main() -> None:
    uv = find_uv()
    print("strix-ja install ->", paths.ROOT)
    ensure_python(uv)
    ensure_venv(uv)
    ensure_source()
    ensure_go()
    install_strix(uv)
    write_pth()
    write_launchers()
    build_tui()
    print("\nDone. Try:  strix --help")


if __name__ == "__main__":
    main()
