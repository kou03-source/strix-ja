"""One-shot maintenance: update Strix and re-apply the Japanese localization.

Steps: git pull -> reinstall into the venv -> re-extract UI strings ->
translate only the new ones with DeepL (needs DEEPL_API_KEY) -> rebuild the
Japanese Go TUI. Safe to run repeatedly; without DEEPL_API_KEY new strings
simply stay English until a key is supplied.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

sys.path.insert(0, str(HERE))
import paths  # noqa: E402

VENV_PY = paths.VENV_PY
REPO = paths.SRC


def run(cmd: list[str], **kwargs) -> None:
    env = paths.go_env()
    print("$", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run(cmd, check=True, env=env, **kwargs)


def main() -> None:
    if "-h" in sys.argv[1:] or "--help" in sys.argv[1:]:
        print(__doc__)
        return
    if (REPO / ".git").exists():
        run(["git", "-C", str(REPO), "pull", "--ff-only"])
    uv = paths.find_uv()
    if uv is None:
        raise SystemExit("uv is required: https://docs.astral.sh/uv/")
    run([uv, "pip", "install", "--python", str(VENV_PY), "--reinstall", str(REPO)])
    run([str(VENV_PY), str(HERE / "extract.py"), str(REPO)])
    if os.environ.get("DEEPL_API_KEY"):
        run([str(VENV_PY), str(HERE / "translate.py")])
    else:
        print("DEEPL_API_KEY not set: skipping translation of new strings")
    run([str(VENV_PY), str(HERE / "prune.py")])
    run([str(VENV_PY), str(HERE / "build_tui.py"), str(REPO / "strix" / "interface" / "tui")])
    # web viewer: the UI strings are translated by hand in tools/viewer_ja.py, so
    # rebuilding only needs the extractor + bundler (no API key).
    run([str(VENV_PY), str(HERE / "extract_viewer.py")])
    run([str(VENV_PY), str(HERE / "build_viewer.py")])
    print("strix-ja: update complete")


if __name__ == "__main__":
    main()
