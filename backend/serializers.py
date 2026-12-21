import math
from typing import Any
import pandas as pd


def df_to_records(df: pd.DataFrame | None, limit: int | None = None) -> list[dict[str, Any]]:
    if df is None or df.empty:
        return []
    frame = df.copy()
    if limit is not None:
        frame = frame.tail(limit)
    frame = frame.reset_index()
    records = frame.to_dict(orient="records")
    return [clean_value(row) for row in records]


def clean_value(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): clean_value(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [clean_value(v) for v in obj]
    if isinstance(obj, (pd.Timestamp,)):
        return obj.isoformat()
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if pd.isna(obj) if not isinstance(obj, (str, bytes)) else False:
        return None
    return obj
