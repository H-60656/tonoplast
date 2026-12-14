"""PyInstaller entry script for Tonoplast Desktop standalone executables."""

from __future__ import annotations

import multiprocessing
import sys

from tonoplast.desktop.launcher import main


if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(main(sys.argv[1:]))
