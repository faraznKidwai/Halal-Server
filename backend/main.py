from __future__ import annotations

import base64
import os
import secrets
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from backend.config_store import load_config, save_config
from backend.d1_sync import push_to_cloudflare_d1
from backend.database import (
    get_all_records,
    get_company,
    get_finalized_records,
    init_db,
    mark_synced,
    upsert_company,
)
from backend.screening_engine import fetch_raw_company, run_screening_pipeline

load_dotenv()
init_db()

app = FastAPI(title="Halal / Haram US Equity Screening API", version="2.2.0")

# CORS configuration via env vars
_raw_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
_cors_origins = [o.strip() for o in _raw_origins.split(",") if o.strip()]
_cors_origin_regex = os.getenv("CORS_ORIGIN_REGEX", "").strip() or None

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=_cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def admin_token_guard(request: Request, call_next):
    """Require ADMIN_ACCESS_TOKEN for non-localhost / tunneled requests when configured."""
    token = os.getenv("ADMIN_ACCESS_TOKEN", "").strip()
    if not token or request.method == "OPTIONS" or request.url.path == "/health":
        return await call_next(request)

    client_host = request.client.host if request.client else ""
    forwarded_for = request.headers.get("x-forwarded-for") or request.headers.get("cf-connecting-ip")
    is_local = client_host in ("127.0.0.1", "::1", "localhost") and not forwarded_for

    if is_local:
        return await call_next(request)

    supplied = request.headers.get("x-admin-token", "").strip()
    auth_header = request.headers.get("authorization", "").strip()
    if not supplied and auth_header.lower().startswith("bearer "):
        supplied = auth_header[7:].strip()
    elif not supplied and auth_header.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(auth_header[6:].strip()).decode("utf-8")
            _, _, password = decoded.partition(":")
            supplied = password
        except Exception:
            supplied = ""

    if not supplied or not secrets.compare_digest(supplied, token):
        return JSONResponse(
            status_code=401,
            content={"detail": "Unauthorized: valid ADMIN_ACCESS_TOKEN required for remote access"},
        )

    return await call_next(request)


class Stage3DecisionRequest(BaseModel):
    symbol: str
    classification: Literal["halal", "haram"]
    reason: str
    comment: str | None = None
    manual_override: bool | None = None
    reviewed_by: str | None = "admin"
    reviewer_metadata: dict[str, Any] | None = None
    company_name: str | None = None
    sector: str | None = None
    industry: str | None = None


class BatchScreenRequest(BaseModel):
    symbols: list[str]
    freq: Literal["yearly", "quarterly"] = "yearly"
    non_compliant_investments: float = Field(0.0, ge=0.0)
    haram_sector_investments: float = Field(0.0, ge=0.0)
    non_compliant_income: float = Field(0.0, ge=0.0)
    haram_sector_income: float = Field(0.0, ge=0.0)


class FormulaConfigUpdate(BaseModel):
    MAX_DEBT_TO_ASSETS: float | None = Field(None, ge=0.0, le=1.0)
    MAX_CASH_TO_ASSETS: float | None = Field(None, ge=0.0, le=1.0)
    MAX_INVESTMENT_TO_ASSETS: float | None = Field(None, ge=0.0, le=1.0)
    MAX_IMPURE_INCOME_TO_REVENUE: float | None = Field(None, ge=0.0, le=1.0)
    MIN_NON_LIQUID_TO_ASSETS: float | None = Field(None, ge=0.0, le=1.0)
    impure_income_pending: bool | None = None
    blank_industries_policy: Literal["stage3_review", "haram", "halal"] | None = None
    IMPURE_INCOME_KEYS: list[str] | None = None
    TOTAL_ASSETS_KEYS: list[str] | None = None
    CURRENT_ASSETS_KEYS: list[str] | None = None
    CURRENT_LIABILITIES_KEYS: list[str] | None = None
    TOTAL_DEBT_KEYS: list[str] | None = None
    LONG_TERM_DEBT_KEYS: list[str] | None = None
    CURRENT_DEBT_KEYS: list[str] | None = None
    CAPITAL_LEASE_KEYS: list[str] | None = None
    CASH_SHORT_TERM_INV_KEYS: list[str] | None = None
    CASH_EQUIV_KEYS: list[str] | None = None
    SHORT_TERM_INV_KEYS: list[str] | None = None
    LONG_TERM_INV_KEYS: list[str] | None = None
    INVENTORY_KEYS: list[str] | None = None
    NET_PPE_KEYS: list[str] | None = None
    MINERAL_ASSET_KEYS: list[str] | None = None
    REVENUE_KEYS: list[str] | None = None
    NET_INCOME_KEYS: list[str] | None = None
    EXTRA_HARAM_SECTORS: list[str] | None = None
    EXTRA_HALAL_SECTORS: list[str] | None = None
    EXTRA_HARAM_INDUSTRIES: list[str] | None = None
    EXTRA_HALAL_INDUSTRIES: list[str] | None = None


def _persist_screening_result(symbol: str, result: dict[str, Any]) -> dict[str, Any]:
    if result["status"] == "haram":
        rec = result["record"]
        stored = upsert_company(
            "haram",
            symbol,
            {
                **rec,
                "manual_override": False,
                "reviewed_by": "automated",
            },
        )
        return {**result, "stored": stored}

    stored = upsert_company(
        "pending",
        symbol,
        {
            "company_name": result.get("company_name"),
            "sector": result.get("sector"),
            "industry": result.get("industry"),
            "stage": 3,
            "reason": "",
            "comment": "",
            "manual_override": False,
            "reviewed_by": None,
            "stage1_note": result.get("stage1_note"),
            "keyword_hits": result.get("keyword_hits", []),
            "failures": [],
            "metrics": result.get("stage2_metrics"),
            "long_business_summary": result.get("long_business_summary"),
            "website": result.get("website"),
        },
    )
    return {**result, "stored": stored}


@app.get("/health")
def health():
    sync_enabled = os.getenv("SYNC_ENABLED", "false").strip().lower() == "true"
    auth_required = bool(os.getenv("ADMIN_ACCESS_TOKEN", "").strip())
    return {
        "status": "ok",
        "sync_enabled": sync_enabled,
        "remote_auth_enabled": auth_required,
    }


@app.post("/api/screen/{symbol}")
def screen_company(
    symbol: str,
    freq: Literal["yearly", "quarterly"] = Query("yearly"),
    non_compliant_investments: float = Query(0.0, ge=0.0),
    haram_sector_investments: float = Query(0.0, ge=0.0),
    non_compliant_income: float = Query(0.0, ge=0.0),
    haram_sector_income: float = Query(0.0, ge=0.0),
):
    try:
        result = run_screening_pipeline(
            symbol=symbol,
            freq=freq,
            non_compliant_investments=non_compliant_investments,
            haram_sector_investments=haram_sector_investments,
            non_compliant_income=non_compliant_income,
            haram_sector_income=haram_sector_income,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Screening failed: {exc}") from exc

    return _persist_screening_result(symbol, result)


@app.post("/api/screen/batch")
def screen_batch(payload: BatchScreenRequest):
    results: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    seen: set[str] = set()

    for raw_sym in payload.symbols:
        sym = raw_sym.upper().strip()
        if not sym or sym in seen:
            continue
        seen.add(sym)
        try:
            res = run_screening_pipeline(
                symbol=sym,
                freq=payload.freq,
                non_compliant_investments=payload.non_compliant_investments,
                haram_sector_investments=payload.haram_sector_investments,
                non_compliant_income=payload.non_compliant_income,
                haram_sector_income=payload.haram_sector_income,
            )
            results.append(_persist_screening_result(sym, res))
        except Exception as exc:
            errors.append({"symbol": sym, "error": str(exc)})

    return {"results": results, "errors": errors, "screened_count": len(results)}


@app.post("/api/stage3/review")
def submit_stage3_review(payload: Stage3DecisionRequest):
    comment_text = (payload.comment or payload.reason or "").strip()
    if not comment_text:
        raise HTTPException(status_code=400, detail="Human review comment/reason is required")

    sym = payload.symbol.upper().strip()
    existing = get_company(sym) or {}
    prior_stage = existing.get("stage")
    is_override = (
        payload.manual_override
        if payload.manual_override is not None
        else (prior_stage in (1, 2) and payload.classification == "halal")
    )

    reviewer = (payload.reviewed_by or "admin").strip() or "admin"
    metadata = {
        "reviewer": reviewer,
        "prior_decision": existing.get("decision"),
        "prior_stage": prior_stage,
        **(payload.reviewer_metadata or {}),
    }

    record = {
        "company_name": payload.company_name or existing.get("company_name") or sym,
        "sector": payload.sector if payload.sector is not None else existing.get("sector"),
        "industry": payload.industry if payload.industry is not None else existing.get("industry"),
        "stage": 3,
        "reviewed_by": reviewer,
        "reviewer_metadata": metadata,
        "manual_override": is_override,
        "reason": comment_text,
        "comment": comment_text,
    }
    stored = upsert_company(payload.classification, sym, record)
    return {"status": "saved", "stored": stored}


@app.get("/api/db")
def get_database():
    db = get_all_records()
    return {
        "counts": {
            "halal": len(db["halal"]),
            "haram": len(db["haram"]),
            "pending": len(db["pending"]),
            "total": len(db["all"]),
        },
        "halal": db["halal"],
        "haram": db["haram"],
        "pending": db["pending"],
        "all": db["all"],
    }


@app.get("/api/config/formulas")
def get_formula_config():
    return load_config()


@app.put("/api/config/formulas")
def update_formula_config(payload: FormulaConfigUpdate):
    updates = payload.model_dump(exclude_none=True)
    saved = save_config(updates)
    return {"status": "saved", "config": saved}


@app.get("/api/company-raw/{symbol}")
def get_company_raw(
    symbol: str,
    freq: Literal["yearly", "quarterly"] = Query("yearly"),
):
    try:
        return fetch_raw_company(symbol, freq=freq)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch raw company data: {exc}") from exc


@app.post("/api/sync")
def sync_to_cloudflare_d1():
    sync_enabled = os.getenv("SYNC_ENABLED", "false").strip().lower() == "true"
    if not sync_enabled:
        raise HTTPException(
            status_code=403,
            detail="Cloudflare D1 sync is disabled. Set SYNC_ENABLED=true when ready to push.",
        )
    records = get_finalized_records()
    try:
        res = push_to_cloudflare_d1(records)
        mark_synced(res.get("symbols", []))
        return {"status": "synced", **res}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"D1 sync failed: {exc}") from exc
