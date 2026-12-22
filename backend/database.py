from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any

_LOCK = RLock()

BASE_DIR = Path(__file__).resolve().parent
JSON_DB_PATH = BASE_DIR / "screening_db.json"
SQLITE_DB_PATH = Path(os.getenv("SCREENING_DB_PATH", str(BASE_DIR / "screening.db")))


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(SQLITE_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _json_dumps(val: Any) -> str | None:
    if val is None:
        return None
    return json.dumps(val, default=str)


def _json_loads(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    decision = d["decision"]
    return {
        "symbol": d["symbol"],
        "company_name": d["company_name"],
        "sector": d["sector"],
        "industry": d["industry"],
        "decision": decision,
        "classification": decision,
        "stage": d["stage"],
        "reason": d["reason"],
        "comment": d["comment"] or d["reason"],
        "manual_override": bool(d["manual_override"]),
        "reviewed_by": d["reviewed_by"],
        "reviewer_metadata": _json_loads(d["reviewer_metadata"], None),
        "stage1_note": d["stage1_note"],
        "keyword_hits": _json_loads(d["keyword_hits"], []),
        "failures": _json_loads(d["failures"], []),
        "metrics": _json_loads(d["metrics"], None),
        "long_business_summary": d["long_business_summary"],
        "website": d["website"],
        "synced_at": d["synced_at"],
        "created_at": d["created_at"],
        "updated_at": d["updated_at"],
    }


def init_db() -> None:
    with _LOCK:
        SQLITE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        with _connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS companies (
                    symbol TEXT PRIMARY KEY,
                    company_name TEXT,
                    sector TEXT,
                    industry TEXT,
                    decision TEXT NOT NULL CHECK(decision IN ('pending', 'halal', 'haram')),
                    stage INTEGER,
                    reason TEXT NOT NULL DEFAULT '',
                    comment TEXT NOT NULL DEFAULT '',
                    manual_override INTEGER NOT NULL DEFAULT 0,
                    reviewed_by TEXT,
                    reviewer_metadata TEXT,
                    stage1_note TEXT,
                    keyword_hits TEXT,
                    failures TEXT,
                    metrics TEXT,
                    long_business_summary TEXT,
                    website TEXT,
                    synced_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            count = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
            if count == 0 and JSON_DB_PATH.exists():
                _migrate_from_json(conn)


def _migrate_from_json(conn: sqlite3.Connection) -> None:
    try:
        raw = json.loads(JSON_DB_PATH.read_text(encoding="utf-8"))
    except Exception:
        return
    now = _utc_now()
    for bucket in ("halal", "haram"):
        entries = raw.get(bucket)
        if not isinstance(entries, dict):
            continue
        for sym, rec in entries.items():
            if not isinstance(rec, dict):
                continue
            symbol = str(rec.get("symbol") or sym).upper().strip()
            reason = str(rec.get("reason") or "")
            updated_at = str(rec.get("updated_at") or now)
            conn.execute(
                """
                INSERT OR REPLACE INTO companies (
                    symbol, company_name, sector, industry, decision, stage,
                    reason, comment, manual_override, reviewed_by, reviewer_metadata,
                    stage1_note, keyword_hits, failures, metrics,
                    long_business_summary, website, synced_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    symbol,
                    rec.get("company_name"),
                    rec.get("sector"),
                    rec.get("industry"),
                    bucket,
                    rec.get("stage"),
                    reason,
                    rec.get("comment") or reason,
                    1 if rec.get("manual_override") else 0,
                    rec.get("reviewed_by"),
                    _json_dumps(rec.get("reviewer_metadata")),
                    rec.get("stage1_note"),
                    _json_dumps(rec.get("keyword_hits")),
                    _json_dumps(rec.get("failures")),
                    _json_dumps(rec.get("metrics")),
                    rec.get("long_business_summary"),
                    rec.get("website"),
                    None,
                    updated_at,
                    updated_at,
                ),
            )


def upsert_company(
    classification: str,
    symbol: str,
    record: dict[str, Any],
) -> dict[str, Any]:
    bucket = classification.strip().lower()
    if bucket not in ("halal", "haram", "pending"):
        raise ValueError("classification must be 'halal', 'haram', or 'pending'")

    sym = symbol.upper().strip()
    now = _utc_now()

    with _LOCK:
        init_db()
        with _connect() as conn:
            existing_row = conn.execute(
                "SELECT * FROM companies WHERE symbol = ?",
                (sym,),
            ).fetchone()
            existing = _row_to_dict(existing_row) if existing_row else {}

            reason = str(record.get("reason") if record.get("reason") is not None else existing.get("reason") or "")
            comment = str(record.get("comment") if record.get("comment") is not None else reason)

            company_name = record.get("company_name") if record.get("company_name") is not None else existing.get("company_name")
            sector = record.get("sector") if record.get("sector") is not None else existing.get("sector")
            industry = record.get("industry") if record.get("industry") is not None else existing.get("industry")
            stage = record.get("stage") if record.get("stage") is not None else existing.get("stage")
            manual_override = (
                bool(record["manual_override"])
                if "manual_override" in record
                else bool(existing.get("manual_override", False))
            )
            reviewed_by = record.get("reviewed_by") if "reviewed_by" in record else existing.get("reviewed_by")
            reviewer_metadata = (
                record.get("reviewer_metadata")
                if "reviewer_metadata" in record
                else existing.get("reviewer_metadata")
            )
            stage1_note = record.get("stage1_note") if "stage1_note" in record else existing.get("stage1_note")
            keyword_hits = record.get("keyword_hits") if "keyword_hits" in record else existing.get("keyword_hits")
            failures = record.get("failures") if "failures" in record else existing.get("failures")
            metrics = record.get("metrics") if "metrics" in record else existing.get("metrics")
            long_summary = (
                record.get("long_business_summary")
                if "long_business_summary" in record
                else existing.get("long_business_summary")
            )
            website = record.get("website") if "website" in record else existing.get("website")
            created_at = existing.get("created_at") or now

            conn.execute(
                """
                INSERT OR REPLACE INTO companies (
                    symbol, company_name, sector, industry, decision, stage,
                    reason, comment, manual_override, reviewed_by, reviewer_metadata,
                    stage1_note, keyword_hits, failures, metrics,
                    long_business_summary, website, synced_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sym,
                    company_name,
                    sector,
                    industry,
                    bucket,
                    stage,
                    reason,
                    comment,
                    1 if manual_override else 0,
                    reviewed_by,
                    _json_dumps(reviewer_metadata),
                    stage1_note,
                    _json_dumps(keyword_hits),
                    _json_dumps(failures),
                    _json_dumps(metrics),
                    long_summary,
                    website,
                    None,
                    created_at,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM companies WHERE symbol = ?", (sym,)).fetchone()
            return _row_to_dict(row)


def get_company(symbol: str) -> dict[str, Any] | None:
    sym = symbol.upper().strip()
    with _LOCK:
        init_db()
        with _connect() as conn:
            row = conn.execute("SELECT * FROM companies WHERE symbol = ?", (sym,)).fetchone()
            return _row_to_dict(row) if row else None


def get_all_records() -> dict[str, Any]:
    with _LOCK:
        init_db()
        with _connect() as conn:
            rows = conn.execute(
                "SELECT * FROM companies ORDER BY updated_at DESC"
            ).fetchall()
        halal: dict[str, dict[str, Any]] = {}
        haram: dict[str, dict[str, Any]] = {}
        pending: dict[str, dict[str, Any]] = {}
        all_list: list[dict[str, Any]] = []

        for row in rows:
            item = _row_to_dict(row)
            all_list.append(item)
            dec = item["decision"]
            if dec == "halal":
                halal[item["symbol"]] = item
            elif dec == "haram":
                haram[item["symbol"]] = item
            else:
                pending[item["symbol"]] = item

        return {
            "halal": halal,
            "haram": haram,
            "pending": pending,
            "all": all_list,
        }


def get_finalized_records() -> list[dict[str, Any]]:
    with _LOCK:
        init_db()
        with _connect() as conn:
            rows = conn.execute(
                "SELECT * FROM companies WHERE decision IN ('halal', 'haram') ORDER BY symbol ASC"
            ).fetchall()
        return [_row_to_dict(r) for r in rows]


def mark_synced(symbols: list[str]) -> None:
    if not symbols:
        return
    now = _utc_now()
    with _LOCK:
        init_db()
        with _connect() as conn:
            conn.executemany(
                "UPDATE companies SET synced_at = ? WHERE symbol = ?",
                [(now, s.upper().strip()) for s in symbols],
            )
