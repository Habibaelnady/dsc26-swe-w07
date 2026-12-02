import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.models import Base
from app.queue import JobQueue


class FakeClock:
    def __init__(self, now: float = 1_000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def engine():
    eng = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False},
                        poolclass=StaticPool)
    Base.metadata.create_all(eng)
    return eng


@pytest.fixture
def queue(engine, clock):
    return JobQueue(engine, clock, lease_seconds=30, max_attempts=4, backoff_base_s=2, backoff_cap_s=60)
