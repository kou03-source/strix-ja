"""Launch Strix's interactive TUI setup screen directly (skips the Docker gate).

Only for previewing / checking the Japanese menus on a machine without Docker.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from strixja import patches  # noqa: E402

patches.install()

from strix.interface.cli_args import parse_arguments  # noqa: E402
from strix.interface.interactive import run_tui  # noqa: E402

sys.argv = ["strix"]
args = parse_arguments()
args.needs_setup = True
asyncio.run(run_tui(args))
