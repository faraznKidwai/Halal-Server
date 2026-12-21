import math
from typing import Any
import pandas as pd


def clean_value(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): clean_value(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [clean_value(v) for v in obj]
    if isinstance(obj, (pd.Timestamp,)):
        return obj.isoformat()
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if not isinstance(obj, (str, bytes, int, float, bool, type(None))):
        try:
            if pd.isna(obj):
                return None
        except Exception:
            pass
    return obj


def safe_float(val: Any) -> float | None:
    cleaned = clean_value(val)
    if cleaned is None or isinstance(cleaned, bool):
        return None
    try:
        num = float(cleaned)
        return None if (math.isnan(num) or math.isinf(num)) else num
    except (TypeError, ValueError):
        return None


def latest_statement_value(df: pd.DataFrame | None, candidates: list[str]) -> tuple[float | None, str | None]:
    """Return (value, matched_row_label) from the most recent period column."""
    if df is None or df.empty:
        return None, None

    # Sort columns descending so index 0 is the most recent reporting period
    try:
        cols = sorted(df.columns, reverse=True)
    except TypeError:
        cols = list(df.columns)

    index_map = {str(idx).strip().lower(): idx for idx in df.index}

    for label in candidates:
        key = label.strip().lower()
        row_idx = index_map.get(key)
        if row_idx is None:
            continue
        for col in cols:
            val = safe_float(df.loc[row_idx, col])
            if val is not None:
                return val, str(row_idx)
    return None, None
