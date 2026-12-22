import time
from typing import Any

_STORE: dict[str, tuple[float, Any]] = {}


def cache_get(key: str, ttl_seconds: int = 120) -> Any | None:
    entry = _STORE.get(key)
    if not entry:
        return None
    ts, value = entry
    if time.time() - ts > ttl_seconds:
        _STORE.pop(key, None)
        return None
    return value


def cache_set(key: str, value: Any) -> None:
    _STORE[key] = (time.time(), value)


def cache_clear() -> None:
    _STORE.clear()
