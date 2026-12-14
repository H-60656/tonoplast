-- Tonoplast Portable Analytical Schema (DuckDB / Standard SQL)
-- Target Schema: tonoplast

CREATE SCHEMA IF NOT EXISTS tonoplast;

-- 1. Supplier Registry
CREATE OR REPLACE TABLE tonoplast.SUPPLIER_MASTER (
    supplier_id               VARCHAR NOT NULL PRIMARY KEY,
    supplier_name             VARCHAR NOT NULL,
    tier_level                VARCHAR NOT NULL,
    industrial_cluster        VARCHAR NOT NULL,
    state_code                VARCHAR NOT NULL,
    integration_channel       VARCHAR NOT NULL,
    default_date_format       VARCHAR NOT NULL,
    historical_otd_rate       DOUBLE NOT NULL,
    avg_lead_time_drift_days  DOUBLE NOT NULL
);

-- 2. Internal Material Master
CREATE OR REPLACE TABLE tonoplast.ITEM_MASTER (
    internal_part_num         VARCHAR NOT NULL PRIMARY KEY,
    part_description          VARCHAR NOT NULL,
    part_category             VARCHAR NOT NULL,
    base_uom                  VARCHAR NOT NULL,
    standard_pack_size_ea     DOUBLE NOT NULL,
    unit_weight_kg            DOUBLE NOT NULL,
    standard_cost             DOUBLE NOT NULL,
    safety_stock_qty          DOUBLE NOT NULL,
    planned_lead_time_days    DOUBLE NOT NULL,
    criticality_class         VARCHAR NOT NULL
);

-- 3. Multi-Level Bill of Materials
CREATE OR REPLACE TABLE tonoplast.BILL_OF_MATERIALS (
    bom_id                    VARCHAR NOT NULL PRIMARY KEY,
    parent_part_num           VARCHAR NOT NULL,
    component_part_num        VARCHAR NOT NULL,
    qty_per_assembly          DOUBLE NOT NULL,
    scrap_allowance_pct       DOUBLE NOT NULL,
    bom_level                 INTEGER NOT NULL,
    assembly_station_code     VARCHAR NOT NULL
);

-- 4. Commercial Purchase Orders
CREATE OR REPLACE TABLE tonoplast.PURCHASE_ORDER_LINES (
    po_line_id                VARCHAR NOT NULL PRIMARY KEY,
    po_number                 VARCHAR NOT NULL,
    line_number               INTEGER NOT NULL,
    supplier_id               VARCHAR NOT NULL,
    internal_part_num         VARCHAR NOT NULL,
    ordered_qty               DOUBLE NOT NULL,
    ordered_uom               VARCHAR NOT NULL,
    unit_price                DOUBLE NOT NULL,
    order_date                DATE,
    promised_delivery_date    DATE,
    po_line_status            VARCHAR NOT NULL
);

-- 5. Inbound Supplier Advance Shipping Notices
CREATE OR REPLACE TABLE tonoplast.ASN_LINES_RAW (
    asn_line_id               VARCHAR NOT NULL PRIMARY KEY,
    asn_number                VARCHAR NOT NULL,
    supplier_id               VARCHAR NOT NULL,
    po_number_ref             VARCHAR NOT NULL,
    po_line_number_ref        INTEGER,
    raw_supplier_sku          VARCHAR NOT NULL,
    raw_shipped_qty           DOUBLE NOT NULL,
    raw_shipped_uom           VARCHAR NOT NULL,
    raw_shipment_date         VARCHAR NOT NULL,
    raw_eta_date              VARCHAR NOT NULL,
    carrier_name              VARCHAR NOT NULL,
    vehicle_lorry_no          VARCHAR NOT NULL,
    source_format             VARCHAR NOT NULL,
    legacy_etl_status         VARCHAR NOT NULL,
    anomaly_type              VARCHAR NOT NULL,
    ingested_at               TIMESTAMP NOT NULL
);

-- 6. Warehouse Inventory Ledger
CREATE OR REPLACE TABLE tonoplast.WAREHOUSE_INVENTORY_LEDGER (
    ledger_id                 VARCHAR NOT NULL PRIMARY KEY,
    facility_code             VARCHAR NOT NULL,
    storage_bin_id            VARCHAR NOT NULL,
    internal_part_num         VARCHAR NOT NULL,
    erp_system_on_hand_qty    DOUBLE NOT NULL,
    wms_physical_counted_qty  DOUBLE NOT NULL,
    allocated_to_prod_qty     DOUBLE NOT NULL,
    quality_hold_qty          DOUBLE NOT NULL,
    last_cycle_count_ts       TIMESTAMP NOT NULL
);

-- 7. Plant Production Schedules
CREATE OR REPLACE TABLE tonoplast.PRODUCTION_SCHEDULES (
    schedule_id               VARCHAR NOT NULL PRIMARY KEY,
    assembly_line_id          VARCHAR NOT NULL,
    assembly_line_name        VARCHAR NOT NULL,
    parent_part_num           VARCHAR NOT NULL,
    scheduled_start_ts        TIMESTAMP NOT NULL,
    scheduled_end_ts          TIMESTAMP NOT NULL,
    planned_output_units      DOUBLE NOT NULL,
    finished_unit_value       DOUBLE NOT NULL,
    downtime_burn_rate_hr     DOUBLE NOT NULL,
    schedule_status           VARCHAR NOT NULL
);

-- 8. Planner Resolution Overrides
CREATE OR REPLACE TABLE tonoplast.ASN_PLANNER_OVERRIDES (
    asn_line_id               VARCHAR NOT NULL PRIMARY KEY,
    resolved_part_num         VARCHAR NOT NULL,
    normalized_qty            DOUBLE NOT NULL,
    normalized_uom            VARCHAR NOT NULL,
    normalized_eta_date       DATE NOT NULL,
    resolution_action         VARCHAR NOT NULL,
    resolved_by               VARCHAR NOT NULL,
    resolved_at               TIMESTAMP NOT NULL
);

-- 9. Cryptographic SHA-256 Audit Ledger
CREATE OR REPLACE TABLE tonoplast.AUDIT_LOG_LEDGER (
    event_id                  VARCHAR NOT NULL PRIMARY KEY,
    event_type                VARCHAR NOT NULL,
    asn_line_id               VARCHAR,
    resolved_part_num         VARCHAR,
    normalized_qty            DOUBLE,
    normalized_uom            VARCHAR,
    action                    VARCHAR,
    operator_id               VARCHAR,
    timestamp                 VARCHAR,
    sha256_hash               VARCHAR NOT NULL,
    prev_hash                 VARCHAR NOT NULL
);

-- 10. Supplier Catalog Cross-Reference Master
CREATE OR REPLACE TABLE tonoplast.SUPPLIER_CATALOG_CROSS_REF (
    cross_ref_id              VARCHAR NOT NULL PRIMARY KEY,
    supplier_id               VARCHAR NOT NULL,
    supplier_part_num         VARCHAR NOT NULL,
    clean_supplier_part_num   VARCHAR NOT NULL,
    internal_part_num         VARCHAR NOT NULL,
    mapping_confidence        DOUBLE NOT NULL,
    is_active                 BOOLEAN NOT NULL,
    effective_date            DATE NOT NULL
);

-- 11. Session-Isolated Simulation Context
CREATE OR REPLACE TABLE tonoplast.SIMULATION_PARAMETERS (
    session_id                VARCHAR NOT NULL PRIMARY KEY,
    transit_delay_days        INTEGER NOT NULL,
    quarantine_defect_pct     DOUBLE NOT NULL,
    demand_surge_multiplier   DOUBLE NOT NULL,
    updated_at                TIMESTAMP NOT NULL
);

-- 12. Domain Policy Parameters (SSOT)
CREATE OR REPLACE TABLE tonoplast.POLICY_PARAMETERS (
    policy_key                VARCHAR NOT NULL PRIMARY KEY,
    policy_value              DOUBLE NOT NULL,
    policy_category           VARCHAR NOT NULL,
    description               VARCHAR,
    updated_at                TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 13. Supplier Invoices & GRN Receipt References (3-Way AP Reconciliation)
CREATE OR REPLACE TABLE tonoplast.SUPPLIER_INVOICES (
    invoice_line_id           VARCHAR NOT NULL PRIMARY KEY,
    invoice_number            VARCHAR NOT NULL,
    invoice_date              DATE,
    supplier_id               VARCHAR NOT NULL,
    po_number_ref             VARCHAR NOT NULL,
    po_line_number_ref        INTEGER NOT NULL,
    grn_number_ref            VARCHAR,
    raw_supplier_sku          VARCHAR NOT NULL,
    billed_qty                DOUBLE NOT NULL,
    billed_uom                VARCHAR NOT NULL,
    billed_unit_price         DOUBLE NOT NULL,
    billed_line_amount        DOUBLE NOT NULL,
    grn_received_qty          DOUBLE,
    invoice_status            VARCHAR NOT NULL,
    ingested_at               TIMESTAMP NOT NULL
);
