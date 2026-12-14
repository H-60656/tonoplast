"""Tab 5: Local Integrity Audit Ledger, Table Explorer & Read-Only SQL Console."""

from __future__ import annotations

from pathlib import Path
import re
import pandas as pd
import streamlit as st

import tonoplast.engine as tonoplast_engine
from tonoplast.engine import TonoplastClient

_READONLY_SQL_RE = re.compile(r"^\s*(SELECT|WITH|DESCRIBE|SHOW|EXPLAIN)\b", re.IGNORECASE)
_WRITE_SQL_KEYWORDS_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|COPY|PRAGMA|SET)\b",
    re.IGNORECASE,
)


def render_audit_and_sql_tab(
    client: TonoplastClient,
    marts: dict,
    project_root: Path | None = None,
) -> None:
    """Renders Tab 5: Override Hash Ledger, Read-Only SQL Inspector & Schema Reference."""
    del project_root
    st.subheader("Audit Log & SQL Inspector")
    st.caption(
        "Review recorded manual approvals with sequential local SHA-256 hash verification, "
        "or inspect live DuckDB tables and views directly."
    )

    t_audit, t_sql, t_schema = st.tabs(
        [
            "Local Audit Ledger",
            "Read-Only SQL Console",
            "Schema & Views",
        ]
    )

    with t_audit:
        audit_df, is_valid = client.get_verified_audit_ledger()
        if len(audit_df) == 0:
            st.info(
                "No manual approvals or rollbacks recorded yet. Approve or revert a line in **Tab 1 (Reconciliation Queue)** "
                "to create sequential SHA-256 audit entries."
            )
        else:
            if is_valid:
                st.success(
                    f"Local hash chain verified across {len(audit_df)} recorded override event(s)."
                )
            else:
                st.error("Audit ledger hash mismatch detected between sequential entries.")
            st.dataframe(audit_df, use_container_width=True, hide_index=True)

    with t_sql:
        telemetry = marts.get("telemetry", {}) or {}
        counts = telemetry.get("table_row_counts", {}) or {}
        if counts:
            st.dataframe(
                pd.DataFrame(
                    [{"Table": k, "Rows": v} for k, v in counts.items()]
                ),
                use_container_width=True,
                hide_index=True,
            )

        schema_name = client.sql_schema
        preset_queries = {
            "Quarantined / Flagged Dispatches": f"SELECT asn_line_id, po_number_ref, raw_supplier_sku, resolved_part_num, operational_verdict, revenue_at_risk_net FROM {schema_name}.vw_triage_dispatch_queue LIMIT 50",
            "3-Way AP Discrepancies": f"SELECT invoice_number, po_number_ref, internal_part_num, harmonized_billed_qty, effective_grn_received_qty, po_unit_price, effective_billed_unit_price, disputed_cash_amount, ap_verdict FROM {schema_name}.vw_ap_three_way_reconciliation ORDER BY disputed_cash_amount DESC LIMIT 50",
            "Warehouse True ATP": f"SELECT storage_bin_id, internal_part_num, erp_system_on_hand_qty, wms_physical_counted_qty, phantom_inventory_qty, true_pickable_atp_qty FROM {schema_name}.vw_inventory_true_atp ORDER BY phantom_inventory_qty DESC LIMIT 50",
            "BOM Component Shortages": f"SELECT assembly_line_id, component_part_num, gross_required_qty, harmonized_total_available_qty, true_net_deficit_qty, hours_to_starvation_harmonized FROM {schema_name}.vw_bom_line_starvation_risk ORDER BY true_net_deficit_qty DESC LIMIT 50",
        }
        chosen_preset = st.selectbox("Sample Queries", options=list(preset_queries.keys()))
        sql_text = st.text_area(
            "Read-Only DuckDB Query (SELECT / WITH / DESCRIBE only)",
            value=preset_queries[chosen_preset],
            height=110,
        )
        if st.button("Run Query", type="primary"):
            stripped = sql_text.strip().rstrip(";")
            if not _READONLY_SQL_RE.match(stripped) or _WRITE_SQL_KEYWORDS_RE.search(stripped):
                st.error("Only read-only SELECT, WITH, DESCRIBE, SHOW, or EXPLAIN queries are permitted here.")
            elif client.conn is None:
                st.error("DuckDB connection is not active.")
            else:
                try:
                    res_df = client._fetch_df(stripped)
                    st.caption(f"Returned {len(res_df):,} row(s).")
                    st.dataframe(res_df, use_container_width=True, hide_index=True)
                except Exception as exc:
                    st.error(f"Query failed: {exc}")

    with t_schema:
        sql_dir = Path(tonoplast_engine.__file__).resolve().parent
        with st.expander("Table Definitions (schema.sql)", expanded=False):
            st.code((sql_dir / "schema.sql").read_text(encoding="utf-8"), language="sql")
        with st.expander("Analytical Views (views.sql)", expanded=False):
            st.code((sql_dir / "views.sql").read_text(encoding="utf-8"), language="sql")
