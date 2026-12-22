import math
from datetime import date, datetime
from typing import Any
import pandas as pd


def clean_value(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): clean_value(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_value(v) for v in obj]
    if isinstance(obj, (pd.Timestamp, datetime, date)):
        return obj.isoformat()
    if hasattr(obj, "item") and not isinstance(obj, (bytes, str)):
        try:
            obj = obj.item()
        except Exception:
            pass
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if not isinstance(obj, (str, bytes, int, float, bool, type(None))):
        try:
            if pd.isna(obj):
                return None
        except Exception:
            pass
        return str(obj)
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


def serialize_statement_table(df: pd.DataFrame | None) -> dict[str, Any]:
    """Serialize a yfinance DataFrame preserving all rows, columns, and values."""
    if df is None or df.empty:
        return {"columns": [], "rows": [], "data": {}}

    try:
        cols = sorted(df.columns, reverse=True)
    except TypeError:
        cols = list(df.columns)

    col_labels = [clean_value(c) for c in cols]
    row_labels = [str(idx) for idx in df.index]

    data: dict[str, dict[str, Any]] = {}
    for col, col_label in zip(cols, col_labels):
        col_key = str(col_label)
        col_dict: dict[str, Any] = {}
        for idx in df.index:
            col_dict[str(idx)] = clean_value(df.loc[idx, col])
        data[col_key] = col_dict

    return {
        "columns": [str(c) for c in col_labels],
        "rows": row_labels,
        "data": data,
    }
