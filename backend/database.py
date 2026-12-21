from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

DB_PATH = Path(__file__).resolve().parent / "screening_db.json"
_LOCK = Lock()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _empty_db() -> dict[str, dict[str, dict[str, Any]]]:
    return {"halal": {}, "haram": {}}


def load_db() -> dict[str, dict[str, dict[str, Any]]]:
    with _LOCK:
        if not DB_PATH.exists():
            data = _empty_db()
            save_db(data)
            return data
        try:
            raw = json.loads(DB_PATH.read_text(encoding="utf-8"))
            halal = raw.get("halal") if isinstance(raw.get("halal"), dict) else {}
            haram = raw.get("haram") if isinstance(raw.get("haram"), dict) else {}
            return {"halal": halal, "haram": haram}
        except Exception:
            return _empty_db()


def save_db(data: dict[str, dict[str, dict[str, Any]]]) -> None:
    DB_PATH.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


def upsert_company(
    classification: str,
    symbol: str,
    record: dict[str, Any],
) -> dict[str, Any]:
    bucket = classification.strip().lower()
    if bucket not in ("halal", "haram"):
        raise ValueError("classification must be 'halal' or 'haram'")

    sym = symbol.upper().strip()
    opposite = "haram" if bucket == "halal" else "halal"

    with _LOCK:
        db = load_db()
        db[opposite].pop(sym, None)
        entry = {
            "symbol": sym,
            "classification": bucket,
            "updated_at": _utc_now(),
            **record,
        }
        db[bucket][sym] = entry
        save_db(db)
        return entry


def get_all_records() -> dict[str, dict[str, dict[str, Any]]]:
    return load_db()
