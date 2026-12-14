"""Sidebar Navigation, Workspace Status & Data Controls for Tonoplast."""

from __future__ import annotations

from pathlib import Path
import os
import streamlit as st

from tonoplast.desktop.workspaces import (
    create_workspace,
    get_active_workspace_slug,
    list_workspaces,
    set_active_workspace_slug,
)
from tonoplast.engine import TonoplastClient, reset_shared_clients
from tonoplast.engine.domain_config import parse_bool_env
from tonoplast.engine.paths import resolve_asset_path


def _switch_desktop_workspace(ws_slug: str, display_name: str, raw_dir: Path, db_path: Path) -> None:
    set_active_workspace_slug(ws_slug)
    os.environ["DATA_OUTPUT_DIR"] = str(raw_dir)
    os.environ["TONOPLAST_DB_PATH"] = str(db_path)
    os.environ["TONOPLAST_FACILITY_NAME"] = display_name
    os.environ["TONOPLAST_DEMO_MODE"] = "false"
    reset_shared_clients()
    st.session_state.pop("_tonoplast_client", None)
    st.rerun()


def render_sidebar(client: TonoplastClient, marts: dict, project_root: Path | None = None) -> None:
    """Renders a quiet, informative sidebar with workspace status, exports, and data controls."""
    logo_white = (
        project_root / "assets" / "logo_white.png"
        if project_root is not None
        else resolve_asset_path("logo_white.png")
    )
    if not logo_white.exists():
        logo_white = resolve_asset_path("logo_white.png")
    logo_path = logo_white if logo_white.exists() else resolve_asset_path("logo.png")
    if logo_path.exists():
        st.sidebar.image(str(logo_path), width=46)

    st.sidebar.markdown(
        """
        <div style="margin-top: -2px; margin-bottom: 14px; padding-bottom: 12px; border-bottom: 1px solid rgba(255, 255, 255, 0.12);">
            <div style="font-weight: 700; font-size: 1.20rem; color: #FFFFFF; letter-spacing: -0.3px;">Tonoplast</div>
            <div style="font-size: 0.74rem; color: #B4C7B9; margin-top: 2px;">Reconciliation Workspace</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    telemetry = marts.get("telemetry", {}) or {}
    is_live = bool(telemetry.get("connected", client.conn is not None))
    latency_ms = float(marts.get("query_latency_ms", telemetry.get("latency_ms", 0.0)))
    counts = telemetry.get("table_row_counts", {}) or {}
    total_asns = int(counts.get("ASN_LINES_RAW", len(marts.get("asn_lineage_mart", []))))
    total_pos = int(counts.get("PURCHASE_ORDER_LINES", 0))
    total_skus = int(counts.get("ITEM_MASTER", 0))

    db_display = "In-Memory" if str(client.db_path) == ":memory:" else Path(str(client.db_path)).name
    status_label = "DuckDB Ready" if is_live else "Offline"
    status_color = "#7FD19E" if is_live else "#F3B05C"

    st.sidebar.markdown(
        f"""
        <div style="font-size: 0.68rem; font-weight: 700; color: #A8BEB0; letter-spacing: 0.7px; text-transform: uppercase; margin-bottom: 8px;">
            WORKSPACE STATUS
        </div>
        <div style="background-color: #1F4D3F; border: 1px solid #2B5E4E; border-radius: 8px; padding: 11px 13px; margin-bottom: 16px;">
            <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 7px; padding-bottom: 6px; border-bottom: 1px solid rgba(255, 255, 255, 0.1);">
                <span style="font-size: 0.73rem; color: #D1E0D7;">Engine</span>
                <span style="font-size: 0.75rem; font-weight: 600; color: {status_color};">{status_label}</span>
            </div>
            <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px;">
                <span style="font-size: 0.73rem; color: #A8BEB0;">Storage</span>
                <code style="font-size: 0.70rem; color: #FFFFFF; background: rgba(0, 0, 0, 0.22); padding: 1px 6px; border-radius: 4px;">{db_display}</code>
            </div>
            <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px;">
                <span style="font-size: 0.73rem; color: #A8BEB0;">Records</span>
                <span style="font-size: 0.74rem; font-weight: 600; color: #FFFFFF;">{total_asns:,} ASNs &bull; {total_pos:,} POs</span>
            </div>
            <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px;">
                <span style="font-size: 0.73rem; color: #A8BEB0;">Catalog</span>
                <span style="font-size: 0.74rem; color: #E8F2E5;">{total_skus:,} SKUs</span>
            </div>
            <div style="display: flex; align-items: center; justify-content: space-between;">
                <span style="font-size: 0.73rem; color: #A8BEB0;">Query Time</span>
                <span style="font-size: 0.74rem; color: #E8F2E5;">{latency_ms:.1f} ms</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.sidebar.markdown(
        """
        <div style="font-size: 0.68rem; font-weight: 700; color: #A8BEB0; letter-spacing: 0.7px; text-transform: uppercase; margin-bottom: 8px;">
            EXPORTS &amp; WORKSPACE
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.sidebar.download_button(
        "Export Workbook (.xlsx)",
        data=client.export_reconciliation_workbook(),
        file_name="tonoplast_reconciliation_pack.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
        key="sidebar_export_workbook",
    )

    if st.sidebar.button("Reset Manual Approvals", use_container_width=True):
        client.reset_planner_overrides()
        st.rerun()

    if st.sidebar.button("Clear Workspace", use_container_width=True):
        client.clear_workspace(delete_csvs=True)
        st.rerun()

    st.sidebar.markdown(
        """
        <div style="font-size: 0.68rem; font-weight: 700; color: #A8BEB0; letter-spacing: 0.7px; text-transform: uppercase; margin-top: 16px; margin-bottom: 8px;">
            EVALUATION DATA
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.sidebar.button("Load Sample Plant Data", use_container_width=True):
        client.load_demo_dataset(extra_asns=480)
        st.rerun()

    if parse_bool_env(os.getenv("TONOPLAST_DESKTOP_MODE"), default=False):
        workspaces = list_workspaces()
        active_slug = get_active_workspace_slug()
        slug_map = {ws.slug: ws for ws in workspaces}
        with st.sidebar.expander("Plant Workspaces", expanded=False):
            selected_slug = st.selectbox(
                "Active Workspace",
                options=list(slug_map.keys()),
                index=list(slug_map.keys()).index(active_slug) if active_slug in slug_map else 0,
                format_func=lambda s: f"{slug_map[s].display_name} ({s})",
                key="desktop_workspace_select",
            )
            if selected_slug != active_slug:
                target_ws = slug_map[selected_slug]
                _switch_desktop_workspace(
                    target_ws.slug,
                    target_ws.display_name,
                    target_ws.raw_dir,
                    target_ws.db_path,
                )
            new_ws_name = st.text_input(
                "New Workspace Name",
                placeholder="e.g. Chakan Plant 2",
                key="desktop_new_workspace_name",
            )
            if st.button("Create & Open Workspace", use_container_width=True, key="desktop_create_ws_btn"):
                if new_ws_name.strip():
                    created = create_workspace(new_ws_name.strip())
                    _switch_desktop_workspace(
                        created.slug,
                        created.display_name,
                        created.raw_dir,
                        created.db_path,
                    )

    with st.sidebar.expander("Reconciliation Overview", expanded=False):
        st.markdown(
            """
            <div style="font-size: 0.74rem; color: #E8F2E5; line-height: 1.5;">
                Reconciles supplier CSV/XLSX dispatches against open purchase orders,
                standardizes pack units (<code>BOX_100</code>, <code>BAG_250</code>, <code>MT</code>),
                computes physical warehouse ATP, and traces assembly BOM shortages in local DuckDB.
            </div>
            """,
            unsafe_allow_html=True,
        )
