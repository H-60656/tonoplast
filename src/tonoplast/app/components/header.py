"""Workspace Header Component for Tonoplast Operational App."""

from __future__ import annotations

from pathlib import Path
import streamlit as st

from tonoplast.app.theme import (
    COLOR_BORDER,
    COLOR_SURFACE,
    COLOR_TEXT_PRIMARY,
    COLOR_TEXT_SECONDARY,
)
from tonoplast.engine.domain_config import WorkspaceConfig
from tonoplast.engine.paths import resolve_asset_path


def render_header(project_root: Path | None = None) -> None:
    """Renders the calm operational workspace header with facility and currency context."""
    logo_path = (
        (project_root / "assets" / "logo.png")
        if project_root is not None and (project_root / "assets" / "logo.png").exists()
        else resolve_asset_path("logo.png")
    )
    ws = WorkspaceConfig.from_env()

    col_logo, col_title, col_meta = st.columns([0.45, 7.2, 4.35], vertical_alignment="center")
    with col_logo:
        if logo_path.exists():
            st.image(str(logo_path), width=36)
    with col_title:
        st.markdown(
            f"""
            <div style="line-height: 1.2;">
                <div style="font-size: 1.30rem; font-weight: 700; color: {COLOR_TEXT_PRIMARY}; letter-spacing: -0.3px;">
                    Tonoplast
                </div>
                <div style="font-size: 0.78rem; color: {COLOR_TEXT_SECONDARY}; margin-top: 2px;">
                    Supply Chain Reconciliation, True ATP &amp; Shortage Planning
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_meta:
        st.markdown(
            f"""
            <div style="text-align: right;">
                <span style="background-color: {COLOR_SURFACE}; color: {COLOR_TEXT_PRIMARY}; font-size: 0.73rem; font-weight: 600; padding: 4px 10px; border-radius: 6px; border: 1px solid {COLOR_BORDER}; white-space: nowrap;">
                    {ws.facility_name}
                </span>
                <div style="font-size: 0.70rem; color: {COLOR_TEXT_SECONDARY}; margin-top: 4px;">
                    {ws.planner_role} &bull; {ws.currency_code} ({ws.currency_symbol}) &bull; {ws.timezone}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
