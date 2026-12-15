# Contributing to Tonoplast

Thank you for contributing to **Tonoplast**!

## Development Setup

### Python Engine & FastAPI Backend

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows Git Bash (PowerShell: .\.venv\Scripts\Activate.ps1 | Linux/macOS: source .venv/bin/activate)
pip install -e ".[dev]"
pytest -v
```

If your changes touch documentation under `docs/`, also verify the strict MkDocs build (`pip install -e ".[dev,docs]"`):

```bash
mkdocs build --strict
```

### Frontend React Cockpit SPA (`frontend/`)

The unified server serves the compiled React + TypeScript + Tailwind CSS bundle from `src/tonoplast/web_dist/`. If you edit files under `frontend/`, rebuild the static bundle before testing `tonoplast serve` or opening a PR:

```bash
cd frontend
npm ci
npm run build   # Type-checks with tsc -b and outputs to ../src/tonoplast/web_dist/
```

For fast UI hot-reload during development, start FastAPI on `:8000` (`tonoplast serve --demo`) and run Vite on `:5173` (which proxies `/api` and `/health` to `http://127.0.0.1:8000`):

```bash
cd frontend
npm run dev
```

## Running Locally

- **Unified FastAPI + React Cockpit (Recommended)**: `tonoplast serve --demo` or `python scripts/entrypoint.py` (serves the React SPA at `http://localhost:8000` and Swagger OpenAPI docs at `http://localhost:8000/docs`)
- **Clean Empty Startup (Default)**: `TONOPLAST_DEMO_MODE=false` boots empty schema tables (`tonoplast serve`); load sample plant data anytime inside **Tab 1** or via `--demo` / `TONOPLAST_DEMO_MODE=true`
- **Native Desktop Window**: `tonoplast desktop --demo` (requires `pip install -e ".[desktop]"`)
- **Direct API Reload**: `python -m uvicorn tonoplast.api.server:app --reload`
- **Sample Demo Dataset (`seed=202610`)**: `python -m tonoplast.data_generator.generate_all --extra-asns 480`

## Finding & Picking Issues

Filter [open issues](https://github.com/tonoplast-labs/tonoplast/issues) by skill or readiness label:

- `good first issue` + `help wanted`: Self-contained, non-trivial issues with clear acceptance criteria and test cases.
- `up-for-grabs`: Unclaimed backlog tasks ready for a contributor to pick up.
- `duckdb` / `sql`: DuckDB schema, analytical views (`views.sql`), recursive BOM, and 3-way AP logic.
- `fastapi`: REST endpoints, upload validation, auth, and rate-limiting in `src/tonoplast/api/server.py`.
- `frontend` / `react` / `typescript`: React Cockpit tabs, components, and accessibility under `frontend/src/`.

High-impact areas to contribute:
- Hardening DuckDB reconciliation views and Python UDF edge cases in [`src/tonoplast/engine/`](src/tonoplast/engine/) with targeted regression tests.
- Adding real-world ERP/Q-Commerce CSV/XLSX column aliases in [`src/tonoplast/ingestion/loader.py`](src/tonoplast/ingestion/loader.py) (`TABLE_SCHEMAS`) with round-trip tests in `tests/test_ingestion_and_api.py`.
- Improving Cockpit workflows and accessibility in [`frontend/src/`](frontend/src/) (plus updated `src/tonoplast/web_dist/` build and `tests/test_cockpit_smoke.py`).
- Reporting anonymized export edge cases using the **ERP / Marketplace CSV Adapter** issue form.

## Architecture Overview

- `src/tonoplast/engine/`: DuckDB DDL (`schema.sql`), analytical views (`views.sql`), SKU/UOM/date harmonizer (`harmonizer.py`), `TonoplastClient` (`client.py`), workspace config (`domain_config.py`), and Open Core plugin hooks (`plugins.py`).
- `src/tonoplast/ingestion/`: CSV & Excel parser, column alias mapper, and schema validator (`loader.py`).
- `src/tonoplast/api/`: FastAPI REST endpoints, OpenAPI specification, and compiled SPA host (`server.py`).
- `frontend/` -> `src/tonoplast/web_dist/`: React + TypeScript Cockpit SPA (`App.tsx`, `components/`, `tabs/`).
- `src/tonoplast/desktop/`: Persistent OS workspace storage (`workspaces.py`) and native `pywebview` launcher (`launcher.py`).

## Pull Request Guidelines

1. Keep PRs focused, include regression tests under `tests/`, and use anonymized fixtures only (never commit real customer CSVs, `.duckdb` files, or `.env` secrets).
2. Ensure `pytest -v` passes locally (and run `npm run build` inside `frontend/` for UI changes, plus `mkdocs build --strict` for docs changes).
3. Follow Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`) and complete the PR checklist.
4. By submitting a pull request, you agree that your contributions are licensed under the repository's [MIT License](LICENSE).
