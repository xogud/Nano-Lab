import time
from typing import Optional
import requests


DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
    )
}


class TTLCache:
    def __init__(self, ttl_seconds: int = 600):
        self.ttl = ttl_seconds
        self._store = {}

    def get(self, key: str):
        item = self._store.get(key)
        if not item:
            return None
        ts, value = item
        if time.time() - ts > self.ttl:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value):
        self._store[key] = (time.time(), value)


_cache = TTLCache(ttl_seconds=600)


def http_get(url: str, *, timeout: int = 10, headers: Optional[dict] = None) -> requests.Response:
    cache_key = f"GET::{url}"
    cached = _cache.get(cache_key)
    if cached is not None:
        return cached
    h = DEFAULT_HEADERS.copy()
    if headers:
        h.update(headers)
    resp = requests.get(url, headers=h, timeout=timeout)
    resp.raise_for_status()
    _cache.set(cache_key, resp)
    return resp

