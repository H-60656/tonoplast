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


def test_desktop_workspace_persistence_and_launcher(tmp_path, monkeypatch) -> None:
    """Verifies persistent desktop workspaces, frozen path helpers, and launcher args."""
    from tonoplast.cli import build_parser
    from tonoplast.desktop.launcher import build_desktop_parser, build_server_command, find_free_port
    from tonoplast.desktop.workspaces import (
        create_workspace,
        get_active_workspace_slug,
        list_workspaces,
        resolve_workspace_paths,
        sanitize_workspace_slug,
        set_active_workspace_slug,
    )
    from tonoplast.engine.paths import resolve_asset_path

    assert sanitize_workspace_slug("Chakan Plant #1") == "chakan-plant-1"
    assert sanitize_workspace_slug("../escape") == "escape"
    assert sanitize_workspace_slug("") == "default"

    home = tmp_path / "tonoplast_home"
    ws_default = resolve_workspace_paths(base_dir=home, create=True)
    assert ws_default.slug == "default"
    assert ws_default.raw_dir.is_dir()
    assert ws_default.db_path.name == "tonoplast_db.duckdb"

    ws_plant = create_workspace("Pune Stamping Unit", base_dir=home)
    assert ws_plant.slug == "pune-stamping-unit"
    assert ws_plant.display_name == "Pune Stamping Unit"
    set_active_workspace_slug(ws_plant.slug, base_dir=home)
    assert get_active_workspace_slug(base_dir=home) == "pune-stamping-unit"

    listed = {ws.slug for ws in list_workspaces(base_dir=home)}
    assert {"default", "pune-stamping-unit"}.issubset(listed)

    logo = resolve_asset_path("logo.png")
    assert logo.exists()

    port = find_free_port("127.0.0.1")
    assert 1024 <= port <= 65535

    cmd = build_server_command(
        data_dir=ws_plant.raw_dir,
        db_path=ws_plant.db_path,
        host="127.0.0.1",
        api_port=8123,
        ui_port=8523,
        demo_mode=False,
        enable_api=True,
    )
    assert cmd[:4] == [cmd[0], "-m", "tonoplast.cli", "serve"]
    assert "--demo" not in cmd

    cli_args = build_parser().parse_args(["desktop", "--workspace", "Pune", "--browser", "--no-api"])
    assert cli_args.command == "desktop"
    assert cli_args.workspace == "Pune"
    assert cli_args.browser is True
    assert cli_args.no_api is True

    desktop_args = build_desktop_parser().parse_args(["--workspace", "Chakan", "--demo"])
    assert desktop_args.workspace == "Chakan"
    assert desktop_args.demo is True

    # Ensure Desktop Mode sidebar renders safely on clean empty workspace
    from tonoplast.app.app import get_client, main

    monkeypatch.setenv("TONOPLAST_HOME", str(home))
    monkeypatch.setenv("TONOPLAST_DESKTOP_MODE", "true")
    monkeypatch.setenv("DATA_OUTPUT_DIR", str(ws_plant.raw_dir))
    monkeypatch.setenv("TONOPLAST_DB_PATH", ":memory:")
    monkeypatch.setenv("TONOPLAST_DEMO_MODE", "false")
    reset_shared_clients()
    try:
        client = get_client()
        assert client.demo_mode is False
        main()
    finally:
        reset_shared_clients()
