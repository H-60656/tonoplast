"""
Tonoplast Community REST API (FastAPI + OpenAPI/Swagger).

Provides HTTP/JSON endpoints for inbound ASN harmonization, CSV/Excel ingestion,
True ATP inventory reconciliation, multi-level BOM starvation risk, what-if
simulations, planner override commits/rollbacks, and audit verification.
"""

from __future__ import annotations

import hmac
import json
import os
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from tonoplast.engine import DatabaseWriteError, TonoplastClient, get_shared_client
from tonoplast.engine.harmonizer import (
    normalize_uom_quantity,
    parse_asn_date,
    resolve_supplier_sku,
)
from tonoplast.ingestion import (
    TABLE_SCHEMAS,
    export_all_templates_xlsx,
    export_table_template,
    load_tabular_file,
    normalize_stock_bucket_mode,
    parse_mapping_profile,
    validate_and_prepare_table,
)

_DEFAULT_MAX_UPLOAD_MB = 25.0


def _resolve_max_upload_bytes(max_upload_mb: float | None = None) -> tuple[int, float]:
    if max_upload_mb is not None:
        mb = float(max_upload_mb)
    else:
        raw = os.getenv("TONOPLAST_MAX_UPLOAD_MB", str(_DEFAULT_MAX_UPLOAD_MB)).strip()
        try:
            mb = float(raw) if raw else _DEFAULT_MAX_UPLOAD_MB
        except ValueError:
            mb = _DEFAULT_MAX_UPLOAD_MB
    mb = max(0.0001, mb)
    return max(1, int(mb * 1024 * 1024)), mb


def _extract_api_key(request: Request) -> str:
    header_key = (request.headers.get("X-API-Key") or "").strip()
    if header_key:
        return header_key
    auth_header = (request.headers.get("Authorization") or "").strip()
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return ""


async def _read_bounded_upload(file: UploadFile, max_bytes: int, max_mb: float) -> bytes:
    chunks: List[bytes] = []
    total = 0
    chunk_size = min(1024 * 1024, max(1024, max_bytes + 1))
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Uploaded file exceeds maximum allowed size ({max_mb:g} MB).",
            )
        chunks.append(chunk)
    return b"".join(chunks)


class SimulationRequest(BaseModel):
    transit_delay_days: int = Field(0, ge=0, le=30)
    quarantine_defect_pct: float = Field(0.0, ge=0.0, le=1.0)
    demand_surge_multiplier: float = Field(1.0, ge=0.5, le=5.0)


class OverrideRequest(BaseModel):
    asn_line_id: str
    resolved_part_num: str
    normalized_qty: float = Field(..., ge=0.0)
    normalized_uom: str = "EA"
    normalized_eta_date: str
    action: str = "PLANNER_APPROVED_EXPEDITE"
    user: str = "api_operator"


class HarmonizeCheckRequest(BaseModel):
    raw_sku: str
    po_part_num: Optional[str] = None
    raw_qty: float = 1.0
    raw_uom: str = "EA"
    target_uom: str = "EA"
    pack_size_ea: float = 1.0
    unit_weight_kg: float = 1.0
    raw_eta_date: str = ""
    supplier_date_fmt: str = "YYYY-MM-DD"


def _df_records(df: Any) -> List[Dict[str, Any]]:
    if df is None or len(df) == 0:
        return []
    clean = df.copy()
    for col in clean.columns:
        if "datetime" in str(clean[col].dtype) or "date" in col:
            clean[col] = clean[col].astype(str)
    return clean.where(clean.notna(), None).to_dict(orient="records")


def create_app(
    data_dir: str | None = None,
    db_path: str | None = None,
    demo_mode: bool | None = None,
    shared: bool | None = None,
    api_key: str | None = None,
    max_upload_mb: float | None = None,
) -> FastAPI:
    api = FastAPI(
        title="Tonoplast Supply Chain API",
        description=(
            "Open-source inbound supplier reconciliation, SKU/UOM harmonization, "
            "True ATP inventory, and BOM shortage-risk API."
        ),
        version="0.2.1",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    cors_raw = os.getenv("TONOPLAST_CORS_ORIGINS", "").strip()
    if cors_raw:
        origins = [o.strip() for o in cors_raw.split(",") if o.strip()]
        if origins:
            api.add_middleware(
                CORSMiddleware,
                allow_origins=origins,
                allow_credentials=("*" not in origins),
                allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
                allow_headers=["Authorization", "Content-Type", "X-API-Key"],
            )

    resolved_dir = data_dir or os.getenv("DATA_OUTPUT_DIR", "data/raw")
    resolved_db = db_path if db_path is not None else os.getenv("TONOPLAST_DB_PATH", ":memory:")
    use_shared = (
        shared
        if shared is not None
        else ((data_dir is None and db_path is None) or resolved_db != ":memory:")
    )
    if use_shared:
        client = get_shared_client(data_dir=resolved_dir, db_path=resolved_db, demo_mode=demo_mode)
    else:
        client = TonoplastClient(data_dir=resolved_dir, db_path=resolved_db, demo_mode=demo_mode)
    api.state.client = client

    configured_api_key = (api_key if api_key is not None else os.getenv("TONOPLAST_API_KEY", "")).strip()
    max_upload_bytes, resolved_upload_mb = _resolve_max_upload_bytes(max_upload_mb)

    def verify_api_key(request: Request) -> None:
        if not configured_api_key:
            return
        provided = _extract_api_key(request)
        if not provided or not hmac.compare_digest(provided, configured_api_key):
            raise HTTPException(
                status_code=401,
                detail="Invalid or missing API key.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    def require_write_access() -> None:
        tenant = client.plugins.auth_provider.current_tenant()
        if not client.plugins.auth_provider.can_approve_override(tenant):
            raise HTTPException(
                status_code=403,
                detail=f"User '{tenant.user_id}' lacks write permission for workspace mutations.",
            )

    @api.get("/health", tags=["System"])
    def health() -> Dict[str, Any]:
        client._ensure_ready()
        return {
            "status": "ok",
            "engine_mode": client.mode,
            "schema": client.schema,
            "session_id": client.session_id,
            "demo_mode": client.demo_mode,
            "state_version": client.state_version,
            "db_path": client.db_path,
            "api_key_enabled": bool(configured_api_key),
            "max_upload_mb": resolved_upload_mb,
            "discovered_plugins": list(client.plugins.discovered_plugins),
            "connectors": sorted(client.plugins.connectors.keys()),
        }

    v1 = APIRouter(prefix="/api/v1", dependencies=[Depends(verify_api_key)])

    @v1.get("/summary", tags=["Analytics"])
    def get_summary() -> Dict[str, Any]:
        marts = client.compute_analytical_marts()
        return {
            "engine_mode": marts["engine_mode"],
            "compute_source": marts["compute_source"],
            "query_latency_ms": marts["query_latency_ms"],
            "exposure_summary": marts["financial_roi_mart"],
            "ap_summary": marts.get("ap_summary", {}),
            "telemetry": marts["telemetry"],
        }

    @v1.get("/triage", tags=["Triage"])
    def get_triage_queue(
        verdict: Optional[str] = Query(None, description="Filter by operational_verdict"),
        limit: int = Query(100, ge=1, le=5000),
    ) -> Dict[str, Any]:
        marts = client.compute_analytical_marts()
        df = marts["triage_queue"]
        if verdict:
            df = df[df["operational_verdict"] == verdict]
        return {
            "count": len(df),
            "items": _df_records(df.head(limit)),
        }

    @v1.get("/inventory", tags=["Inventory"])
    def get_inventory_atp() -> Dict[str, Any]:
        marts = client.compute_analytical_marts()
        df = marts["inventory_mart"]
        return {
            "count": len(df),
            "items": _df_records(df),
        }

    @v1.get("/starvation", tags=["BOM Risk"])
    def get_starvation_risk(shortages_only: bool = False) -> Dict[str, Any]:
        marts = client.compute_analytical_marts()
        df = marts["bom_risk_mart"]
        if shortages_only:
            df = df[df["true_net_deficit_qty"] > 0]
        return {
            "count": len(df),
            "items": _df_records(df),
        }

    @v1.get("/ap-discrepancies", tags=["AP Reconciliation"])
    def get_ap_discrepancies(
        verdict: Optional[str] = Query(
            None,
            description="Filter by ap_verdict (DUPLICATE_INVOICE, RATE_ABOVE_PO, INVOICE_EXCEEDS_GRN, SHORT_DELIVERY_VARIANCE, UNMATCHED_PO, CLEAN_3WAY_MATCH)",
        ),
        flagged_only: bool = False,
        limit: int = Query(100, ge=1, le=5000),
    ) -> Dict[str, Any]:
        marts = client.compute_analytical_marts()
        df = marts.get("ap_reconciliation_mart")
        if df is not None and len(df) > 0:
            if flagged_only:
                df = df[df["ap_verdict"] != "CLEAN_3WAY_MATCH"]
            if verdict:
                df = df[df["ap_verdict"] == verdict]
            count = len(df)
            items = _df_records(df.head(limit))
        else:
            count = 0
            items = []
        return {
            "count": count,
            "summary": marts.get("ap_summary", {}),
            "items": items,
        }

    @v1.post("/simulate", tags=["Simulation"])
    def run_simulation(req: SimulationRequest) -> Dict[str, Any]:
        sim = client.compute_simulation_marts(
            transit_delay_days=req.transit_delay_days,
            quarantine_defect_pct=req.quarantine_defect_pct,
            demand_surge_multiplier=req.demand_surge_multiplier,
        )
        return {
            "simulation_parameters": sim["simulation_parameters"],
            "delta_net_exposure": sim["delta_net_exposure"],
            "delta_total_exposure": sim["delta_total_exposure"],
            "delta_min_hours_to_halt": sim["delta_min_hours_to_halt"],
            "waterfall": sim["waterfall_data"],
            "exposure_summary": sim["simulated"]["financial_roi_mart"],
        }

    @v1.post("/overrides", tags=["Triage"])
    def approve_override(
        req: OverrideRequest,
        _: None = Depends(require_write_access),
    ) -> Dict[str, Any]:
        try:
            latency_ms = client.approve_harmonization_override(
                asn_line_id=req.asn_line_id,
                resolved_part_num=req.resolved_part_num,
                normalized_qty=req.normalized_qty,
                normalized_uom=req.normalized_uom,
                normalized_eta_date=req.normalized_eta_date,
                action=req.action,
                user=req.user,
            )
        except DatabaseWriteError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        return {"status": "committed", "latency_ms": latency_ms, "asn_line_id": req.asn_line_id}

    @v1.delete("/overrides/{asn_line_id}", tags=["Triage"])
    def revert_override(
        asn_line_id: str,
        user: str = "api_operator",
        _: None = Depends(require_write_access),
    ) -> Dict[str, Any]:
        latency_ms = client.revert_planner_override(asn_line_id=asn_line_id, user=user)
        return {"status": "reverted", "latency_ms": latency_ms, "asn_line_id": asn_line_id}

    @v1.post("/overrides/reset", tags=["Triage"])
    def reset_overrides(_: None = Depends(require_write_access)) -> Dict[str, Any]:
        latency_ms = client.reset_planner_overrides()
        return {"status": "reset", "latency_ms": latency_ms}

    @v1.get("/audit", tags=["Audit"])
    def get_audit_ledger() -> Dict[str, Any]:
        df, chain_valid = client.get_verified_audit_ledger()
        return {
            "chain_valid": chain_valid,
            "count": len(df),
            "entries": _df_records(df),
        }

    @v1.post("/harmonize/check", tags=["Harmonizer"])
    def check_harmonization(req: HarmonizeCheckRequest) -> Dict[str, Any]:
        part, method, conf = resolve_supplier_sku(
            req.raw_sku,
            req.po_part_num,
            catalog_map=client._build_catalog_map(),
        )
        norm_qty = normalize_uom_quantity(
            req.raw_qty,
            req.raw_uom,
            req.target_uom,
            pack_size_ea=req.pack_size_ea,
            unit_weight_kg=req.unit_weight_kg,
        )
        parsed_dt = parse_asn_date(req.raw_eta_date, req.supplier_date_fmt) if req.raw_eta_date else None
        return {
            "resolved_part_num": part,
            "sku_match_method": method,
            "sku_confidence": conf,
            "normalized_qty": norm_qty,
            "target_uom": req.target_uom,
            "parsed_eta_date": str(parsed_dt) if parsed_dt else None,
        }

    @v1.post("/ingest/{table_name}", tags=["Ingestion"])
    async def ingest_file(
        table_name: str,
        request: Request,
        file: UploadFile = File(...),
        explicit_mapping: Optional[str] = Form(
            None,
            description="Optional JSON object (or mapping profile) mapping source column headers to canonical columns.",
        ),
        stock_bucket_mode: Optional[str] = Form(
            None,
            description="Optional inventory bucket mode: 'gross_physical' (default) or 'unrestricted_only'.",
        ),
        date_format: Optional[str] = Form(
            None,
            description="Optional ambiguous date preference: 'DD/MM/YYYY' (default) or 'MM/DD/YYYY'.",
        ),
        sheet_name: Optional[str] = Form(
            None,
            description="Optional Excel worksheet name (defaults to first sheet).",
        ),
        _: None = Depends(require_write_access),
    ) -> Dict[str, Any]:
        raw_mapping = explicit_mapping if explicit_mapping is not None else request.query_params.get("explicit_mapping")
        raw_bucket_mode = (
            stock_bucket_mode if stock_bucket_mode is not None else request.query_params.get("stock_bucket_mode")
        )
        raw_date_fmt = date_format if date_format is not None else request.query_params.get("date_format")
        raw_sheet = sheet_name if sheet_name is not None else request.query_params.get("sheet_name")

        parsed_mapping: Optional[Dict[str, str]] = None
        resolved_bucket_mode = "gross_physical"
        resolved_date_fmt = "DD/MM/YYYY"

        table_key = table_name.upper()
        if table_key not in TABLE_SCHEMAS:
            raise HTTPException(status_code=400, detail=f"Unsupported target table '{table_name}'")

        if raw_mapping is not None and str(raw_mapping).strip():
            try:
                profile = parse_mapping_profile(str(raw_mapping), target_table=table_key)
            except (json.JSONDecodeError, ValueError) as exc:
                raise HTTPException(status_code=400, detail=f"Invalid explicit_mapping: {exc}") from exc
            parsed_mapping = profile["explicit_mapping"]
            resolved_bucket_mode = profile.get("stock_bucket_mode", resolved_bucket_mode)
            resolved_date_fmt = profile.get("date_format", resolved_date_fmt)

        if raw_bucket_mode is not None and str(raw_bucket_mode).strip():
            try:
                resolved_bucket_mode = normalize_stock_bucket_mode(raw_bucket_mode)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        if raw_date_fmt is not None and str(raw_date_fmt).strip():
            resolved_date_fmt = str(raw_date_fmt).strip()

        content = await _read_bounded_upload(file, max_upload_bytes, resolved_upload_mb)
        try:
            sheet_arg: str | int = str(raw_sheet).strip() if raw_sheet and str(raw_sheet).strip() else 0
            raw_df = load_tabular_file(content, filename=file.filename, sheet_name=sheet_arg)
            report = validate_and_prepare_table(
                raw_df,
                target_table=table_key,
                explicit_mapping=parsed_mapping,
                stock_bucket_mode=resolved_bucket_mode,
                date_format=resolved_date_fmt,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Failed parsing uploaded file: {exc}") from exc

        if not report.is_valid:
            msg = (
                report.warnings[0]
                if report.warnings and not report.missing_required
                else "Missing required columns for target table."
            )
            raise HTTPException(
                status_code=422,
                detail={
                    "message": msg,
                    "missing_required": report.missing_required,
                    "mapped_columns": report.mapped_columns,
                },
            )

        rows = client.ingest_table(report.table_name, report.dataframe)
        return {
            "status": "ingested",
            "table_name": report.table_name,
            "rows_loaded": rows,
            "mapped_columns": report.mapped_columns,
            "stock_bucket_mode": resolved_bucket_mode,
            "warnings": report.warnings,
            "state_version": client.state_version,
        }

    @v1.get("/templates", tags=["Ingestion"])
    def download_all_templates(include_examples: bool = False) -> Response:
        content = export_all_templates_xlsx(include_example_rows=include_examples)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="tonoplast_starter_templates.xlsx"'},
        )

    @v1.get("/templates/{table_name}", tags=["Ingestion"])
    def download_table_template(
        table_name: str,
        format: str = Query("csv", description="Template format: 'csv' or 'xlsx'"),
        include_example: bool = False,
    ) -> Response:
        try:
            content, filename, media_type = export_table_template(
                table_name,
                fmt=format,
                include_example_row=include_example,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return Response(
            content=content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @v1.post("/workspace/load-demo", tags=["System"])
    def load_demo_workspace(
        extra_asns: int = Query(480, ge=0, le=10000),
        _: None = Depends(require_write_access),
    ) -> Dict[str, Any]:
        mode, elapsed_ms = client.load_demo_dataset(extra_asns=extra_asns)
        return {
            "status": "demo_loaded",
            "engine_mode": mode,
            "latency_ms": elapsed_ms,
            "state_version": client.state_version,
        }

    @v1.post("/workspace/clear", tags=["System"])
    def clear_workspace_endpoint(
        delete_csvs: bool = True,
        _: None = Depends(require_write_access),
    ) -> Dict[str, Any]:
        mode, elapsed_ms = client.clear_workspace(delete_csvs=delete_csvs)
        return {
            "status": "cleared",
            "engine_mode": mode,
            "latency_ms": elapsed_ms,
            "state_version": client.state_version,
        }

    @v1.get("/export/reconciliation", tags=["Export"])
    def export_reconciliation_pack() -> Response:
        content = client.export_reconciliation_workbook()
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="tonoplast_reconciliation_pack.xlsx"'},
        )

    api.include_router(v1)
    return api


app = create_app()
