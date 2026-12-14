"""Desktop workspace persistence and native window launcher for Tonoplast."""

from tonoplast.desktop.workspaces import (
    WorkspacePaths,
    create_workspace,
    get_active_workspace_slug,
    get_desktop_home,
    get_workspaces_root,
    list_workspaces,
    resolve_workspace_paths,
    sanitize_workspace_slug,
    set_active_workspace_slug,
)

__all__ = [
    "WorkspacePaths",
    "create_workspace",
    "get_active_workspace_slug",
    "get_desktop_home",
    "get_workspaces_root",
    "list_workspaces",
    "resolve_workspace_paths",
    "sanitize_workspace_slug",
    "set_active_workspace_slug",
]
