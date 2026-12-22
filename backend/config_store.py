from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from threading import RLock
from typing import Any

from backend.cache import cache_clear

_LOCK = RLock()
CONFIG_PATH = Path(__file__).resolve().parent / "screening_config.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "MAX_DEBT_TO_ASSETS": 0.33,
    "MAX_CASH_TO_ASSETS": 0.30,
    "MAX_INVESTMENT_TO_ASSETS": 0.33,
    "MAX_IMPURE_INCOME_TO_REVENUE": 0.05,
    "MIN_NON_LIQUID_TO_ASSETS": 0.20,
    "impure_income_pending": True,
    "blank_industries_policy": "stage3_review",
    "IMPURE_INCOME_KEYS": [
        "Interest Income",
        "Net Interest Income",
        "Interest Income Non Operating",
    ],
    "TOTAL_ASSETS_KEYS": ["Total Assets"],
    "CURRENT_ASSETS_KEYS": ["Current Assets"],
    "CURRENT_LIABILITIES_KEYS": ["Current Liabilities"],
    "TOTAL_DEBT_KEYS": ["Total Debt", "Long Term Debt And Capital Lease Obligation"],
    "LONG_TERM_DEBT_KEYS": ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"],
    "CURRENT_DEBT_KEYS": ["Current Debt", "Current Debt And Capital Lease Obligation"],
    "CAPITAL_LEASE_KEYS": ["Capital Lease Obligations", "Long Term Capital Lease Obligation"],
    "CASH_SHORT_TERM_INV_KEYS": [
        "Cash Cash Equivalents And Short Term Investments",
        "Cash And Short Term Investments",
    ],
    "CASH_EQUIV_KEYS": ["Cash And Cash Equivalents", "Cash Financial"],
    "SHORT_TERM_INV_KEYS": ["Other Short Term Investments", "Available For Sale Securities"],
    "LONG_TERM_INV_KEYS": [
        "Investments And Advances",
        "Long Term Equity Investment",
        "Investmentin Financial Assets",
    ],
    "INVENTORY_KEYS": ["Inventory"],
    "NET_PPE_KEYS": ["Net PPE", "Properties"],
    "MINERAL_ASSET_KEYS": [
        "Mineral Properties",
        "Oil And Gas Properties",
        "Exploration And Evaluation Assets",
    ],
    "REVENUE_KEYS": ["Total Revenue", "Operating Revenue"],
    "NET_INCOME_KEYS": [
        "Net Income",
        "Net Income Common Stockholders",
        "Net Income Continuous Operations",
    ],
    "EXTRA_HARAM_SECTORS": [],
    "EXTRA_HALAL_SECTORS": [],
    "EXTRA_HARAM_INDUSTRIES": [],
    "EXTRA_HALAL_INDUSTRIES": [],
}

THRESHOLD_KEYS = (
    "MAX_DEBT_TO_ASSETS",
    "MAX_CASH_TO_ASSETS",
    "MAX_INVESTMENT_TO_ASSETS",
    "MAX_IMPURE_INCOME_TO_REVENUE",
    "MIN_NON_LIQUID_TO_ASSETS",
)

KEY_ARRAY_FIELDS = (
    "IMPURE_INCOME_KEYS",
    "TOTAL_ASSETS_KEYS",
    "CURRENT_ASSETS_KEYS",
    "CURRENT_LIABILITIES_KEYS",
    "TOTAL_DEBT_KEYS",
    "LONG_TERM_DEBT_KEYS",
    "CURRENT_DEBT_KEYS",
    "CAPITAL_LEASE_KEYS",
    "CASH_SHORT_TERM_INV_KEYS",
    "CASH_EQUIV_KEYS",
    "SHORT_TERM_INV_KEYS",
    "LONG_TERM_INV_KEYS",
    "INVENTORY_KEYS",
    "NET_PPE_KEYS",
    "MINERAL_ASSET_KEYS",
    "REVENUE_KEYS",
    "NET_INCOME_KEYS",
    "EXTRA_HARAM_SECTORS",
    "EXTRA_HALAL_SECTORS",
    "EXTRA_HARAM_INDUSTRIES",
    "EXTRA_HALAL_INDUSTRIES",
)


def _normalize_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    if not isinstance(raw, dict):
        return cfg

    for k in THRESHOLD_KEYS:
        if k in raw and raw[k] is not None:
            try:
                val = float(raw[k])
                if 0.0 <= val <= 1.0:
                    cfg[k] = val
            except (TypeError, ValueError):
                pass

    if "impure_income_pending" in raw:
        cfg["impure_income_pending"] = bool(raw["impure_income_pending"])

    policy = raw.get("blank_industries_policy")
    if policy in ("stage3_review", "haram", "halal"):
        cfg["blank_industries_policy"] = policy

    for field in KEY_ARRAY_FIELDS:
        if field in raw and isinstance(raw[field], list):
            cleaned = [str(item).strip() for item in raw[field] if str(item).strip()]
            cfg[field] = cleaned

    return cfg


def load_config() -> dict[str, Any]:
    """Load screening config from JSON file, falling back safely to defaults."""
    with _LOCK:
        if not CONFIG_PATH.exists():
            return copy.deepcopy(DEFAULT_CONFIG)
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            return _normalize_config(raw)
        except Exception:
            return copy.deepcopy(DEFAULT_CONFIG)


def save_config(updates: dict[str, Any]) -> dict[str, Any]:
    """Validate, persist screening config, and invalidate snapshot cache."""
    with _LOCK:
        current = load_config()
        merged = {**current, **updates}
        normalized = _normalize_config(merged)
        CONFIG_PATH.write_text(json.dumps(normalized, indent=2), encoding="utf-8")
        cache_clear()
        return normalized


def get_config_hash() -> str:
    cfg = load_config()
    payload = json.dumps(cfg, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
