"""Tab 6: 3-Way Accounts Payable Reconciliation (PO <-> ASN/GRN <-> Supplier Invoice)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from tonoplast.app.theme import (
    COLOR_CHART_ACCENT,
    COLOR_CHART_PRIMARY,
    COLOR_CHART_SECONDARY,
    COLOR_TEXT_SECONDARY,
    apply_tonoplast_theme,
    format_currency,
    safe_float,
)
from tonoplast.engine import TonoplastClient

AP_VERDICT_LABELS = {
    "DUPLICATE_INVOICE": "Duplicate Invoice",
    "RATE_ABOVE_PO": "Rate Overcharge vs PO",
    "INVOICE_EXCEEDS_GRN": "Billed Exceeds GRN",
    "UNMATCHED_PO": "Unmatched PO",
    "SHORT_DELIVERY_VARIANCE": "Short Delivery (PO Open)",
    "CLEAN_3WAY_MATCH": "Clean 3-Way Match",
}


def _format_ap_verdict(verdict: str) -> str:
    return AP_VERDICT_LABELS.get(verdict, verdict)


def render_ap_reconciliation_tab(client: TonoplastClient, marts: dict) -> None:
    """Renders Tab 6: Pre-payment 3-Way AP overcharge, duplicate-bill, and GRN variance audit."""
    st.subheader("3-Way AP Cash Defense (PO ↔ ASN/GRN ↔ Invoice)")
    st.caption(
        "Cross-checks supplier invoices against Purchase Order rates and harmonized ASN/GRN receipts "
        "to block duplicate bills, rate inflation, and over-billing before payment release."
    )

    ap_df: pd.DataFrame = marts.get("ap_reconciliation_mart", pd.DataFrame()).copy()
    ap_summary: dict = marts.get("ap_summary", {}) or {}

    if len(ap_df) == 0:
        st.info(
            "No supplier invoices loaded yet. Upload a vendor bill export to `SUPPLIER_INVOICES` in "
            "**Tab 3 (Import & Templates)**, or load the sample manufacturing dataset below to inspect "
            "3-way AP discrepancy detection."
        )
        if st.button("Load Sample Plant & AP Dataset", type="primary", key="ap_load_demo_btn"):
            client.load_demo_dataset(extra_asns=480)
            st.rerun()
        return

    for num_col in (
        "harmonized_billed_qty",
        "effective_grn_received_qty",
        "po_ordered_qty",
        "po_unit_price",
        "effective_billed_unit_price",
        "billed_line_amount",
        "qty_overbill_amount",
        "rate_overcharge_amount",
        "disputed_cash_amount",
        "approved_payable_amount",
        "short_delivery_qty",
    ):
        if num_col in ap_df.columns:
            ap_df[num_col] = pd.to_numeric(ap_df[num_col], errors="coerce").fillna(0.0)

    total_billed = safe_float(ap_summary.get("total_billed_amount", ap_df["billed_line_amount"].sum()))
    disputed_cash = safe_float(ap_summary.get("disputed_cash_amount", ap_df["disputed_cash_amount"].sum()))
    approved_payable = safe_float(ap_summary.get("approved_payable_amount", ap_df["approved_payable_amount"].sum()))
    flagged_cnt = int(ap_summary.get("flagged_invoice_count", (ap_df["ap_verdict"] != "CLEAN_3WAY_MATCH").sum()))

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Invoices Billed", format_currency(total_billed), f"{len(ap_df):,} Line(s) Audited")
    k2.metric(
        "Blocked Cash Leak",
        format_currency(disputed_cash),
        f"{flagged_cnt:,} Flagged Line(s)",
        delta_color="inverse" if disputed_cash > 0 else "off",
    )
    k3.metric("Approved Clean Payable", format_currency(approved_payable), "Safe to Release")
    k4.metric(
        "Rate vs Qty Overcharges",
        format_currency(safe_float(ap_summary.get("rate_overcharge_amount", 0.0))),
        f"Qty Overbill: {format_currency(safe_float(ap_summary.get('qty_overbill_amount', 0.0)))}",
    )

    c_filter, c_csv, c_xlsx = st.columns([1.8, 0.7, 0.7], vertical_alignment="center")
    with c_filter:
        opt_all = f"All Invoices ({len(ap_df)})"
        opt_disputed = f"Disputed Cash ({int((ap_df['disputed_cash_amount'] > 0).sum())})"
        opt_flagged = f"All Exceptions ({flagged_cnt})"
        filter_choice = st.radio(
            "Filter AP Lines",
            [opt_all, opt_disputed, opt_flagged],
            horizontal=True,
            label_visibility="collapsed",
            key="ap_filter_radio",
        )
    if filter_choice == opt_disputed:
        view_df = ap_df[ap_df["disputed_cash_amount"] > 0].copy()
    elif filter_choice == opt_flagged:
        view_df = ap_df[ap_df["ap_verdict"] != "CLEAN_3WAY_MATCH"].copy()
    else:
        view_df = ap_df.copy()

    dispute_export_df = ap_df[ap_df["ap_verdict"] != "CLEAN_3WAY_MATCH"].copy()
    with c_csv:
        st.download_button(
            "AP Dispute Pack (.csv)",
            data=dispute_export_df.to_csv(index=False).encode("utf-8"),
            file_name="tonoplast_ap_dispute_pack.csv",
            mime="text/csv",
            use_container_width=True,
            key="ap_export_csv_btn",
        )
    with c_xlsx:
        st.download_button(
            "Full Audit (.xlsx)",
            data=client.export_reconciliation_workbook(),
            file_name="tonoplast_reconciliation_pack.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key="ap_export_xlsx_btn",
        )

    leak_rows = ap_df[ap_df["disputed_cash_amount"] > 0]
    if len(leak_rows) > 0:
        grouped = (
            leak_rows.groupby("ap_verdict", as_index=False)["disputed_cash_amount"]
            .sum()
            .sort_values("disputed_cash_amount", ascending=True)
        )
        fig = go.Figure(
            go.Bar(
                y=[_format_ap_verdict(str(v)) for v in grouped["ap_verdict"]],
                x=grouped["disputed_cash_amount"],
                orientation="h",
                marker_color=[
                    COLOR_CHART_ACCENT if v in {"DUPLICATE_INVOICE", "RATE_ABOVE_PO", "INVOICE_EXCEEDS_GRN"} else COLOR_CHART_SECONDARY
                    for v in grouped["ap_verdict"]
                ],
                text=[format_currency(x) for x in grouped["disputed_cash_amount"]],
                textposition="auto",
            )
        )
        fig = apply_tonoplast_theme(fig, height=250)
        fig.update_layout(
            title="Blocked Pre-Payment Cash Leak by Discrepancy Type",
            showlegend=False,
            xaxis_title="Disputed Cash Blocked",
            yaxis_title="",
        )
        st.plotly_chart(fig, use_container_width=True)

    if len(view_df) == 0:
        st.info("No invoice lines match the selected filter.")
        return

    display_df = pd.DataFrame(
        {
            "Verdict": [_format_ap_verdict(str(v)) for v in view_df["ap_verdict"]],
            "Invoice #": view_df["invoice_number"],
            "PO #": view_df["po_number_ref"],
            "Supplier": view_df["supplier_name"],
            "SKU": view_df["internal_part_num"].fillna(view_df["raw_supplier_sku"]),
            "Billed (Norm)": [
                f"{safe_float(r['harmonized_billed_qty']):,.1f} {r['canonical_uom']}"
                for _, r in view_df.iterrows()
            ],
            "GRN Qty": [
                f"{safe_float(r['effective_grn_received_qty']):,.1f} {r['canonical_uom']}"
                for _, r in view_df.iterrows()
            ],
            "PO Rate": [format_currency(safe_float(x)) if safe_float(x) > 0 else "—" for x in view_df["po_unit_price"]],
            "Billed Rate": [format_currency(safe_float(x)) for x in view_df["effective_billed_unit_price"]],
            "Billed Total": [format_currency(safe_float(x)) for x in view_df["billed_line_amount"]],
            "Blocked Cash": [format_currency(safe_float(x)) for x in view_df["disputed_cash_amount"]],
            "Approved Pay": [format_currency(safe_float(x)) for x in view_df["approved_payable_amount"]],
        }
    )
    st.dataframe(display_df, use_container_width=True, hide_index=True)

    with st.expander("Line-Level Variance Breakdown (Rate vs Qty vs Short Delivery)", expanded=False):
        st.caption(
            f"All billed UOMs (`BOX_100`, `BAG_250`, `BOX_200`, `MT`) are normalized to canonical `ITEM_MASTER` / PO units "
            f"before comparing rates and GRN receipts."
        )
        detail_df = pd.DataFrame(
            {
                "Invoice Line": view_df["invoice_line_id"],
                "Invoice #": view_df["invoice_number"],
                "Raw Qty / UOM": [
                    f"{safe_float(r['billed_qty']):,.2f} {r['billed_uom']}" for _, r in view_df.iterrows()
                ],
                "Rate Overcharge": [format_currency(safe_float(x)) for x in view_df["rate_overcharge_amount"]],
                "Qty Overbill": [format_currency(safe_float(x)) for x in view_df["qty_overbill_amount"]],
                "Short Delivery Qty": [f"{safe_float(x):,.1f}" for x in view_df["short_delivery_qty"]],
                "GRN / ASN Ref": view_df["grn_number_ref"].fillna(""),
            }
        )
        st.dataframe(detail_df, use_container_width=True, hide_index=True)
