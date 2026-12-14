"""End-to-End Application Smoke & UI Integration Test Suite."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch
import pytest

from tonoplast.app.theme import (
    COLOR_BRAND_PRIMARY,
    COLOR_DANGER,
    COLOR_TEXT_PRIMARY,
    currency_scale_unit,
    format_currency,
    safe_float,
    summarize_workspace_metrics,
)
from tonoplast.app.components import (
    render_header,
    render_kpi_header,
    render_sidebar,
)
from tonoplast.app.tabs import (
    apply_scenario_preset,
    render_ap_reconciliation_tab,
    render_audit_and_sql_tab,
    render_bom_horizon_tab,
    render_engine_and_import_tab,
    render_scenario_simulator_tab,
    render_triage_tab,
)
from tonoplast.engine import reset_shared_clients
from tonoplast.engine.domain_config import WorkspaceConfig


def test_theme_tokens_and_formatting_utilities() -> None:
    """Verifies color tokens, safe float parsing, and multi-currency formatting helpers."""
    assert COLOR_BRAND_PRIMARY == "#2F6B4F"
    assert COLOR_DANGER == "#B54747"
    assert COLOR_TEXT_PRIMARY == "#26332C"

    assert safe_float("123.45") == 123.45
    assert safe_float(None) == 0.0
    assert safe_float("invalid") == 0.0

    inr_ws = WorkspaceConfig(currency_code="INR", currency_symbol="Rs", number_format="auto")
    assert format_currency(378_800_000, workspace=inr_ws) == "Rs 37.88 Cr"
    assert format_currency(52_900_000, workspace=inr_ws) == "Rs 5.29 Cr"
    assert format_currency(135_000, workspace=inr_ws) == "Rs 1.35 L"
    assert format_currency(45_000, workspace=inr_ws) == "Rs 45,000"


def test_component_exports_and_callables() -> None:
    """Ensures all UI layout components export valid render callables."""
    for comp_fn in (render_header, render_kpi_header, render_sidebar):
        assert callable(comp_fn), f"{comp_fn.__name__} must be callable"


def test_tab_module_exports_and_callables() -> None:
    """Ensures all 6 workflow tab modules export valid render callables."""
    for tab_fn in (
        render_triage_tab,
        render_bom_horizon_tab,
        render_engine_and_import_tab,
        render_scenario_simulator_tab,
        render_audit_and_sql_tab,
        render_ap_reconciliation_tab,
    ):
        assert callable(tab_fn), f"{tab_fn.__name__} must be callable"


def test_streamlit_cockpit_headless_execution(tmp_path, monkeypatch) -> None:
    """E2E Smoke Test: Executes the complete 6-tab Streamlit UI in sample mode."""
    app_path = Path(__file__).resolve().parents[1] / "src" / "tonoplast" / "app" / "app.py"
    assert app_path.exists(), f"App entrypoint not found at {app_path}"

    from tonoplast.app.app import get_client, main

    monkeypatch.setenv("DATA_OUTPUT_DIR", str(tmp_path))
    monkeypatch.setenv("TONOPLAST_DB_PATH", ":memory:")
    monkeypatch.setenv("TONOPLAST_DEMO_MODE", "true")
    reset_shared_clients()
    try:
        client = get_client()
        assert client is not None
        marts = client.compute_analytical_marts()
        for m in (
            "inventory_mart",
            "asn_lineage_mart",
            "bom_risk_mart",
            "financial_roi_mart",
            "triage_queue",
            "ap_reconciliation_mart",
            "ap_summary",
        ):
            assert m in marts, f"Required mart '{m}' missing from engine output"
        main()
    finally:
        reset_shared_clients()


def test_scenario_preset_callbacks() -> None:
    """Verifies preset callbacks update scenario planner state keys cleanly."""
    import streamlit as st

    state_mock = {}
    with patch.object(st, "session_state", state_mock):
        apply_scenario_preset(3, 5, 1.00)
        assert state_mock["sim_version"] == 1
        assert state_mock["sim_transit_delay"] == 3
        assert state_mock["sim_quarantine_rate"] == 5
        assert state_mock["sim_demand_surge"] == 1.00

        apply_scenario_preset(1, 35, 1.00)
        assert state_mock["sim_version"] == 2
        assert state_mock["sim_transit_delay"] == 1
        assert state_mock["sim_quarantine_rate"] == 35

        apply_scenario_preset(2, 15, 1.35)
        assert state_mock["sim_version"] == 3
        assert state_mock["sim_demand_surge"] == 1.35

        apply_scenario_preset(0, 0, 1.00)
        assert state_mock["sim_version"] == 4
        assert state_mock["sim_transit_delay"] == 0
        assert state_mock["sim_quarantine_rate"] == 0
        assert state_mock["sim_demand_surge"] == 1.00


def test_streamlit_cockpit_empty_workspace(tmp_path, monkeypatch) -> None:
    """Executes main() end-to-end on a clean empty workspace (TONOPLAST_DEMO_MODE=false)."""
    from tonoplast.app.app import get_client, main

    monkeypatch.setenv("DATA_OUTPUT_DIR", str(tmp_path))
    monkeypatch.setenv("TONOPLAST_DB_PATH", ":memory:")
    monkeypatch.setenv("TONOPLAST_DEMO_MODE", "false")
    reset_shared_clients()
    try:
        client = get_client()
        assert client.demo_mode is False
        marts = client.compute_analytical_marts()
        assert len(marts["triage_queue"]) == 0
        assert len(marts["bom_risk_mart"]) == 0
        assert len(marts["inventory_mart"]) == 0
        assert len(marts["ap_reconciliation_mart"]) == 0
        assert marts["financial_roi_mart"]["net_exposure"] == 0.0
        assert marts["financial_roi_mart"]["ap_disputed_cash_amount"] == 0.0
        assert marts["financial_roi_mart"]["estimated_expedite_cost"] == 0.0
        main()
    finally:
        reset_shared_clients()


def test_currency_formatting_and_non_inr_workspace_honesty(tmp_path, monkeypatch) -> None:
    """Verifies USD/compact formatting and ensures unconfigured freight tariffs remain 0.0."""
    from tonoplast.app.app import get_client, main

    usd_ws = WorkspaceConfig(
        facility_name="US Plant-1",
        planner_role="Materials Lead",
        currency_code="USD",
        currency_symbol="$",
        timezone="America/Chicago",
        number_format="auto",
    )
    assert format_currency(52_900_000, workspace=usd_ws) == "$52.90 M"
    assert format_currency(-1_250_000, workspace=usd_ws) == "-$1.25 M"
    assert format_currency(45_000, workspace=usd_ws) == "$45,000"
    assert currency_scale_unit(workspace=usd_ws) == ("M", 1_000_000.0, "$")

    inr_ws = WorkspaceConfig(currency_code="INR", currency_symbol="Rs", number_format="auto")
    assert format_currency(52_900_000, workspace=inr_ws) == "Rs 5.29 Cr"
    assert format_currency(135_000, workspace=inr_ws) == "Rs 1.35 L"
    assert currency_scale_unit(workspace=inr_ws) == ("Cr", 10_000_000.0, "Rs")

    monkeypatch.setenv("DATA_OUTPUT_DIR", str(tmp_path))
    monkeypatch.setenv("TONOPLAST_DB_PATH", ":memory:")
    monkeypatch.setenv("TONOPLAST_DEMO_MODE", "true")
    monkeypatch.setenv("TONOPLAST_CURRENCY_CODE", "USD")
    monkeypatch.delenv("TONOPLAST_CURRENCY_SYMBOL", raising=False)
    monkeypatch.setenv("TONOPLAST_TIMEZONE", "America/New_York")
    monkeypatch.delenv("TONOPLAST_FREIGHT_BASE", raising=False)
    monkeypatch.delenv("TONOPLAST_FREIGHT_PER_KG", raising=False)
    reset_shared_clients()
    try:
        cfg = WorkspaceConfig.from_env()
        assert cfg.currency_symbol == "$"
        assert format_currency(5_000_000) == "$5.00 M"
        client = get_client()
        marts = client.compute_analytical_marts()
        summary = marts["financial_roi_mart"]
        assert summary["estimated_expedite_cost"] == 0.0
        assert "headline_roi_x" not in summary
        assert "avoided_panic_freight_inr" not in summary
        stats = summarize_workspace_metrics(marts, client)
        assert stats["flagged_count"] == 13
        assert stats["total_lines"] == 4
        main()
    finally:
        reset_shared_clients()


def test_public_demo_session_isolation_and_streamlit_entrypoint(tmp_path, monkeypatch) -> None:
    """Public demo mode creates isolated in-memory clients per browser session."""
    import importlib.util
    import streamlit as st
    import tempfile
    from tonoplast.app.app import get_client, main

    entrypoint_path = Path(__file__).resolve().parents[1] / "streamlit_app.py"
    spec = importlib.util.spec_from_file_location("streamlit_app", entrypoint_path)
    assert spec is not None and spec.loader is not None
    streamlit_app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(streamlit_app)

    for env_key in ("TONOPLAST_DEMO_MODE", "TONOPLAST_DB_PATH", "TONOPLAST_PUBLIC_DEMO"):
        monkeypatch.setenv(env_key, "")
        monkeypatch.delenv(env_key, raising=False)
    streamlit_app.configure_public_demo_env()

    created_dirs: list[Path] = []

    def fake_mkdtemp(prefix: str = "tonoplast_demo_") -> str:
        sub = tmp_path / f"{prefix}{len(created_dirs)}"
        sub.mkdir(parents=True, exist_ok=True)
        created_dirs.append(sub)
        return str(sub)

    monkeypatch.setattr(tempfile, "mkdtemp", fake_mkdtemp)
    reset_shared_clients()
    clients = []
    try:
        state_one: dict = {}
        with patch.object(st, "session_state", state_one):
            c1 = get_client()
            clients.append(c1)
            assert c1.demo_mode is True
            assert c1.db_path == ":memory:"
            main()

        state_two: dict = {}
        with patch.object(st, "session_state", state_two):
            c2 = get_client()
            clients.append(c2)
            assert c2 is not c1
            assert c2.data_dir != c1.data_dir
    finally:
        for client in clients:
            client.close()
        reset_shared_clients()
