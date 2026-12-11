"""A small in-memory cache with expiry, so repeated words cost nothing.

It lives in the process's memory: enough for one Uvicorn worker, and it
starts empty after a restart.
"""

import threading
import time
from collections import OrderedDict
from typing import Generic, TypeVar

V = TypeVar("V")


class TTLCache(Generic[V]):
    """Least-recently-used cache whose entries expire after ``ttl`` seconds."""

    def __init__(self, max_entries: int, ttl: float) -> None:
        self._data: OrderedDict[object, tuple[float, V]] = OrderedDict()
        self._max = max_entries
        self._ttl = ttl
        self._lock = threading.Lock()

    def get(self, key: object) -> V | None:
        """The value, or None if absent or expired."""
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            expires, value = item
            if expires < time.monotonic():
                del self._data[key]
                return None
            self._data.move_to_end(key)
            return value

    def set(self, key: object, value: V) -> None:
        """Stores a value, dropping the oldest entry when full."""
        with self._lock:
            self._data[key] = (time.monotonic() + self._ttl, value)
            self._data.move_to_end(key)
            while len(self._data) > self._max:
                self._data.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
