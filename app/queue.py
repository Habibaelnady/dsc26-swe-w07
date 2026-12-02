"""A SQL-backed job queue. Keep `LeaseLost`, `JobView` and `JobQueue` exactly as named; the
public and hidden tests import them. Never call time.time() here: use the injected `clock`
(seconds as a float) so tests can control time exactly."""
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import Engine

from app.models import Job  # noqa: F401


class LeaseLost(Exception):
    """The worker no longer holds this job (lease expired or another worker took it)."""


@dataclass(frozen=True)
class JobView:
    id: int
    kind: str
    payload: dict
    status: str
    attempts: int
    run_at: float
    worker_id: str | None
    last_error: str | None
    result: dict | None


class JobQueue:
    def __init__(self, engine: Engine, clock: Callable[[], float], *, lease_seconds: float = 30.0,
                 max_attempts: int = 4, backoff_base_s: float = 2.0, backoff_cap_s: float = 60.0):
        raise NotImplementedError

    def enqueue(self, kind: str, payload: dict, *, dedupe_key: str | None = None) -> tuple[JobView, bool]:
        """Returns (job, created). A repeated dedupe_key returns the existing job, created=False.
        A new job is queued with run_at = clock()."""
        raise NotImplementedError

    def get(self, job_id: int) -> JobView | None:
        raise NotImplementedError

    def claim(self, worker_id: str) -> JobView | None:
        """Return the job with the smallest run_at (then smallest id) that is queued and due,
        or running with an expired lease (lease_expires_at <= clock()). Set it running,
        attempts += 1, worker_id, and a fresh lease of lease_seconds. Return None if nothing
        is due. A running job whose lease expired after its last allowed attempt becomes dead
        instead of being claimed."""
        raise NotImplementedError

    def complete(self, job_id: int, worker_id: str, result: dict) -> JobView:
        """Raise LeaseLost unless the job is running, held by this worker, and its lease has
        not expired."""
        raise NotImplementedError

    def fail(self, job_id: int, worker_id: str, error: str) -> JobView:
        """Raise LeaseLost under the same conditions as complete(). Otherwise store
        last_error; if attempts < max_attempts, queue it again with
        run_at = clock() + min(backoff_cap_s, backoff_base_s * 2**(attempts - 1)); otherwise
        mark it dead. Dead jobs are never claimed again."""
        raise NotImplementedError

    def stats(self) -> dict[str, int]:
        """Counts for queued, running, done and dead (all four keys, even if 0)."""
        raise NotImplementedError
