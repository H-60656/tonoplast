"""
CSV and Excel ingestion pipeline with column auto-mapping and schema validation.

Enables plants using Tonoplast Community to upload supplier dispatch sheets (ASN CSV/XLSX),
purchase order exports, warehouse cycle counts, BOMs, item masters, and schedules without
requiring proprietary ERP connectors.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from io import BytesIO
from pathlib import Path
import re
from typing import Any, BinaryIO, Dict, List, Tuple
import pandas as pd


TABLE_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "ASN_LINES_RAW": {
        "required": ["po_number_ref", "raw_supplier_sku", "raw_shipped_qty", "raw_shipped_uom"],
        "defaults": {
            "asn_line_id": lambda i: f"ASN-UPL-{i + 1:05d}",
            "asn_number": lambda i: f"ASN-BATCH-{i + 1:05d}",
            "supplier_id": "UNSPECIFIED",
            "po_line_number_ref": 1,
            "raw_shipment_date": "",
            "raw_eta_date": "",
            "carrier_name": "Standard Carrier",
            "vehicle_lorry_no": "N/A",
            "source_format": "CSV_XLSX_UPLOAD",
            "legacy_etl_status": "PENDING_RECON",
            "anomaly_type": "SUPPLIER_DISPATCH_UPLOAD",
            "ingested_at": lambda _: datetime.now(),
        },
        "aliases": {
            "asn_line_id": ["asn_line_id", "line_id", "dispatch_line_id"],
            "asn_number": ["asn_number", "asn_no", "asn", "dispatch_no", "shipment_id", "waybill"],
            "supplier_id": ["supplier_id", "vendor_id", "vendor_code", "supplier_code"],
            "po_number_ref": ["po_number_ref", "po_number", "po_no", "po", "purchase_order"],
            "po_line_number_ref": ["po_line_number_ref", "po_line", "line_number", "line_no"],
            "raw_supplier_sku": ["raw_supplier_sku", "supplier_sku", "vendor_sku", "part_number", "sku", "item_code"],
            "raw_shipped_qty": ["raw_shipped_qty", "shipped_qty", "qty", "quantity", "dispatch_qty"],
            "raw_shipped_uom": ["raw_shipped_uom", "shipped_uom", "uom", "unit", "pack_unit"],
            "raw_shipment_date": ["raw_shipment_date", "ship_date", "dispatch_date"],
            "raw_eta_date": ["raw_eta_date", "eta_date", "eta", "expected_delivery", "delivery_date"],
            "carrier_name": ["carrier_name", "carrier", "transporter", "logistics_partner"],
            "vehicle_lorry_no": ["vehicle_lorry_no", "vehicle_no", "truck_no", "lorry_no"],
            "source_format": ["source_format", "channel", "format"],
            "legacy_etl_status": ["legacy_etl_status", "erp_status", "etl_status"],
            "anomaly_type": ["anomaly_type", "defect_type", "reason"],
        },
    },
    "ITEM_MASTER": {
        "required": ["internal_part_num", "part_description", "base_uom"],
        "defaults": {
            "part_category": "GENERAL",
            "standard_pack_size_ea": 1.0,
            "unit_weight_kg": 1.0,
            "standard_cost": 0.0,
            "safety_stock_qty": 0.0,
            "planned_lead_time_days": 7.0,
            "criticality_class": "B",
        },
        "aliases": {
            "internal_part_num": ["internal_part_num", "part_num", "part_no", "sku", "material_code", "stock_item"],
            "part_description": ["part_description", "description", "part_name", "material_desc", "item_name"],
            "part_category": ["part_category", "category", "commodity"],
            "base_uom": ["base_uom", "uom", "base_unit", "unit"],
            "standard_pack_size_ea": ["standard_pack_size_ea", "pack_size", "std_pack"],
            "unit_weight_kg": ["unit_weight_kg", "weight_kg", "unit_weight"],
            "standard_cost": ["standard_cost", "standard_cost_inr", "unit_cost", "cost"],
            "safety_stock_qty": ["safety_stock_qty", "safety_stock"],
            "planned_lead_time_days": ["planned_lead_time_days", "lead_time_days", "lead_time"],
            "criticality_class": ["criticality_class", "abc_class", "criticality"],
        },
    },
    "BILL_OF_MATERIALS": {
        "required": ["parent_part_num", "component_part_num", "qty_per_assembly"],
        "defaults": {
            "bom_id": lambda i: f"BOM-UPL-{i + 1:05d}",
            "scrap_allowance_pct": 0.0,
            "bom_level": 1,
            "assembly_station_code": "STN-MAIN",
        },
        "aliases": {
            "bom_id": ["bom_id", "id"],
            "parent_part_num": ["parent_part_num", "parent_sku", "parent_part", "assembly_part"],
            "component_part_num": ["component_part_num", "component_sku", "child_part", "component"],
            "qty_per_assembly": ["qty_per_assembly", "qty_per", "bom_qty", "usage_qty"],
            "scrap_allowance_pct": ["scrap_allowance_pct", "scrap_pct", "scrap"],
            "bom_level": ["bom_level", "level"],
            "assembly_station_code": ["assembly_station_code", "station", "work_center"],
        },
    },
    "PURCHASE_ORDER_LINES": {
        "required": ["po_number", "internal_part_num", "ordered_qty"],
        "defaults": {
            "po_line_id": lambda i: f"PO-UPL-{i + 1:05d}",
            "line_number": 1,
            "supplier_id": "UNSPECIFIED",
            "ordered_uom": "EA",
            "unit_price": 0.0,
            "order_date": None,
            "promised_delivery_date": None,
            "po_line_status": "OPEN",
        },
        "aliases": {
            "po_line_id": ["po_line_id"],
            "po_number": ["po_number", "po_no", "po", "purchasing_document", "purchase_order"],
            "line_number": ["line_number", "po_line", "line_no"],
            "supplier_id": ["supplier_id", "vendor_id", "vendor_name"],
            "internal_part_num": [
                "internal_part_num",
                "part_num",
                "sku",
                "material_code",
                "material",
                "stock_item",
                "item_name",
            ],
            "ordered_qty": ["ordered_qty", "order_qty", "qty", "open_quantity", "quantity_ordered"],
            "ordered_uom": ["ordered_uom", "uom", "unit", "order_unit"],
            "unit_price": ["unit_price", "unit_price_inr", "price"],
            "order_date": ["order_date"],
            "promised_delivery_date": ["promised_delivery_date", "promised_date", "due_date", "delivery_date"],
            "po_line_status": ["po_line_status", "status"],
        },
    },
    "WAREHOUSE_INVENTORY_LEDGER": {
        "required": ["internal_part_num", "wms_physical_counted_qty"],
        "defaults": {
            "ledger_id": lambda i: f"INV-UPL-{i + 1:05d}",
            "facility_code": "PLANT-1-STORE",
            "storage_bin_id": "BIN-DEFAULT",
            "erp_system_on_hand_qty": 0.0,
            "allocated_to_prod_qty": 0.0,
            "quality_hold_qty": 0.0,
            "last_cycle_count_ts": lambda _: datetime.now(),
        },
        "aliases": {
            "ledger_id": ["ledger_id"],
            "facility_code": ["facility_code", "plant", "warehouse"],
            "storage_bin_id": ["storage_bin_id", "bin_id", "bin", "location", "storage_location"],
            "internal_part_num": [
                "internal_part_num",
                "part_num",
                "sku",
                "material_code",
                "material",
                "stock_item",
                "item_name",
            ],
            "erp_system_on_hand_qty": ["erp_system_on_hand_qty", "erp_on_hand", "book_qty"],
            "wms_physical_counted_qty": [
                "wms_physical_counted_qty",
                "physical_qty",
                "wms_qty",
                "counted_qty",
                "unrestricted",
                "closing_balance",
            ],
            "allocated_to_prod_qty": ["allocated_to_prod_qty", "allocated_qty", "reserved_qty"],
            "quality_hold_qty": ["quality_hold_qty", "hold_qty", "quarantine_qty", "in_quality_insp"],
        },
    },
    "PRODUCTION_SCHEDULES": {
        "required": ["assembly_line_id", "parent_part_num", "planned_output_units"],
        "defaults": {
            "schedule_id": lambda i: f"SCH-UPL-{i + 1:04d}",
            "assembly_line_name": lambda i: f"Assembly Line {i + 1}",
            "scheduled_start_ts": lambda _: datetime.now(),
            "scheduled_end_ts": lambda _: datetime.now(),
            "finished_unit_value": 0.0,
            "downtime_burn_rate_hr": 0.0,
            "schedule_status": "SCHEDULED_ACTIVE",
        },
        "aliases": {
            "schedule_id": ["schedule_id"],
            "assembly_line_id": ["assembly_line_id", "line_id", "line"],
            "assembly_line_name": ["assembly_line_name", "line_name"],
            "parent_part_num": ["parent_part_num", "parent_sku", "finished_sku", "product_sku"],
            "planned_output_units": ["planned_output_units", "planned_units", "target_qty"],
            "finished_unit_value": ["finished_unit_value", "finished_unit_value_inr", "unit_value", "sales_price"],
            "downtime_burn_rate_hr": ["downtime_burn_rate_hr", "downtime_burn_rate_inr_hr", "burn_rate_hr", "downtime_cost_hr"],
            "schedule_status": ["schedule_status", "status"],
        },
    },
    "SUPPLIER_MASTER": {
        "required": ["supplier_id", "supplier_name"],
        "defaults": {
            "tier_level": "TIER_2",
            "industrial_cluster": "LOCAL",
            "state_code": "NA",
            "integration_channel": "CSV_UPLOAD",
            "default_date_format": "YYYY-MM-DD",
            "historical_otd_rate": 0.85,
            "avg_lead_time_drift_days": 2.0,
        },
        "aliases": {
            "supplier_id": ["supplier_id", "vendor_id", "vendor_code"],
            "supplier_name": ["supplier_name", "vendor_name", "name"],
            "tier_level": ["tier_level", "tier"],
            "industrial_cluster": ["industrial_cluster", "cluster", "region"],
            "state_code": ["state_code", "state"],
            "integration_channel": ["integration_channel", "channel"],
            "default_date_format": ["default_date_format", "date_format"],
            "historical_otd_rate": ["historical_otd_rate", "otd_rate"],
            "avg_lead_time_drift_days": ["avg_lead_time_drift_days", "lead_time_drift"],
        },
    },
    "SUPPLIER_CATALOG_CROSS_REF": {
        "required": ["supplier_id", "supplier_part_num", "internal_part_num"],
        "defaults": {
            "cross_ref_id": lambda i: f"XREF-UPL-{i + 1:05d}",
            "clean_supplier_part_num": "",
            "mapping_confidence": 0.95,
            "is_active": True,
            "effective_date": lambda _: datetime.now().strftime("%Y-%m-%d"),
        },
        "aliases": {
            "cross_ref_id": ["cross_ref_id"],
            "supplier_id": ["supplier_id", "vendor_id"],
            "supplier_part_num": ["supplier_part_num", "vendor_sku", "raw_supplier_sku"],
            "clean_supplier_part_num": ["clean_supplier_part_num"],
            "internal_part_num": ["internal_part_num", "part_num", "sku"],
            "mapping_confidence": ["mapping_confidence", "confidence"],
            "is_active": ["is_active", "active"],
        },
    },
}

TEMPLATE_TABLE_ORDER: Tuple[str, ...] = (
    "ITEM_MASTER",
    "SUPPLIER_MASTER",
    "SUPPLIER_CATALOG_CROSS_REF",
    "BILL_OF_MATERIALS",
    "WAREHOUSE_INVENTORY_LEDGER",
    "PURCHASE_ORDER_LINES",
    "PRODUCTION_SCHEDULES",
    "ASN_LINES_RAW",
)

TABLE_DESCRIPTIONS: Dict[str, str] = {
    "ITEM_MASTER": "Canonical internal SKUs, base UOMs, standard pack sizes, unit weights, and costs.",
    "SUPPLIER_MASTER": "Vendor directory, tier levels, date formats (DD/MM/YYYY vs MM/DD/YYYY), and OTD baseline.",
    "SUPPLIER_CATALOG_CROSS_REF": "Optional mapping from vendor catalog aliases to canonical internal part numbers.",
    "BILL_OF_MATERIALS": "Single- or multi-level parent-to-component BOM structure with scrap allowance.",
    "WAREHOUSE_INVENTORY_LEDGER": "Physical WMS cycle counts vs ERP book balances, allocations, and QA quarantine holds.",
    "PURCHASE_ORDER_LINES": "Open commercial PO lines used to validate inbound ASN quantities and unit prices.",
    "PRODUCTION_SCHEDULES": "Active production/assembly schedules driving gross burn rate and stoppage exposure.",
    "ASN_LINES_RAW": "Raw inbound supplier dispatch notices (ASNs) queued for SKU/UOM/date harmonization.",
}

_NUMERIC_COLUMNS_BY_TABLE: Dict[str, Tuple[str, ...]] = {
    "ASN_LINES_RAW": ("raw_shipped_qty",),
    "PURCHASE_ORDER_LINES": ("ordered_qty", "unit_price"),
    "PRODUCTION_SCHEDULES": ("planned_output_units", "finished_unit_value", "downtime_burn_rate_hr"),
    "BILL_OF_MATERIALS": ("qty_per_assembly", "scrap_allowance_pct"),
    "ITEM_MASTER": (
        "standard_pack_size_ea",
        "unit_weight_kg",
        "standard_cost",
        "safety_stock_qty",
        "planned_lead_time_days",
    ),
    "SUPPLIER_MASTER": ("historical_otd_rate", "avg_lead_time_drift_days"),
    "SUPPLIER_CATALOG_CROSS_REF": ("mapping_confidence",),
    "WAREHOUSE_INVENTORY_LEDGER": (
        "erp_system_on_hand_qty",
        "wms_physical_counted_qty",
        "allocated_to_prod_qty",
        "quality_hold_qty",
    ),
}

_INT_COLUMNS_BY_TABLE: Dict[str, Tuple[str, ...]] = {
    "ASN_LINES_RAW": ("po_line_number_ref",),
    "PURCHASE_ORDER_LINES": ("line_number",),
    "BILL_OF_MATERIALS": ("bom_level",),
}

_TEMPLATE_EXAMPLE_ROWS: Dict[str, Dict[str, Any]] = {
    "ITEM_MASTER": {
        "internal_part_num": "PART-001",
        "part_description": "Deep Groove Ball Bearing 6204",
        "part_category": "MECHANICAL",
        "base_uom": "EA",
        "standard_pack_size_ea": 100.0,
        "unit_weight_kg": 0.12,
        "standard_cost": 250.0,
        "safety_stock_qty": 500.0,
        "planned_lead_time_days": 7.0,
        "criticality_class": "A",
    },
    "SUPPLIER_MASTER": {
        "supplier_id": "SUP-001",
        "supplier_name": "Precision Components Pvt Ltd",
        "tier_level": "TIER_1",
        "industrial_cluster": "WEST",
        "state_code": "MH",
        "integration_channel": "CSV_UPLOAD",
        "default_date_format": "YYYY-MM-DD",
        "historical_otd_rate": 0.92,
        "avg_lead_time_drift_days": 1.0,
    },
    "SUPPLIER_CATALOG_CROSS_REF": {
        "cross_ref_id": "XREF-0001",
        "supplier_id": "SUP-001",
        "supplier_part_num": "6204ZZ-BOX",
        "clean_supplier_part_num": "6204ZZBOX",
        "internal_part_num": "PART-001",
        "mapping_confidence": 0.98,
        "is_active": True,
    },
    "BILL_OF_MATERIALS": {
        "bom_id": "BOM-0001",
        "parent_part_num": "ASSY-MOTOR-01",
        "component_part_num": "PART-001",
        "qty_per_assembly": 2.0,
        "scrap_allowance_pct": 0.02,
        "bom_level": 1,
        "assembly_station_code": "LINE-1",
    },
    "WAREHOUSE_INVENTORY_LEDGER": {
        "ledger_id": "INV-0001",
        "facility_code": "PLANT-1-STORE",
        "storage_bin_id": "BIN-A01",
        "internal_part_num": "PART-001",
        "erp_system_on_hand_qty": 1000.0,
        "wms_physical_counted_qty": 950.0,
        "allocated_to_prod_qty": 200.0,
        "quality_hold_qty": 50.0,
    },
    "PURCHASE_ORDER_LINES": {
        "po_line_id": "PO-LINE-0001",
        "po_number": "PO-2026-0001",
        "line_number": 1,
        "supplier_id": "SUP-001",
        "internal_part_num": "PART-001",
        "ordered_qty": 1000.0,
        "ordered_uom": "EA",
        "unit_price": 250.0,
        "order_date": "2026-10-01",
        "promised_delivery_date": "2026-10-12",
        "po_line_status": "OPEN",
    },
    "PRODUCTION_SCHEDULES": {
        "schedule_id": "SCH-0001",
        "assembly_line_id": "LINE-1",
        "assembly_line_name": "Main Assembly Line 1",
        "parent_part_num": "ASSY-MOTOR-01",
        "planned_output_units": 500.0,
        "finished_unit_value": 25000.0,
        "downtime_burn_rate_hr": 500000.0,
        "schedule_status": "SCHEDULED_ACTIVE",
    },
    "ASN_LINES_RAW": {
        "asn_line_id": "ASN-LINE-0001",
        "asn_number": "ASN-2026-0001",
        "supplier_id": "SUP-001",
        "po_number_ref": "PO-2026-0001",
        "po_line_number_ref": 1,
        "raw_supplier_sku": "6204ZZ-BOX",
        "raw_shipped_qty": 10.0,
        "raw_shipped_uom": "BOX_100",
        "raw_shipment_date": "2026-10-10",
        "raw_eta_date": "2026-10-12",
        "carrier_name": "BlueDart Freight",
        "vehicle_lorry_no": "MH-12-AB-1234",
        "source_format": "CSV_UPLOAD",
        "legacy_etl_status": "PENDING_RECON",
        "anomaly_type": "SUPPLIER_DISPATCH_UPLOAD",
    },
}


@dataclass
class IngestionReport:
    """Structured result of parsing, mapping, and validating an inbound file."""

    table_name: str
    rows_loaded: int
    mapped_columns: Dict[str, str]
    missing_required: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    dataframe: pd.DataFrame = field(default_factory=pd.DataFrame)

    @property
    def is_valid(self) -> bool:
        return len(self.missing_required) == 0 and self.rows_loaded > 0


def _normalize_header(col: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(col).strip().lower()).strip("_")


def load_tabular_file(source: str | Path | bytes | BinaryIO, filename: str | None = None) -> pd.DataFrame:
    """Loads a CSV or Excel (.xlsx/.xlsm) file into a Pandas DataFrame."""
    name = (filename or (str(source) if isinstance(source, (str, Path)) else "upload.csv")).lower()
    if name.endswith((".xlsx", ".xlsm", ".xls")):
        if isinstance(source, bytes):
            return pd.read_excel(BytesIO(source), engine="openpyxl")
        return pd.read_excel(source, engine="openpyxl")

    if isinstance(source, bytes):
        for enc in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                return pd.read_csv(BytesIO(source), encoding=enc)
            except UnicodeDecodeError:
                continue
        return pd.read_csv(BytesIO(source))

    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(source, encoding=enc)
        except UnicodeDecodeError:
            continue
    return pd.read_csv(source)


def auto_map_columns(
    df: pd.DataFrame,
    target_table: str,
    explicit_mapping: Dict[str, str] | None = None,
) -> Tuple[pd.DataFrame, Dict[str, str]]:
    """Renames input columns to canonical Tonoplast schema columns using aliases and overrides."""
    schema = TABLE_SCHEMAS.get(target_table.upper())
    if not schema:
        raise ValueError(f"Unsupported target table '{target_table}'")

    alias_lookup: dict[str, tuple[str, int]] = {}
    for canonical_col, aliases in schema["aliases"].items():
        alias_lookup[_normalize_header(canonical_col)] = (canonical_col, -1)
        for idx, al in enumerate(aliases):
            norm_al = _normalize_header(al)
            if norm_al not in alias_lookup:
                alias_lookup[norm_al] = (canonical_col, idx)

    rename_map: dict[str, str] = {}
    best_by_canonical: dict[str, tuple[Any, int]] = {}
    for orig_col in df.columns:
        if explicit_mapping and orig_col in explicit_mapping:
            target_col = explicit_mapping[orig_col]
            rename_map[orig_col] = target_col
            best_by_canonical[target_col] = (orig_col, -2)
            continue
        norm = _normalize_header(str(orig_col))
        if norm in alias_lookup:
            target_col, priority = alias_lookup[norm]
            existing = best_by_canonical.get(target_col)
            if existing is None:
                rename_map[orig_col] = target_col
                best_by_canonical[target_col] = (orig_col, priority)
            elif priority < existing[1]:
                del rename_map[existing[0]]
                rename_map[orig_col] = target_col
                best_by_canonical[target_col] = (orig_col, priority)

    mapped_df = df.rename(columns=rename_map).copy()
    return mapped_df, rename_map


def _coerce_numeric_series(series: pd.Series, default: float = 0.0) -> pd.Series:
    return pd.to_numeric(
        series.astype(str).str.replace(",", "", regex=False).str.strip(),
        errors="coerce",
    ).fillna(default)


def validate_and_prepare_table(
    raw_df: pd.DataFrame,
    target_table: str,
    explicit_mapping: Dict[str, str] | None = None,
) -> IngestionReport:
    """Maps columns, checks required fields, populates defaults, and cleans numeric/key types."""
    table_key = target_table.upper()
    if table_key not in TABLE_SCHEMAS:
        raise ValueError(f"Unsupported target table '{target_table}'")

    schema = TABLE_SCHEMAS[table_key]
    non_empty_raw = raw_df.dropna(how="all")
    df, rename_map = auto_map_columns(non_empty_raw, table_key, explicit_mapping=explicit_mapping)
    missing = [col for col in schema["required"] if col not in df.columns]
    warnings: List[str] = []

    if missing:
        return IngestionReport(
            table_name=table_key,
            rows_loaded=0,
            mapped_columns=rename_map,
            missing_required=missing,
            warnings=[f"Missing required column(s): {', '.join(missing)}"],
            dataframe=pd.DataFrame(),
        )

    if len(df) == 0:
        return IngestionReport(
            table_name=table_key,
            rows_loaded=0,
            mapped_columns=rename_map,
            missing_required=[],
            warnings=["Uploaded file contains headers only (0 non-empty data rows)."],
            dataframe=df,
        )

    _DEFAULT_FIELD_WARNINGS: Dict[str, Dict[str, str]] = {
        "ASN_LINES_RAW": {
            "supplier_id": "Column 'supplier_id' omitted — labeled 'UNSPECIFIED'.",
            "raw_eta_date": "Column 'raw_eta_date' omitted — blank ETA dates flagged for review.",
        },
        "ITEM_MASTER": {
            "standard_cost": "Column 'standard_cost' omitted — defaulted to 0.0 (unvalued items excluded from inventory variance cost).",
        },
        "PURCHASE_ORDER_LINES": {
            "unit_price": "Column 'unit_price' omitted — defaulted to 0.0.",
            "promised_delivery_date": "Column 'promised_delivery_date' omitted — left blank.",
        },
        "PRODUCTION_SCHEDULES": {
            "finished_unit_value": "Column 'finished_unit_value' omitted — defaulted to 0.0 (quantity deficits tracked without revenue value).",
            "downtime_burn_rate_hr": "Column 'downtime_burn_rate_hr' omitted — defaulted to 0.0 (hourly downtime cost excluded).",
        },
    }
    table_warnings = _DEFAULT_FIELD_WARNINGS.get(table_key, {})

    for col, default_val in schema["defaults"].items():
        if col not in df.columns:
            if callable(default_val):
                df[col] = [default_val(idx) for idx in range(len(df))]
            else:
                df[col] = default_val
            if col in table_warnings:
                warnings.append(table_warnings[col])
        else:
            if callable(default_val):
                mask = df[col].isna()
                if mask.any():
                    df.loc[mask, col] = [default_val(idx) for idx in range(int(mask.sum()))]
            elif default_val is None:
                pass
            else:
                if df[col].isna().any() and col in table_warnings:
                    warnings.append(table_warnings[col])
                df[col] = df[col].fillna(default_val)

    for num_col in _NUMERIC_COLUMNS_BY_TABLE.get(table_key, ()):
        if num_col in df.columns:
            df[num_col] = _coerce_numeric_series(df[num_col], default=0.0)

    for int_col in _INT_COLUMNS_BY_TABLE.get(table_key, ()):
        if int_col in df.columns:
            df[int_col] = _coerce_numeric_series(df[int_col], default=1.0).astype(int)

    if table_key == "ASN_LINES_RAW":
        df["raw_supplier_sku"] = df["raw_supplier_sku"].astype(str).str.strip()
        df["raw_shipped_uom"] = df["raw_shipped_uom"].astype(str).str.strip().str.upper()
        df["raw_eta_date"] = df["raw_eta_date"].fillna("").astype(str).str.strip()
        df["raw_shipment_date"] = df["raw_shipment_date"].fillna("").astype(str).str.strip()

    if table_key == "SUPPLIER_CATALOG_CROSS_REF":
        clean_mask = df["clean_supplier_part_num"].astype(str).str.strip() == ""
        if clean_mask.any():
            df.loc[clean_mask, "clean_supplier_part_num"] = (
                df.loc[clean_mask, "supplier_part_num"]
                .astype(str)
                .str.upper()
                .str.replace(r"[^A-Z0-9]", "", regex=True)
            )

    if table_key == "WAREHOUSE_INVENTORY_LEDGER":
        if (df["erp_system_on_hand_qty"] == 0).all() and (df["wms_physical_counted_qty"] > 0).any():
            df["erp_system_on_hand_qty"] = df["wms_physical_counted_qty"]
            warnings.append("erp_system_on_hand_qty defaulted to wms_physical_counted_qty.")

    return IngestionReport(
        table_name=table_key,
        rows_loaded=len(df),
        mapped_columns=rename_map,
        missing_required=[],
        warnings=warnings,
        dataframe=df,
    )


def get_template_columns(table_name: str) -> List[str]:
    """Return ordered canonical column names for generating a blank upload template."""
    table_key = table_name.upper()
    if table_key not in TABLE_SCHEMAS:
        raise ValueError(f"Unsupported target table '{table_name}'")
    schema = TABLE_SCHEMAS[table_key]
    ordered: List[str] = []
    for col in (*schema["required"], *schema["aliases"].keys()):
        if col not in ordered:
            ordered.append(col)
    return ordered


def get_template_dataframe(table_name: str, include_example_row: bool = False) -> pd.DataFrame:
    """Build a blank (or 1-row example) DataFrame using canonical template column headers."""
    table_key = table_name.upper()
    cols = get_template_columns(table_key)
    if include_example_row and table_key in _TEMPLATE_EXAMPLE_ROWS:
        example = _TEMPLATE_EXAMPLE_ROWS[table_key]
        row = {col: example.get(col, "") for col in cols}
        return pd.DataFrame([row], columns=cols)
    return pd.DataFrame(columns=cols)


def export_table_template(
    table_name: str,
    fmt: str = "csv",
    include_example_row: bool = False,
) -> Tuple[bytes, str, str]:
    """Serialize a blank or example upload template for one table as CSV or XLSX bytes."""
    table_key = table_name.upper()
    ext = fmt.lower().lstrip(".")
    df = get_template_dataframe(table_key, include_example_row=include_example_row)

    if ext == "csv":
        return (
            df.to_csv(index=False).encode("utf-8"),
            f"{table_key.lower()}_template.csv",
            "text/csv",
        )
    if ext == "xlsx":
        buf = BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name=table_key, index=False)
        return (
            buf.getvalue(),
            f"{table_key.lower()}_template.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    raise ValueError(f"Unsupported template format '{fmt}'. Expected 'csv' or 'xlsx'.")


def export_all_templates_xlsx(include_example_rows: bool = False) -> bytes:
    """Build a multi-sheet XLSX starter workbook covering all 8 Tonoplast ingestion tables."""
    guide_rows = [
        {
            "upload_order": idx + 1,
            "target_table": tbl,
            "required_columns": ", ".join(TABLE_SCHEMAS[tbl]["required"]),
            "purpose": TABLE_DESCRIPTIONS.get(tbl, ""),
        }
        for idx, tbl in enumerate(TEMPLATE_TABLE_ORDER)
    ]
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame(guide_rows).to_excel(writer, sheet_name="00_UPLOAD_GUIDE", index=False)
        for tbl in TEMPLATE_TABLE_ORDER:
            df = get_template_dataframe(tbl, include_example_row=include_example_rows)
            df.to_excel(writer, sheet_name=tbl, index=False)
    return buf.getvalue()
