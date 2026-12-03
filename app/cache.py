"""A thread-safe, single-flight, TTL-bounded cache. Keep `TTLCache` exactly as named; the
public and hidden tests import it."""
from collections.abc import Callable
import threading
from typing import Any


class TTLCache:
    def __init__(self, ttl_s: float, clock: Callable[[], float]):
        self.ttl_s = float(ttl_s)
        self.clock = clock
        self.hits = 0
        self.misses = 0
        self._data: dict[str, tuple[Any, float]] = {}   
        self._key_locks: dict[str, threading.Lock] = {}
        self._lock = threading.Lock() 
    def _fresh(self, key: str) -> tuple[bool, Any]:
        """Call with self._lock held."""
        entry = self._data.get(key)
        if entry is not None:
            value, expires_at = entry
            if self.clock() < expires_at:    
                return True, value
            del self._data[key]
        return False, None
    def get_or_load(self, key: str, loader: Callable[[], Any]) -> Any:
        with self._lock:
            ok, value = self._fresh(key)
            if ok:
                self.hits += 1
                return value
            key_lock = self._key_locks.setdefault(key, threading.Lock())
        with key_lock:                      
            with self._lock:
                ok, value = self._fresh(key)   
                if ok:
                    self.hits += 1
                    return value
                self.misses += 1
            value = loader()                  
            with self._lock:
                self._data[key] = (value, self.clock() + self.ttl_s)
            return value
    def invalidate(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)
