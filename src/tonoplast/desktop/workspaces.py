"""Persistent OS-native multi-workspace storage for Tonoplast Desktop & CLI."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re

from platformdirs import user_data_dir

APP_NAME = "Tonoplast"
APP_AUTHOR = "TonoplastLabs"
DEFAULT_WORKSPACE_SLUG = "default"
_SLUG_RE = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class WorkspacePaths:
    """Resolved on-disk directory layout for a single persistent plant workspace."""

    slug: str
    display_name: str
    root_dir: Path
    raw_dir: Path
    db_path: Path
    meta_path: Path


def get_desktop_home(base_dir: str | Path | None = None) -> Path:
    """Return the root OS user-data directory for Tonoplast workspaces."""
    if base_dir is not None:
        root = Path(base_dir).expanduser().resolve()
    else:
        env_home = os.getenv("TONOPLAST_HOME", "").strip()
        if env_home:
            root = Path(env_home).expanduser().resolve()
        else:
            root = Path(user_data_dir(APP_NAME, APP_AUTHOR)).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def get_workspaces_root(base_dir: str | Path | None = None) -> Path:
    """Return `<desktop_home>/workspaces` directory, creating it if absent."""
    ws_root = get_desktop_home(base_dir) / "workspaces"
    ws_root.mkdir(parents=True, exist_ok=True)
    return ws_root


def sanitize_workspace_slug(name: str | None) -> str:
    """Convert any human plant label into a safe directory slug."""
    raw = (name or "").strip().lower()
    if not raw or raw in {".", ".."}:
        return DEFAULT_WORKSPACE_SLUG
    slug = _SLUG_RE.sub("-", raw).strip("-")
    return slug or DEFAULT_WORKSPACE_SLUG


def _read_workspace_display_name(meta_path: Path, fallback: str) -> str:
    if not meta_path.exists():
        return fallback
    try:
        payload = json.loads(meta_path.read_text(encoding="utf-8"))
        name = str(payload.get("display_name") or "").strip()
        return name or fallback
    except Exception:
        return fallback


def resolve_workspace_paths(
    name: str | None = None,
    *,
    base_dir: str | Path | None = None,
    create: bool = True,
) -> WorkspacePaths:
    """Resolve and optionally provision directories for the given workspace name/slug."""
    requested = (name or "").strip()
    slug = sanitize_workspace_slug(requested or get_active_workspace_slug(base_dir))
    root_dir = get_workspaces_root(base_dir) / slug
    raw_dir = root_dir / "raw"
    db_path = root_dir / "tonoplast_db.duckdb"
    meta_path = root_dir / "workspace.json"

    default_label = "Default Plant Workspace" if slug == DEFAULT_WORKSPACE_SLUG else (requested or slug)
    display_name = _read_workspace_display_name(meta_path, default_label)

    if create:
        raw_dir.mkdir(parents=True, exist_ok=True)
        if not meta_path.exists():
            meta_path.write_text(
                json.dumps({"slug": slug, "display_name": display_name}, indent=2),
                encoding="utf-8",
            )

    return WorkspacePaths(
        slug=slug,
        display_name=display_name,
        root_dir=root_dir,
        raw_dir=raw_dir,
        db_path=db_path,
        meta_path=meta_path,
    )


def create_workspace(name: str, *, base_dir: str | Path | None = None) -> WorkspacePaths:
    """Create a named workspace directory cleanly and save its display name."""
    display_name = (name or "").strip() or "Default Plant Workspace"
    ws = resolve_workspace_paths(display_name, base_dir=base_dir, create=True)
    ws.meta_path.write_text(
        json.dumps({"slug": ws.slug, "display_name": display_name}, indent=2),
        encoding="utf-8",
    )
    return WorkspacePaths(
        slug=ws.slug,
        display_name=display_name,
        root_dir=ws.root_dir,
        raw_dir=ws.raw_dir,
        db_path=ws.db_path,
        meta_path=ws.meta_path,
    )


def list_workspaces(base_dir: str | Path | None = None) -> list[WorkspacePaths]:
    """List all persisted workspaces ordered with active/default first."""
    ws_root = get_workspaces_root(base_dir)
    entries: list[WorkspacePaths] = []
    for child in sorted(ws_root.iterdir()):
        if child.is_dir():
            entries.append(resolve_workspace_paths(child.name, base_dir=base_dir, create=False))
    if not entries:
        entries.append(resolve_workspace_paths(DEFAULT_WORKSPACE_SLUG, base_dir=base_dir, create=True))
    return entries


def get_active_workspace_slug(base_dir: str | Path | None = None) -> str:
    """Return the persisted active workspace slug, defaulting to `'default'`."""
    state_file = get_desktop_home(base_dir) / "active_workspace.json"
    if not state_file.exists():
        return DEFAULT_WORKSPACE_SLUG
    try:
        payload = json.loads(state_file.read_text(encoding="utf-8"))
        return sanitize_workspace_slug(payload.get("slug"))
    except Exception:
        return DEFAULT_WORKSPACE_SLUG


def set_active_workspace_slug(slug: str, *, base_dir: str | Path | None = None) -> str:
    """Persist the active workspace slug inside `<desktop_home>/active_workspace.json`."""
    resolved = sanitize_workspace_slug(slug)
    state_file = get_desktop_home(base_dir) / "active_workspace.json"
    state_file.write_text(json.dumps({"slug": resolved}, indent=2), encoding="utf-8")
    return resolved
