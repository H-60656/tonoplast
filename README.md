<h1 align="center">Tonoplast</h1>

<div align="center">
  <br>
  <img src="assets/logo.png" alt="Tonoplast Logo" width="110" />
  <br><br>
  <p><b>Open-Core Operational Reconciliation, SKU/UOM Harmonization &amp; BOM Shortage-Risk Engine</b></p>
  <p>
    <a href="https://pypi.org/project/tonoplast/"><img src="https://img.shields.io/pypi/v/tonoplast?color=2F6B4F&label=PyPI" alt="PyPI" /></a>
    <a href="https://github.com/tonoplast-labs/tonoplast/actions/workflows/ci.yml"><img src="https://github.com/tonoplast-labs/tonoplast/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-2F6B4F.svg" alt="MIT License" /></a>
    <a href="https://github.com/tonoplast-labs/tonoplast/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22"><img src="https://img.shields.io/github/issues/tonoplast-labs/tonoplast/good%20first%20issue?label=good%20first%20issues&color=2F6B4F" alt="Good First Issues" /></a>
    <a href="https://github.com/tonoplast-labs/tonoplast/stargazers"><img src="https://img.shields.io/github/stars/tonoplast-labs/tonoplast?style=social" alt="GitHub Stars" /></a>
  </p>
  <p>
    <a href="https://tonoplast-labs.github.io/tonoplast/"><b>Documentation</b></a> &nbsp;|&nbsp;
    <a href="docs/run-guide.md"><b>Quickstart &amp; Run Guide</b></a> &nbsp;|&nbsp;
    <a href="docs/case-studies/3-way-ap-and-shortage-recovery.md"><b>Case Study</b></a> &nbsp;|&nbsp;
    <a href="https://pypi.org/project/tonoplast/"><b>PyPI Package</b></a> &nbsp;|&nbsp;
    <a href="ROADMAP.md"><b>Roadmap</b></a> &nbsp;|&nbsp;
    <a href="CONTRIBUTING.md"><b>Contributing</b></a> &nbsp;|&nbsp;
    <a href="LICENSE"><b>MIT License</b></a>
  </p>
  <p>
    <b>Install &amp; Run Locally (Zero Cloud Upload):</b> <code>pip install tonoplast &amp;&amp; tonoplast desktop --demo</code>
  </p>
</div>

---

## Why Tonoplast

**Tonoplast** is an open-core reconciliation engine that turns messy supplier, inventory, and dispatch spreadsheets into verified stock truth, prevented shortages, and recovered cash—without an ERP overhaul.

Mid-size and enterprise manufacturers rely on sub-tier suppliers whose advance shipping notices (ASNs) frequently arrive via spreadsheets or portals with mismatched units (`BOX_100`, `BAG_250`, `MT`), supplier SKU aliases, and mixed date formats. Rigid ERP gate rules quarantine those dispatches instead of linking them to open purchase orders—causing false production-halt alarms while hiding genuine component shortages and damaged/quarantined warehouse stock.

**Tonoplast** harmonizes inbound supplier dispatches in-database using embedded **DuckDB** columnar SQL and Python UDFs, reconciles physical warehouse counts into **True Available-to-Promise (ATP)** stock, runs multi-level **Bill-of-Materials (BOM)** explosions, audits 3-way AP supplier invoices, exports a 6-sheet `.xlsx` Reconciliation Pack, and pinpoints exact production lines and revenue at risk.

---

## Live Preview: Operational Cockpit & Audit Export

### 1. Reconciliation Queue (`http://localhost:8501`)
Surfaces unmatched POs, supplier SKU/UOM conversions, short shipments, and duplicate notices alongside physical True ATP stock and production shortage exposure:

![Tonoplast Operational Reconciliation Queue](assets/screenshots/cockpit-triage.png)

### 2. Exported 6-Sheet Excel Reconciliation Pack (`tonoplast_reconciliation_pack.xlsx`)
One-click currency-neutral workbook export (`GET /api/v1/export/reconciliation`) containing `Executive_Summary`, `ASN_Reconciliation`, `True_ATP_&_Phantom_Stock`, `BOM_Starvation_Risks`, `AP_3Way_Reconciliation`, and `SHA256_Audit_Ledger`:

![Tonoplast Exported 6-Sheet Excel Reconciliation Pack](assets/screenshots/reconciliation-workbook.png)

---

## Quickstart (Docker or Local Python)

### Option A: Local Docker Deployment (UI + REST API)

```bash
docker compose up -d

# Or pull a released image from GitHub Container Registry:
# docker pull ghcr.io/tonoplast-labs/tonoplast:latest
```

Starts with a clean empty workspace (`TONOPLAST_DEMO_MODE=false`): download starter templates in **Tab 3 (Import & Templates)**, upload your `.csv`/`.xlsx` sheets, or click **Load Sample Manufacturing Dataset** in **Tab 1** to explore prebuilt plant data.

- **Reconciliation UI**: `http://localhost:8501`
- **REST API & Swagger Docs**: `http://localhost:8000/docs`

### Option B: Local Python / CLI Quickstart

```bash
python -m venv .venv
source .venv/Scripts/activate   # PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# Launch Cockpit UI + REST API together with built-in sample data
tonoplast serve --demo

# Or launch with a persistent OS plant workspace (native window if tonoplast[desktop] installed)
tonoplast desktop

# Or run headless CLI schema validation & workbook export
tonoplast validate path/to/asn_lines_raw.csv --table ASN_LINES_RAW
tonoplast audit --demo --out tonoplast_reconciliation_pack.xlsx
```

---

## Core Architecture

```
  CSV / Excel Feeds ──► Column Auto-Mapper ──► DuckDB Embedded Columnar SQL
  (ASNs, POs, WMS,       & Validation Warnings  ├─ Python UDFs (UOM, Fuzzy SKU, Dates)
   BOMs, Schedules)                             ├─ True ATP Inventory View
                                                ├─ Recursive N-Level BOM Explosion
                                                └─ Queue, Exceptions & Exposure Summary
                                                       │
                             ┌─────────────────────────┴─────────────────────────┐
                             ▼                                                   ▼
                   Operational UI (:8501)                              FastAPI REST API (:8000/docs)
```

### Key Capabilities

- **CSV & Excel Ingestion**: Upload `.csv` or `.xlsx` files via **Tab 3 (`3. Import & Templates`)** or `POST /api/v1/ingest/{table_name}` with automatic header mapping and transparent warnings when optional cost or date columns are omitted.
- **Exception-First Queue**: Surfaces `UNMATCHED_PO`, `SHORT_AGAINST_PO`, `INVALID_OR_MISSING_ETA`, `SKU_REVIEW_REQUIRED`, `CRITICAL_SHORT_SHIPMENT_EXPOSED`, and `DUPLICATE_PAYLOAD_SUPPRESSED`—never silently dropping unlinked POs.
- **SKU & UOM Normalization**: Converts bulk packaging (`BOX_100`, `PK_50`, `CRATE_40`), hardware counts (`DZN`, `GROSS`, `PAIR`), and weight-to-piece units (`MT` ↔ `KG` ↔ `EA`), while matching SKU aliases against your uploaded `SUPPLIER_CATALOG_CROSS_REF` or PO line item (`>= 0.85` Jaro-Winkler with revision & transposition guards).
- **Multi-Format Date Parsing**: Disambiguates `DD/MM/YYYY`, `MM/DD/YYYY`, ISO timestamps, compact EDI `YYYYMMDD`, 5-digit Excel serials, and Unix epochs.
- **True ATP & Phantom Stock Detection**: Reconciles ERP book quantities against physical warehouse cycle counts and quality holds (`ATP = max(0, Q_wms - Q_allocated - Q_hold)`).
- **Recursive Multi-Level BOM Engine**: Traces component shortages across arbitrary BOM depths (`WITH RECURSIVE`) into assembly-line coverage hours and stoppage exposure in your configured workspace currency.
- **Manual Approvals & Local SHA-256 Audit Log**: Commits approvals and rollbacks to DuckDB with sequential local SHA-256 hash chaining.
- **What-If Sensitivity Planner**: Models transit delays, QA inspection holds, and schedule surges with an additive exposure attribution waterfall.
- **3-Way AP Reconciliation (`PO ↔ ASN/GRN ↔ Supplier Invoice`)**: Normalizes invoice UOMs/rates against PO terms and harmonized GRN receipts to block `DUPLICATE_INVOICE`, `RATE_ABOVE_PO`, `INVOICE_EXCEEDS_GRN`, `UNMATCHED_PO`, and `SHORT_DELIVERY_VARIANCE` before payment release. See the [Reproducible 3-Way AP & Shortage Recovery Case Study](docs/case-studies/3-way-ap-and-shortage-recovery.md).

---

## Open Core Edition Matrix

Tonoplast follows an Open Core model pairing this MIT-licensed Community codebase with optional commercial Enterprise plugins and managed Cloud hosting:

| Capability | Tonoplast Community (Free · Open Source) | Tonoplast Enterprise (Paid) | Tonoplast Cloud (Optional Managed SaaS) |
| :--- | :---: | :---: | :---: |
| CSV / Excel supplier data ingestion | Included | Included | Included |
| SKU and UOM normalization | Included | Included | Included |
| PO and shipment reconciliation | Included | Included | Included |
| Inventory (True ATP) and recursive BOM calculations | Included | Included | Included |
| Shortage-risk cockpit dashboard | Included | Included | Included |
| Local Docker deployment & REST API + Swagger docs | Included | Included | Included |
| SAP / Oracle / other ERP connectors | — | Included | Included |
| EDI integration (X12 / EDIFACT) | — | Included | Included |
| Multi-plant & multi-tenant management | — | Included | Included |
| Role-based permissions (RBAC) & SSO (SAML / OIDC) | — | Included | Included |
| Multi-step approval workflows & compliance audit exports | — | Included | Included |
| Advanced alerting & escalation (Slack, Teams, PagerDuty) | — | Included | Included |
| Managed upgrades & commercial support | — | Included | Included |
| Managed hosting, automated backups & centralized monitoring | — | — | Included |

Extension interfaces for custom connectors, auth providers, and notification sinks live in [`src/tonoplast/engine/plugins.py`](src/tonoplast/engine/plugins.py). See [ROADMAP.md](ROADMAP.md) for upcoming Core Engine, Multi-Pack, Enterprise, and Cloud milestones.

---

## Automated Tests

```bash
python -m pytest -v
```

Covers UOM/SKU/date harmonization, DuckDB analytical SQL views, recursive multi-level BOM explosions, SHA-256 audit chain integrity, CSV/Excel ingestion, FastAPI REST endpoints, plugin hooks, scale benchmarks, and Streamlit cockpit rendering.

---

## Documentation & Problem Guides

- [Full Docs Site](https://tonoplast-labs.github.io/tonoplast/) &nbsp;|&nbsp; [AI Index (`llms.txt`)](docs/llms.txt) &nbsp;|&nbsp; [Full AI Spec (`llms-full.txt`)](docs/llms-full.txt) &nbsp;|&nbsp; [Agent Guide (`AGENTS.md`)](AGENTS.md)
- [Case Study: 3-Way AP & Shortage Recovery](docs/case-studies/3-way-ap-and-shortage-recovery.md) &nbsp;|&nbsp; [Canonical Schemas & Column Aliases](docs/reference/schemas.md) &nbsp;|&nbsp; [REST API Reference](docs/reference/rest-api.md) &nbsp;|&nbsp; [Python SDK & Plugins](docs/reference/python-and-plugins.md) &nbsp;|&nbsp; [Benchmarks](docs/reference/benchmarks.md)
- [Fix Supplier SKU & UOM Drift](docs/guides/sku-uom-harmonization.md)
- [Catch Phantom Inventory with True ATP](docs/guides/true-atp-phantom-stock.md)
- [Multi-Level BOM Starvation in SQL](docs/guides/bom-starvation-sql.md)
- [Reconcile SAP, Tally & Zoho Spreadsheets](docs/guides/spreadsheet-erp-reconciliation.md)
- [FAQ & Comparison](docs/faq-and-comparison.md)

---

## Support the Project

If Tonoplast saves your team reconciliation hours, consider giving this repository a **Star** on GitHub — it helps other operations engineers and contributors discover the project.

---

## License

Licensed under the [MIT License](LICENSE).
