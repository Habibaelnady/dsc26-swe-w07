"""A SQL-backed job queue. Keep `LeaseLost`, `JobView` and `JobQueue` exactly as named; the
public and hidden tests import them. Never call time.time() here: use the injected `clock`
(seconds as a float) so tests can control time exactly."""
import threading

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import Engine, and_, func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models import Job  # noqa: F401

STATUSES = ("queued", "running", "done", "dead")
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
def _view(job: Job) -> JobView:
    return JobView(id=job.id, kind=job.kind, payload=job.payload, status=job.status, attempts=job.attempts, run_at=job.run_at,
                   worker_id=job.worker_id, last_error=job.last_error, result=job.result)

class JobQueue:
    def __init__(self, engine: Engine, clock: Callable[[], float], *, lease_seconds: float = 30.0,
                 max_attempts: int = 4, backoff_base_s: float = 2.0, backoff_cap_s: float = 60.0):
        self.engine = engine
        self.clock = clock
        self.lease_seconds = float(lease_seconds)
        self.max_attempts = int(max_attempts)
        self.backoff_base_s = float(backoff_base_s)
        self.backoff_cap_s = float(backoff_cap_s)
        self._lock = threading.RLock()

    def _session(self) -> Session:
        return Session(self.engine, expire_on_commit=False)
    def _reap(self, session: Session, now: float) -> None:
        stale = session.scalars(select(Job).where(
            Job.status == "running",
            Job.lease_expires_at <= now,
            Job.attempts >= self.max_attempts,
        )).all()
        for job in stale:
            job.status = "dead"
            job.lease_expires_at = None
            job.worker_id = None
            if job.last_error is None:
                job.last_error = "lease expired"




    def _held(self, session: Session, job_id: int, worker_id: str, now: float) -> Job:
        job = session.get(Job, job_id)
        if (job is None or job.status != "running" or job.worker_id != worker_id
                or job.lease_expires_at is None or job.lease_expires_at <= now):
            raise LeaseLost(f"worker {worker_id!r} does not hold job {job_id}")
        return job
    
    def enqueue(self, kind: str, payload: dict, *, dedupe_key: str | None = None) -> tuple[JobView, bool]:
        """Returns (job, created). A repeated dedupe_key returns the existing job, created=False.
        A new job is queued with run_at = clock()."""
        with self._lock, self._session() as session:
            if dedupe_key is not None:
                existing = session.scalar(select(Job).where(Job.dedupe_key == dedupe_key))
                if existing is not None:
                    return _view(existing), False
            job = Job(kind=kind, payload=dict(payload or {}), dedupe_key=dedupe_key,
                      status="queued", attempts=0, run_at=self.clock(),
                      lease_expires_at=None, worker_id=None, last_error=None, result=None)
            session.add(job)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                existing = session.scalar(select(Job).where(Job.dedupe_key == dedupe_key))
                return _view(existing), False
            return _view(job), True
    def get(self, job_id: int) -> JobView | None:
        with self._lock, self._session() as session:
            self._reap(session, self.clock())
            session.commit()
            job = session.get(Job, job_id)
            return _view(job) if job is not None else None
    def claim(self, worker_id: str) -> JobView | None:
        with self._lock, self._session() as session:
            now = self.clock()
            self._reap(session, now)
            job = session.scalars(
                select(Job)
                .where(or_(
                    and_(Job.status == "queued", Job.run_at <= now),
                    and_(Job.status == "running", Job.lease_expires_at <= now),
                ))
                .order_by(Job.run_at, Job.id)
                .limit(1)
            ).first()
            if job is None:
                session.commit()
                return None
            job.status = "running"
            job.attempts += 1
            job.worker_id = worker_id
            job.lease_expires_at = now + self.lease_seconds
            session.commit()
            return _view(job)
    def complete(self, job_id: int, worker_id: str, result: dict) -> JobView:
        with self._lock, self._session() as session:
            job = self._held(session, job_id, worker_id, self.clock())
            job.status = "done"
            job.result = dict(result or {})
            job.lease_expires_at = None
            session.commit()
            return _view(job)
    def fail(self, job_id: int, worker_id: str, error: str) -> JobView:
        with self._lock, self._session() as session:
            now = self.clock()
            job = self._held(session, job_id, worker_id, now)
            job.last_error = (error or "")[:500]
            job.lease_expires_at = None
            job.worker_id = None
            if job.attempts < self.max_attempts:
                delay = min(self.backoff_cap_s, self.backoff_base_s * 2 ** (job.attempts - 1))
                job.status = "queued"
                job.run_at = now + delay
            else:
                job.status = "dead"
            session.commit()
            return _view(job)
    def stats(self) -> dict[str, int]:
        with self._lock, self._session() as session:
            self._reap(session, self.clock())
            session.commit()
            counts = {s: 0 for s in STATUSES}
            for status, n in session.execute(select(Job.status, func.count()).group_by(Job.status)):
                counts[status] = n
            return counts