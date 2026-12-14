"""Tab 3: CSV/Excel Data Import, Interactive Column Mapper & Starter Templates."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Dict, List, Sequence, Tuple
import pandas as pd
import streamlit as st

from tonoplast.app.theme import COLOR_BRAND_PRIMARY, COLOR_DANGER, COLOR_TEXT_SECONDARY
from tonoplast.engine import TonoplastClient
from tonoplast.ingestion import (
    STOCK_BUCKET_MODES,
    TABLE_DESCRIPTIONS,
    TABLE_SCHEMAS,
    TEMPLATE_TABLE_ORDER,
    build_mapping_profile,
    export_all_templates_xlsx,
    export_table_template,
    get_all_canonical_columns,
    list_excel_sheets,
    load_tabular_file,
    parse_mapping_profile,
    suggest_column_mapping,
    validate_and_prepare_table,
)

UNMAPPED_COLUMN_LABEL = "— Not mapped —"


def build_interactive_explicit_mapping(
    raw_columns: Sequence[str],
    selections: Dict[str, str],
) -> Tuple[Dict[str, str], List[str]]:
    """Convert UI canonical->source dropdown selections into 1-to-1 source->canonical overrides."""
    explicit_mapping: Dict[str, str] = {}
    assigned_sources: Dict[str, List[str]] = {}

    for canon_col, src_col in selections.items():
        if not src_col or src_col == UNMAPPED_COLUMN_LABEL:
            continue
        assigned_sources.setdefault(src_col, []).append(canon_col)
        if len(assigned_sources[src_col]) == 1:
            explicit_mapping[src_col] = canon_col

    dup_errors = [
        f"Source column '{src}' is mapped to multiple target fields ({', '.join(targets)}). Assign each header to at most one field."
        for src, targets in assigned_sources.items()
        if len(targets) > 1
    ]

    for raw_col in raw_columns:
        raw_name = str(raw_col)
        if raw_name not in explicit_mapping:
            explicit_mapping[raw_name] = ""

    return explicit_mapping, dup_errors


def _sample_preview(df: pd.DataFrame, column: str, limit: int = 2) -> str:
    if column not in df.columns:
        return ""
    values: List[str] = []
    for raw_val in df[column].tolist():
        if raw_val is None or pd.isna(raw_val):
            continue
        text = str(raw_val).strip()
        if not text or text.lower() in {"nan", "none", "nat"}:
            continue
        values.append(text[:28])
        if len(values) >= limit:
            break
    return f"e.g. {', '.join(values)}" if values else "(blank values)"


def _pick_default_sheet(sheets: Sequence[str], target_table: str) -> int:
    target_lower = target_table.strip().lower()
    for idx, name in enumerate(sheets):
        if name.strip().lower() == target_lower:
            return idx
    for idx, name in enumerate(sheets):
        if not name.strip().upper().startswith("00_UPLOAD_GUIDE"):
            return idx
    return 0


def _render_mapping_rows(
    *,
    columns_to_render: Sequence[str],
    raw_df: pd.DataFrame,
    raw_cols: Sequence[str],
    suggested: Dict[str, str],
    required_set: set[str],
    key_prefix: str,
) -> Dict[str, str]:
    selections: Dict[str, str] = {}
    options = [UNMAPPED_COLUMN_LABEL, *raw_cols]

    for canon_col in columns_to_render:
        default_src = suggested.get(canon_col, UNMAPPED_COLUMN_LABEL)
        if default_src not in raw_cols:
            default_src = UNMAPPED_COLUMN_LABEL
        default_idx = options.index(default_src)
        is_required = canon_col in required_set

        c_label, c_select, c_sample = st.columns([1.35, 1.45, 1.2], vertical_alignment="center")
        with c_select:
            chosen = st.selectbox(
                f"Map {canon_col}",
                options=options,
                index=default_idx,
                key=f"{key_prefix}_{canon_col}",
                label_visibility="collapsed",
            )
        selections[canon_col] = chosen

        with c_label:
            is_mapped = chosen != UNMAPPED_COLUMN_LABEL
            if is_mapped:
                badge_color = COLOR_BRAND_PRIMARY
                badge_text = "Mapped"
            elif is_required:
                badge_color = COLOR_DANGER
                badge_text = "Required"
            else:
                badge_color = COLOR_TEXT_SECONDARY
                badge_text = "Defaulted"
            st.markdown(
                f"<div style='font-size: 0.85rem;'>"
                f"<code>{canon_col}</code> "
                f"<span style='color: {badge_color}; font-size: 0.72rem; font-weight: 700;'>[{badge_text}]</span>"
                f"</div>",
                unsafe_allow_html=True,
            )

        with c_sample:
            preview = _sample_preview(raw_df, chosen) if chosen != UNMAPPED_COLUMN_LABEL else "Uses schema default"
            st.caption(preview)

    return selections


def render_engine_and_import_tab(
    client: TonoplastClient,
    marts: dict,
    project_root: Path | None = None,
) -> None:
    """Renders Tab 3: Guided CSV/Excel Templates, Interactive Column Mapper & Ingestion."""
    del marts, project_root
    st.subheader("Import Data & Starter Templates")
    st.caption(
        "Upload any CSV or Excel spreadsheet. Tonoplast auto-detects common ERP headers (SAP, Tally, Zoho, Odoo) "
        "and lets you map custom columns interactively before importing."
    )

    c_opt, c_dl_all, c_clear = st.columns([1.5, 1.3, 0.9], vertical_alignment="center")
    with c_opt:
        include_examples = st.checkbox(
            "Include 1 sample row in downloaded templates",
            value=True,
            key="template_include_examples",
        )
    with c_dl_all:
        starter_xlsx = export_all_templates_xlsx(include_example_rows=include_examples)
        st.download_button(
            "Download Starter Workbook (.xlsx)",
            data=starter_xlsx,
            file_name="tonoplast_starter_templates.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key="download_starter_templates_all",
        )
    with c_clear:
        if st.button("Clear Workspace", use_container_width=True, key="import_clear_btn"):
            client.clear_workspace(delete_csvs=True)
            st.success("Workspace reset to empty schema.")
            st.rerun()

    checklist_rows = []
    for idx, tbl in enumerate(TEMPLATE_TABLE_ORDER, start=1):
        row_cnt = len(client.tables.get(tbl, ()))
        checklist_rows.append(
            {
                "Order": idx,
                "Table": tbl,
                "Loaded Rows": row_cnt,
                "Required Columns": ", ".join(TABLE_SCHEMAS[tbl]["required"]),
                "Description": TABLE_DESCRIPTIONS.get(tbl, ""),
            }
        )
    with st.expander("Workspace Table Checklist & Upload Order", expanded=True):
        st.dataframe(pd.DataFrame(checklist_rows), use_container_width=True, hide_index=True)

    st.markdown("---")
    target_table = st.selectbox(
        "Target Table for Upload or Template Download",
        options=list(TEMPLATE_TABLE_ORDER),
        index=len(TEMPLATE_TABLE_ORDER) - 1,
        key="import_target_table",
    )
    req_cols = ", ".join(TABLE_SCHEMAS[target_table]["required"])
    st.info(
        f"**{target_table}** — {TABLE_DESCRIPTIONS.get(target_table, '')}\n\n"
        f"Required columns: `{req_cols}`"
    )

    dl1, dl2 = st.columns(2)
    csv_bytes, csv_name, csv_mime = export_table_template(
        target_table,
        fmt="csv",
        include_example_row=include_examples,
    )
    xlsx_bytes, xlsx_name, xlsx_mime = export_table_template(
        target_table,
        fmt="xlsx",
        include_example_row=include_examples,
    )
    with dl1:
        st.download_button(
            f"Download {target_table} (.csv)",
            data=csv_bytes,
            file_name=csv_name,
            mime=csv_mime,
            use_container_width=True,
        )
    with dl2:
        st.download_button(
            f"Download {target_table} (.xlsx)",
            data=xlsx_bytes,
            file_name=xlsx_name,
            mime=xlsx_mime,
            use_container_width=True,
        )

    uploaded = st.file_uploader(
        "Upload CSV or Excel File",
        type=["csv", "xlsx", "xlsm"],
        key=f"uploader_{target_table}",
    )
    if uploaded is None:
        return

    try:
        raw_bytes = uploaded.getvalue()
        file_digest = hashlib.sha256(raw_bytes).hexdigest()[:12]
        sheets = list_excel_sheets(raw_bytes, filename=uploaded.name)
        selected_sheet: str | int = 0
        sheet_sig = "csv"
        if len(sheets) > 1:
            default_sheet_idx = _pick_default_sheet(sheets, target_table)
            selected_sheet = st.selectbox(
                "Worksheet to Import",
                options=sheets,
                index=default_sheet_idx,
                key=f"sheet_{target_table}_{file_digest}",
            )
            sheet_sig = hashlib.sha256(str(selected_sheet).encode("utf-8")).hexdigest()[:8]
        elif len(sheets) == 1:
            selected_sheet = sheets[0]
            sheet_sig = hashlib.sha256(str(selected_sheet).encode("utf-8")).hexdigest()[:8]

        raw_df = load_tabular_file(raw_bytes, filename=uploaded.name, sheet_name=selected_sheet)
    except Exception as exc:
        st.error(f"Could not read file: {exc}")
        return

    if len(raw_df.columns) == 0:
        st.error("Uploaded spreadsheet contains no columns.")
        return

    raw_cols = [str(c) for c in raw_df.columns]
    st.caption(f"Detected **{len(raw_df):,}** row(s) and **{len(raw_cols)}** column(s) in `{uploaded.name}`.")

    loaded_profile_map: Dict[str, str] | None = None
    loaded_bucket_mode = "gross_physical"
    loaded_date_fmt = "DD/MM/YYYY"
    profile_sig = "auto"

    with st.expander("Load Saved Mapping Profile (.json)", expanded=False):
        profile_upload = st.file_uploader(
            "Upload Mapping Profile (.json)",
            type=["json"],
            key=f"profile_upload_{target_table}_{file_digest}",
        )
        if profile_upload is not None:
            try:
                profile_bytes = profile_upload.getvalue()
                parsed_profile = parse_mapping_profile(profile_bytes, target_table=target_table)
                loaded_profile_map = parsed_profile["explicit_mapping"]
                loaded_bucket_mode = parsed_profile.get("stock_bucket_mode", "gross_physical")
                loaded_date_fmt = parsed_profile.get("date_format", "DD/MM/YYYY")
                profile_sig = hashlib.sha256(profile_bytes).hexdigest()[:8]
                st.success(f"Applied saved mapping profile '{profile_upload.name}'.")
            except Exception as exc:
                st.error(f"Invalid mapping profile: {exc}")

    suggested = suggest_column_mapping(raw_df, target_table, explicit_mapping=loaded_profile_map)
    required_cols = list(TABLE_SCHEMAS[target_table]["required"])
    required_set = set(required_cols)
    all_canon_cols = get_all_canonical_columns(target_table)
    optional_cols = [c for c in all_canon_cols if c not in required_set]
    key_prefix = f"colmap_{target_table}_{file_digest}_{sheet_sig}_{profile_sig}"

    st.markdown("#### Column Mapping")
    st.caption("Confirm auto-detected matches or pick custom column headers from your file.")
    req_selections = _render_mapping_rows(
        columns_to_render=required_cols,
        raw_df=raw_df,
        raw_cols=raw_cols,
        suggested=suggested,
        required_set=required_set,
        key_prefix=key_prefix,
    )

    mapped_opt_initial = sum(1 for col in optional_cols if col in suggested)
    with st.expander(f"Optional Columns ({mapped_opt_initial}/{len(optional_cols)} auto-mapped)", expanded=False):
        opt_selections = _render_mapping_rows(
            columns_to_render=optional_cols,
            raw_df=raw_df,
            raw_cols=raw_cols,
            suggested=suggested,
            required_set=required_set,
            key_prefix=key_prefix,
        )

    all_selections = {**req_selections, **opt_selections}
    explicit_mapping, dup_errors = build_interactive_explicit_mapping(raw_cols, all_selections)

    stock_bucket_mode = loaded_bucket_mode
    date_format = loaded_date_fmt

    if target_table == "WAREHOUSE_INVENTORY_LEDGER":
        bucket_keys = list(STOCK_BUCKET_MODES.keys())
        default_bucket_idx = bucket_keys.index(loaded_bucket_mode) if loaded_bucket_mode in bucket_keys else 0
        if any("unrestricted" in col.strip().lower() for col in raw_cols):
            st.caption(
                "Tip: Detected an `Unrestricted` column header. Select **Unrestricted Stock Only** if QA holds "
                "are reported in a separate bucket (e.g. SAP MB52) rather than subtracted from physical total."
            )
        stock_bucket_mode = st.radio(
            "Inventory Stock-Bucket Mode",
            options=bucket_keys,
            index=default_bucket_idx,
            format_func=lambda k: STOCK_BUCKET_MODES[k],
            key=f"bucket_mode_{target_table}_{file_digest}_{profile_sig}",
        )

    if target_table in ("PURCHASE_ORDER_LINES", "SUPPLIER_CATALOG_CROSS_REF"):
        date_options = ["DD/MM/YYYY", "MM/DD/YYYY"]
        default_date_idx = date_options.index(loaded_date_fmt) if loaded_date_fmt in date_options else 0
        date_format = st.selectbox(
            "Ambiguous Numeric Date Order (e.g. 05/06/2026)",
            options=date_options,
            index=default_date_idx,
            key=f"date_fmt_{target_table}_{file_digest}_{profile_sig}",
        )

    profile_json = build_mapping_profile(
        target_table,
        explicit_mapping,
        stock_bucket_mode=stock_bucket_mode,
        date_format=date_format,
    )
    st.download_button(
        "Download Mapping Profile (.json)",
        data=profile_json.encode("utf-8"),
        file_name=f"{target_table.lower()}_mapping_profile.json",
        mime="application/json",
        key=f"dl_profile_{target_table}_{file_digest}",
    )

    if dup_errors:
        for err in dup_errors:
            st.error(err)
        return

    try:
        report = validate_and_prepare_table(
            raw_df,
            target_table=target_table,
            explicit_mapping=explicit_mapping,
            stock_bucket_mode=stock_bucket_mode,
            date_format=date_format,
        )
    except Exception as exc:
        st.error(f"Validation failed: {exc}")
        return

    if not report.is_valid:
        msg = (
            f"Map required column(s) above before importing: {', '.join(report.missing_required)}."
            if report.missing_required
            else (report.warnings[0] if report.warnings else "File contains zero valid data rows.")
        )
        st.error(msg)
        return

    st.success(f"Validated {report.rows_loaded:,} row(s) for `{report.table_name}`.")
    for warn_msg in report.warnings:
        st.warning(warn_msg)
    st.dataframe(report.dataframe.head(25), use_container_width=True, hide_index=True)
    if st.button(
        f"Import {report.rows_loaded:,} Rows into {report.table_name}",
        type="primary",
        key=f"import_btn_{target_table}_{file_digest}",
    ):
        count = client.ingest_table(report.table_name, report.dataframe)
        st.success(f"Imported {count:,} rows into `{client.schema}.{report.table_name}`.")
        st.rerun()
