"""Entry point: apply the Japanese patches, then hand over to Strix's own main()."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path


def main() -> None:
    if "--update" in sys.argv[1:]:
        # `strix --update` re-runs our own update path (git pull + reinstall +
        # retranslate new strings + rebuild the Japanese TUI).
        updater = Path(__file__).resolve().parent.parent / "tools" / "update.py"
        runpy.run_path(str(updater), run_name="__main__")
        return

    from . import patches

    if len(sys.argv) >= 1:
        sys.argv[0] = "strix"  # argparse prog name
    if not patches.install():
        sys.stderr.write("strix-ja: translation memory not found, running unlocalized\n")
    from strix.interface.main import main as strix_main

    strix_main()


if __name__ == "__main__":
    main()
