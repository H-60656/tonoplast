# FAQ & Comparison

## Tonoplast vs. Manual Spreadsheets vs. Legacy ERP Gates

| Dimension | Manual Excel / VLOOKUPs | Legacy ERP Batch Gate | Tonoplast Community (MIT) |
| :--- | :--- | :--- | :--- |
| **Input tolerance** | Fragile formula breakage on renamed headers | Quarantines entire dispatch on any SKU/UOM mismatch | Auto-maps column aliases and converts pack/weight UOMs inside DuckDB |
| **Setup time** | Hours/days of weekly manual cleanup | Months of EDI onboarding & custom IT tickets | Minutes via `docker compose up -d` or `scripts/entrypoint.py` |
| **Warehouse stock accuracy** | Usually relies on stale ERP book exports | Assumes `Book On-Hand = Available` | Separates physical counts, allocations, QA holds (`True ATP`), and phantom drift |
| **Multi-level BOM blast radius** | Flat 1-level sheets; manual shortage chasing | Overnight MRP batch runs | Sub-second recursive SQL (`WITH RECURSIVE`) with live what-if simulation |
| **Auditability** | Zero trail of manual edits | Scattered ERP change docs | Local SHA-256 hash-chained override log (`AUDIT_LOG_LEDGER`) + 6-sheet `.xlsx` export |
| **Data residency** | Scattered local desktop copies | Vendor cloud or rigid internal database | 100% local-first DuckDB inside your laptop, factory server, or private container |

---

## Frequently Asked Questions

### Does Tonoplast require SAP, Oracle, or internet access to run?
No. Tonoplast Community runs 100% offline/on-premises on `.csv` and `.xlsx` exports using embedded DuckDB. Optional ERP and EDI connectors are planned for external Open Core commercial plugins via [`tonoplast.plugins`](https://github.com/tonoplast-labs/tonoplast/blob/main/src/tonoplast/engine/plugins.py).

### How does Tonoplast start on first boot?
Tonoplast initializes empty DuckDB tables (`0` synthetic rows) by default (`TONOPLAST_DEMO_MODE=false`) and provides downloadable CSV and 10-sheet `.xlsx` starter templates in **Tab 3 (`3. Import & Templates`)** or via `GET /api/v1/templates`. You can also load a sample plant dataset in one click from Tab 1 or the sidebar.

### Does Tonoplast support currencies besides INR?
Yes. Set `TONOPLAST_CURRENCY_CODE` (`USD`, `EUR`, `GBP`, `INR`, etc.), optional `TONOPLAST_CURRENCY_SYMBOL`, `TONOPLAST_TIMEZONE`, and `TONOPLAST_NUMBER_FORMAT` (`auto`, `indian` for `L/Cr`, or `compact` for `K/M/B`).

### Can I secure the REST API when deploying on a pilot VPS?
Yes. Set `TONOPLAST_API_KEY` to enforce `Authorization: Bearer <key>` or `X-API-Key: <key>` across all `/api/v1/*` routes while keeping `/health` open for Docker healthchecks. Use `TONOPLAST_MAX_UPLOAD_MB` (default `25`) to bound uploaded file sizes, and note the Docker image runs as non-root `USER tonoplast`.

### How do I contribute a new ERP CSV format or UOM rule?
Open an issue using the **ERP / Marketplace CSV Adapter** template or submit a pull request modifying `TABLE_SCHEMAS` in [`src/tonoplast/ingestion/loader.py`](https://github.com/tonoplast-labs/tonoplast/blob/main/src/tonoplast/ingestion/loader.py) or `harmonizer.py` with tests under `tests/`.
