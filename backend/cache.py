import time
from typing import Any

_STORE: dict[str, tuple[float, Any]] = {}


def cache_get(key: str, ttl_seconds: int = 60) -> Any | None:
    item = _STORE.get(key)
    if not item:
        return None
    ts, value = item
    if time.time() - ts > ttl_seconds:
        _STORE.pop(key, None)
        return None
    return value


def cache_set(key: str, value: Any) -> None:
    _STORE[key] = (time.time(), value)
