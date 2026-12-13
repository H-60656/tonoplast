"""Streamlit Community Cloud & zero-setup live demo entrypoint for Tonoplast."""

from __future__ import annotations

import os
from pathlib import Path
import sys

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def configure_public_demo_env() -> None:
    """Ensure the hosted demo boots isolated in-memory with anonymized sample data."""
    os.environ.setdefault("TONOPLAST_DEMO_MODE", "true")
    os.environ.setdefault("TONOPLAST_DB_PATH", ":memory:")
    os.environ.setdefault("TONOPLAST_PUBLIC_DEMO", "true")


def run() -> None:
    """Configure demo environment defaults and launch the Cockpit UI."""
    configure_public_demo_env()
    from tonoplast.app.app import main

    main()


if __name__ == "__main__":
    run()
