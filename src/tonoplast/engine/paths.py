"""Runtime asset resolution safe across source checkouts, wheels, and frozen bundles."""

from __future__ import annotations

from pathlib import Path
import sys


def resolve_project_root() -> Path:
    """Resolve the writable/source project root or PyInstaller bundle directory."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(__file__).resolve().parents[3]


def resolve_asset_path(*parts: str) -> Path:
    """Locate an asset file across frozen bundles, installed package data, or repo root."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "assets" / Path(*parts))
        candidates.append(Path(meipass) / Path(*parts))

    pkg_root = Path(__file__).resolve().parents[1]
    candidates.append(pkg_root / "assets" / Path(*parts))

    repo_root = Path(__file__).resolve().parents[3]
    candidates.append(repo_root / "assets" / Path(*parts))

    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[-1]
