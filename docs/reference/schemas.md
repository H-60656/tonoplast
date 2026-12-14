# Canonical Schemas & Column Auto-Mapping Reference

Tonoplast normalizes incoming `.csv`, `.xlsx`, and `.xlsm` files via [`src/tonoplast/ingestion/loader.py`](https://github.com/tonoplast-labs/tonoplast/blob/main/src/tonoplast/ingestion/loader.py) before syncing into DuckDB (`src/tonoplast/engine/schema.sql`).

Headers are normalized with lowercase alphanumeric underscores (`re.sub(r"[^a-z0-9]+", "_", col.strip().lower()).strip("_")`), so `"In Quality Insp."` matches `"in_quality_insp"`, `"Purchasing Document"` matches `"purchasing_document"`, and `"Shipped Qty"` matches `"shipped_qty"`. Custom headers can also be mapped interactively in **Tab 3 (Import & Templates)** or via `explicit_mapping` on `POST /api/v1/ingest/{table_name}` without editing `loader.py`.

---

## Recommended Upload Order (`TEMPLATE_TABLE_ORDER`)

| Order | Table | Purpose | Required Columns |
| :---: | :--- | :--- | :--- |
| 1 | `ITEM_MASTER` | Canonical SKUs, base UOMs, pack sizes, weights, costs | `internal_part_num`, `part_description`, `base_uom` |
| 2 | `SUPPLIER_MASTER` | Vendor directory, tier levels, date formats, OTD baseline | `supplier_id`, `supplier_name` |
| 3 | `SUPPLIER_CATALOG_CROSS_REF` | Vendor-SKU-to-internal-part cross-reference table | `supplier_id`, `supplier_part_num`, `internal_part_num` |
| 4 | `BILL_OF_MATERIALS` | Single- or multi-level parent-to-component usages | `parent_part_num`, `component_part_num`, `qty_per_assembly` |
| 5 | `WAREHOUSE_INVENTORY_LEDGER` | Physical WMS cycle counts vs ERP book balances & QA holds | `internal_part_num`, `wms_physical_counted_qty` |
| 6 | `PURCHASE_ORDER_LINES` | Open commercial PO lines used to validate inbound ASNs | `po_number`, `internal_part_num`, `ordered_qty` |
| 7 | `PRODUCTION_SCHEDULES` | Active line schedules driving gross burn & stoppage exposure | `assembly_line_id`, `parent_part_num`, `planned_output_units` |
| 8 | `ASN_LINES_RAW` | Raw inbound supplier dispatch notices queued for harmonization | `po_number_ref`, `raw_supplier_sku`, `raw_shipped_qty`, `raw_shipped_uom` |
| 9 | `SUPPLIER_INVOICES` | Vendor bills audited 3-way against PO rates & GRN receipts | `invoice_number`, `po_number_ref`, `billed_qty`, `billed_unit_price` |

---

## Table Specifications & Built-in Header Aliases

### 1. `ITEM_MASTER`
- **Required:** `internal_part_num`, `part_description`, `base_uom`
- **Defaults:** `part_category="GENERAL"`, `standard_pack_size_ea=1.0`, `unit_weight_kg=1.0`, `standard_cost=0.0`, `safety_stock_qty=0.0`, `planned_lead_time_days=7.0`, `criticality_class="B"`
- **Aliases:**
  - `internal_part_num`: `internal_part_num`, `part_num`, `part_no`, `sku`, `material_code`
  - `part_description`: `part_description`, `description`, `part_name`, `material_desc`
  - `part_category`: `part_category`, `category`, `commodity`
  - `base_uom`: `base_uom`, `uom`, `base_unit`, `unit`
  - `standard_pack_size_ea`: `standard_pack_size_ea`, `pack_size`, `std_pack`
  - `unit_weight_kg`: `unit_weight_kg`, `weight_kg`, `unit_weight`
  - `standard_cost`: `standard_cost`, `standard_cost_inr`, `unit_cost`, `cost`
  - `safety_stock_qty`: `safety_stock_qty`, `safety_stock`
  - `planned_lead_time_days`: `planned_lead_time_days`, `lead_time_days`, `lead_time`
  - `criticality_class`: `criticality_class`, `abc_class`, `criticality`

### 2. `SUPPLIER_MASTER`
- **Required:** `supplier_id`, `supplier_name`
- **Defaults:** `tier_level="TIER_2"`, `industrial_cluster="LOCAL"`, `state_code="NA"`, `integration_channel="CSV_UPLOAD"`, `default_date_format="YYYY-MM-DD"`, `historical_otd_rate=0.85`, `avg_lead_time_drift_days=2.0`
- **Aliases:**
  - `supplier_id`: `supplier_id`, `vendor_id`, `vendor_code`
  - `supplier_name`: `supplier_name`, `vendor_name`, `name`
  - `tier_level`: `tier_level`, `tier`
  - `industrial_cluster`: `industrial_cluster`, `cluster`, `region`
  - `state_code`: `state_code`, `state`
  - `integration_channel`: `integration_channel`, `channel`
  - `default_date_format`: `default_date_format`, `date_format`
  - `historical_otd_rate`: `historical_otd_rate`, `otd_rate`
  - `avg_lead_time_drift_days`: `avg_lead_time_drift_days`, `lead_time_drift`

### 3. `SUPPLIER_CATALOG_CROSS_REF`
- **Required:** `supplier_id`, `supplier_part_num`, `internal_part_num`
- **Defaults:** `cross_ref_id="XREF-UPL-00001..."`, `clean_supplier_part_num` (auto-derived uppercase alphanumeric), `mapping_confidence=0.95`, `is_active=True`, `effective_date` (today `YYYY-MM-DD`)
- **Aliases:**
  - `cross_ref_id`: `cross_ref_id`
  - `supplier_id`: `supplier_id`, `vendor_id`
  - `supplier_part_num`: `supplier_part_num`, `vendor_sku`, `raw_supplier_sku`
  - `clean_supplier_part_num`: `clean_supplier_part_num`
  - `internal_part_num`: `internal_part_num`, `part_num`, `sku`
  - `mapping_confidence`: `mapping_confidence`, `confidence`
  - `is_active`: `is_active`, `active`

### 4. `BILL_OF_MATERIALS`
- **Required:** `parent_part_num`, `component_part_num`, `qty_per_assembly`
- **Defaults:** `bom_id="BOM-UPL-00001..."`, `scrap_allowance_pct=0.0`, `bom_level=1`, `assembly_station_code="STN-MAIN"`
- **Aliases:**
  - `bom_id`: `bom_id`, `id`
  - `parent_part_num`: `parent_part_num`, `parent_sku`, `parent_part`, `assembly_part`
  - `component_part_num`: `component_part_num`, `component_sku`, `child_part`, `component`
  - `qty_per_assembly`: `qty_per_assembly`, `qty_per`, `bom_qty`, `usage_qty`
  - `scrap_allowance_pct`: `scrap_allowance_pct`, `scrap_pct`, `scrap`
  - `bom_level`: `bom_level`, `level`
  - `assembly_station_code`: `assembly_station_code`, `station`, `work_center`

### 5. `WAREHOUSE_INVENTORY_LEDGER` (includes SAP MB52 aliases)
- **Required:** `internal_part_num`, `wms_physical_counted_qty`
- **Defaults:** `ledger_id="INV-UPL-00001..."`, `facility_code="PLANT-1-STORE"`, `storage_bin_id="BIN-DEFAULT"`, `erp_system_on_hand_qty=0.0` (auto-set to `wms_physical_counted_qty` when ERP book is omitted/zero and physical > 0), `allocated_to_prod_qty=0.0`, `quality_hold_qty=0.0`, `last_cycle_count_ts`
- **Stock-Bucket Mode:** `gross_physical` (default: QA hold subtracted from physical count) or `unrestricted_only` (for disjoint ERP exports like SAP MB52 `Unrestricted` + `In Quality Insp.`).
- **Aliases:**
  - `ledger_id`: `ledger_id`
  - `facility_code`: `facility_code`, `plant`, `warehouse`
  - `storage_bin_id`: `storage_bin_id`, `bin_id`, `bin`, `location`, `storage_location`
  - `internal_part_num`: `internal_part_num`, `part_num`, `sku`, `material_code`, `material`
  - `erp_system_on_hand_qty`: `erp_system_on_hand_qty`, `erp_on_hand`, `book_qty`
  - `wms_physical_counted_qty`: `wms_physical_counted_qty`, `physical_qty`, `wms_qty`, `counted_qty`, `unrestricted`
  - `allocated_to_prod_qty`: `allocated_to_prod_qty`, `allocated_qty`, `reserved_qty`
  - `quality_hold_qty`: `quality_hold_qty`, `hold_qty`, `quarantine_qty`, `in_quality_insp`

### 6. `PURCHASE_ORDER_LINES` (includes SAP ME2N aliases)
- **Required:** `po_number`, `internal_part_num`, `ordered_qty`
- **Defaults:** `po_line_id="PO-UPL-00001..."`, `line_number=1`, `supplier_id="UNSPECIFIED"`, `ordered_uom="EA"`, `unit_price=0.0`, `order_date=None`, `promised_delivery_date=None`, `po_line_status="OPEN"`
- **Aliases:**
  - `po_line_id`: `po_line_id`
  - `po_number`: `po_number`, `po_no`, `po`, `purchasing_document`
  - `line_number`: `line_number`, `po_line`, `line_no`
  - `supplier_id`: `supplier_id`, `vendor_id`
  - `internal_part_num`: `internal_part_num`, `part_num`, `sku`, `material_code`, `material`
  - `ordered_qty`: `ordered_qty`, `order_qty`, `qty`, `open_quantity`
  - `ordered_uom`: `ordered_uom`, `uom`, `unit`, `order_unit`
  - `unit_price`: `unit_price`, `unit_price_inr`, `price`
  - `order_date`: `order_date` (`DATE` column — ISO `YYYY-MM-DD`, regional `DD.MM.YYYY` / `DD/MM/YYYY`, or Excel date cells)
  - `promised_delivery_date`: `promised_delivery_date`, `promised_date`, `due_date`, `delivery_date` (`DATE` column — ISO `YYYY-MM-DD`, regional `DD.MM.YYYY` / `DD/MM/YYYY`, or Excel date cells)
  - `po_line_status`: `po_line_status`, `status`

### 7. `PRODUCTION_SCHEDULES`
- **Required:** `assembly_line_id`, `parent_part_num`, `planned_output_units`
- **Defaults:** `schedule_id="SCH-UPL-0001..."`, `assembly_line_name`, `scheduled_start_ts`, `scheduled_end_ts`, `finished_unit_value=0.0`, `downtime_burn_rate_hr=0.0`, `schedule_status="SCHEDULED_ACTIVE"`
- **Aliases:**
  - `schedule_id`: `schedule_id`
  - `assembly_line_id`: `assembly_line_id`, `line_id`, `line`
  - `assembly_line_name`: `assembly_line_name`, `line_name`
  - `parent_part_num`: `parent_part_num`, `parent_sku`, `finished_sku`, `product_sku`
  - `planned_output_units`: `planned_output_units`, `planned_units`, `target_qty`
  - `finished_unit_value`: `finished_unit_value`, `finished_unit_value_inr`, `unit_value`, `sales_price`
  - `downtime_burn_rate_hr`: `downtime_burn_rate_hr`, `downtime_burn_rate_inr_hr`, `burn_rate_hr`, `downtime_cost_hr`
  - `schedule_status`: `schedule_status`, `status`

### 8. `ASN_LINES_RAW`
- **Required:** `po_number_ref`, `raw_supplier_sku`, `raw_shipped_qty`, `raw_shipped_uom`
- **Defaults:** `asn_line_id="ASN-UPL-00001..."`, `asn_number="ASN-BATCH-00001..."`, `supplier_id="UNSPECIFIED"`, `po_line_number_ref=1`, `raw_shipment_date=""`, `raw_eta_date=""`, `carrier_name="Standard Carrier"`, `vehicle_lorry_no="N/A"`, `source_format="CSV_XLSX_UPLOAD"`, `legacy_etl_status="PENDING_RECON"`, `anomaly_type="SUPPLIER_DISPATCH_UPLOAD"`, `ingested_at`
- **Aliases:**
  - `asn_line_id`: `asn_line_id`, `line_id`, `dispatch_line_id`
  - `asn_number`: `asn_number`, `asn_no`, `asn`, `dispatch_no`, `shipment_id`, `waybill`
  - `supplier_id`: `supplier_id`, `vendor_id`, `vendor_code`, `supplier_code`
  - `po_number_ref`: `po_number_ref`, `po_number`, `po_no`, `po`, `purchase_order`
  - `po_line_number_ref`: `po_line_number_ref`, `po_line`, `line_number`, `line_no`
  - `raw_supplier_sku`: `raw_supplier_sku`, `supplier_sku`, `vendor_sku`, `part_number`, `sku`, `item_code`
  - `raw_shipped_qty`: `raw_shipped_qty`, `shipped_qty`, `qty`, `quantity`, `dispatch_qty`
  - `raw_shipped_uom`: `raw_shipped_uom`, `shipped_uom`, `uom`, `unit`, `pack_unit`
  - `raw_shipment_date`: `raw_shipment_date`, `ship_date`, `dispatch_date`
  - `raw_eta_date`: `raw_eta_date`, `eta_date`, `eta`, `expected_delivery`, `delivery_date`
  - `carrier_name`: `carrier_name`, `carrier`, `transporter`, `logistics_partner`
  - `vehicle_lorry_no`: `vehicle_lorry_no`, `vehicle_no`, `truck_no`, `lorry_no`
  - `source_format`: `source_format`, `channel`, `format`
  - `legacy_etl_status`: `legacy_etl_status`, `erp_status`, `etl_status`
  - `anomaly_type`: `anomaly_type`, `defect_type`, `reason`

### 9. `SUPPLIER_INVOICES`
- **Required:** `invoice_number`, `po_number_ref`, `billed_qty`, `billed_unit_price`
- **Defaults:** `invoice_line_id="INV-LINE-00001..."`, `invoice_date=None`, `supplier_id="UNSPECIFIED"`, `po_line_number_ref=1`, `grn_number_ref=""`, `raw_supplier_sku=""`, `billed_uom="EA"`, `billed_line_amount` (auto-derived as `billed_qty * billed_unit_price` when omitted), `grn_received_qty=None` (defaults to harmonized ASN/GRN receipt qty in SQL when omitted), `invoice_status="PENDING_AP_AUDIT"`, `ingested_at`
- **Aliases:**
  - `invoice_line_id`: `invoice_line_id`, `bill_line_id`, `inv_line_id`
  - `invoice_number`: `invoice_number`, `invoice_no`, `inv_no`, `bill_no`, `bill_number`, `vendor_invoice_no`, `document_no`
  - `invoice_date`: `invoice_date`, `bill_date`, `inv_date`, `posting_date`
  - `supplier_id`: `supplier_id`, `vendor_id`, `vendor_code`, `supplier_code`
  - `po_number_ref`: `po_number_ref`, `po_number`, `po_no`, `po`, `purchasing_document`
  - `po_line_number_ref`: `po_line_number_ref`, `po_line`, `line_number`, `line_no`
  - `grn_number_ref`: `grn_number_ref`, `grn_no`, `grn_number`, `receipt_no`, `asn_number`, `asn_no`
  - `raw_supplier_sku`: `raw_supplier_sku`, `supplier_sku`, `vendor_sku`, `part_number`, `sku`, `material`, `item_code`
  - `billed_qty`: `billed_qty`, `invoice_qty`, `invoiced_qty`, `qty`, `quantity`, `billed_quantity`
  - `billed_uom`: `billed_uom`, `uom`, `unit`, `invoice_uom`
  - `billed_unit_price`: `billed_unit_price`, `unit_price`, `invoice_rate`, `rate`, `price`
  - `billed_line_amount`: `billed_line_amount`, `line_amount`, `invoice_amount`, `amount`, `total_amount`, `net_amount`
  - `grn_received_qty`: `grn_received_qty`, `grn_qty`, `received_qty`, `accepted_qty`
  - `invoice_status`: `invoice_status`, `status`, `payment_status`

---

## Internal Engine & Audit Tables

In addition to the 9 ingestion tables above, [`src/tonoplast/engine/schema.sql`](https://github.com/tonoplast-labs/tonoplast/blob/main/src/tonoplast/engine/schema.sql) manages 4 internal DuckDB tables:
- `ASN_PLANNER_OVERRIDES`: Approved SKU/UOM/ETA overrides (`asn_line_id` primary key).
- `AUDIT_LOG_LEDGER`: Sequential SHA-256 hash-chained log (`sha256_hash`, `prev_hash`).
- `SIMULATION_PARAMETERS`: Session-isolated what-if stress test sliders keyed by `session_id`.
- `POLICY_PARAMETERS`: Active workspace planning horizon, contribution margin ratio, and freight parameters.
