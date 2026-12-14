"""Tonoplast: Open-Source Supply Chain Reconciliation & Shortage-Risk App."""

from __future__ import annotations

from pathlib import Path
import os
import tempfile
import streamlit as st
from PIL import Image

from tonoplast.app.components import (
    render_header,
    render_kpi_header,
    render_sidebar,
)
from tonoplast.app.tabs import (
    render_ap_reconciliation_tab,
    render_audit_and_sql_tab,
    render_bom_horizon_tab,
    render_engine_and_import_tab,
    render_scenario_simulator_tab,
    render_triage_tab,
)
from tonoplast.app.theme import (
    format_currency,
    inject_minimalist_theme,
    safe_float,
)
from tonoplast.engine import TonoplastClient, get_shared_client
from tonoplast.engine.domain_config import parse_bool_env

PROJECT_ROOT = Path(__file__).resolve().parents[3]

__all__ = [
    "PROJECT_ROOT",
    "get_client",
    "main",
    "inject_minimalist_theme",
    "format_currency",
    "safe_float",
]


def _is_public_demo_mode() -> bool:
    return parse_bool_env(os.getenv("TONOPLAST_PUBLIC_DEMO"), default=False)


def get_client() -> TonoplastClient:
    """Return a session-isolated demo client in public-demo mode, else the shared workspace client."""
    if _is_public_demo_mode():
        client = st.session_state.get("_tonoplast_client")
        if client is None or getattr(client, "conn", None) is None:
            session_dir = st.session_state.get("_tonoplast_demo_dir")
            if not session_dir:
                session_dir = tempfile.mkdtemp(prefix="tonoplast_demo_")
                st.session_state["_tonoplast_demo_dir"] = session_dir
            client = TonoplastClient(
                data_dir=session_dir,
                db_path=":memory:",
                demo_mode=True,
            )
            client.bootstrap_schema_and_data()
            st.session_state["_tonoplast_client"] = client
        return client

    client = get_shared_client()
    st.session_state["_tonoplast_client"] = client
    return client


def main() -> None:
    """Main application lifecycle orchestrating workspace layout and operational tabs."""
    logo_path = PROJECT_ROOT / "assets" / "logo.png"
    logo = Image.open(logo_path) if logo_path.exists() else None
    st.set_page_config(
        page_title="Tonoplast",
        page_icon=logo,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_minimalist_theme()

    client = get_client()
    marts = client.compute_analytical_marts()

    render_sidebar(client, marts, project_root=PROJECT_ROOT)
    render_header(project_root=PROJECT_ROOT)
    if _is_public_demo_mode():
        st.info(
            "Interactive Live Demo — pre-loaded with anonymized synthetic manufacturing data in an isolated browser session. "
            "Explore all 6 operational tabs, test CSV/XLSX imports in Tab 3, or reset anytime from the sidebar."
        )
    render_kpi_header(marts, client)

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
        [
            "1. Reconciliation Queue",
            "2. Inventory & BOM",
            "3. Import & Templates",
            "4. What-If Planner",
            "5. Audit & SQL",
            "6. 3-Way AP Audit",
        ]
    )

    with tab1:
        render_triage_tab(client, marts)
    with tab2:
        render_bom_horizon_tab(marts)
    with tab3:
        render_engine_and_import_tab(client, marts, project_root=PROJECT_ROOT)
    with tab4:
        render_scenario_simulator_tab(client, marts)
    with tab5:
        render_audit_and_sql_tab(client, marts, project_root=PROJECT_ROOT)
    with tab6:
        render_ap_reconciliation_tab(client, marts)


if __name__ == "__main__":
    main()
