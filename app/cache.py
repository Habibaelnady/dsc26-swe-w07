"""A thread-safe, single-flight, TTL-bounded cache. Keep `TTLCache` exactly as named; the
public and hidden tests import it."""
from collections.abc import Callable
from typing import Any


class TTLCache:
    """get_or_load with a time-to-live and single-flight loading per key.

    Concurrent callers for the same missing key must run the loader once (not once per
    thread). A loader exception must reach the caller and nothing is cached for that call.
    """

    def __init__(self, ttl_s: float, clock: Callable[[], float]):
        """Also sets integer attributes `hits` and `misses`, both starting at 0."""
        raise NotImplementedError

    def get_or_load(self, key: str, loader: Callable[[], Any]) -> Any:
        raise NotImplementedError

    def invalidate(self, key: str) -> None:
        raise NotImplementedError
