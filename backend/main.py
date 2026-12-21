from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from backend.database import get_all_records, upsert_company
from backend.screening_engine import run_screening_pipeline

app = FastAPI(title="Halal / Haram US Equity Screening API", version="2.1.0")


class Stage3DecisionRequest(BaseModel):
    symbol: str
    classification: Literal["halal", "haram"]
    reason: str
    company_name: str | None = None
    sector: str | None = None
    industry: str | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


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

    if result["status"] == "haram":
        stored = upsert_company("haram", symbol, result["record"])
        return {"status": "haram", "stage_reached": result["stage_reached"], "stored": stored}

    return result


@app.post("/api/stage3/review")
def submit_stage3_review(payload: Stage3DecisionRequest):
    if not payload.reason.strip():
        raise HTTPException(status_code=400, detail="Human review reason is required")

    record = {
        "company_name": payload.company_name or payload.symbol.upper().strip(),
        "sector": payload.sector,
        "industry": payload.industry,
        "stage": 3,
        "reviewed_by": "human",
        "reason": payload.reason.strip(),
    }
    stored = upsert_company(payload.classification, payload.symbol, record)
    return {"status": "saved", "stored": stored}


@app.get("/api/db")
def get_database():
    db = get_all_records()
    return {
        "counts": {
            "halal": len(db["halal"]),
            "haram": len(db["haram"]),
        },
        "halal": db["halal"],
        "haram": db["haram"],
    }
