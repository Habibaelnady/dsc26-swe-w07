import threading

import pytest
from fastapi.testclient import TestClient

from app.cache import TTLCache
from app.main import create_app
from app.queue import LeaseLost


def test_claim_then_complete(queue):
    job, created = queue.enqueue("ocr_page", {"page_id": "deed-1956-0001"})
    assert created
    claimed = queue.claim("worker-a")
    assert claimed.id == job.id and claimed.attempts == 1
    queue.complete(job.id, "worker-a", {"chars": 1840})
    assert queue.get(job.id).status == "done"


def test_failed_job_waits_before_retry(queue, clock):
    job, _ = queue.enqueue("ocr_page", {"page_id": "p1"})
    queue.claim("w")
    queue.fail(job.id, "w", "OCR engine timeout")
    assert queue.claim("w") is None          # backoff: not yet
    clock.advance(2)
    assert queue.claim("w").attempts == 2


def test_expired_lease_can_be_taken_over(queue, clock):
    job, _ = queue.enqueue("ocr_page", {"page_id": "p1"})
    queue.claim("worker-a")
    clock.advance(31)                        # worker-a crashed; its 30 s lease ran out
    assert queue.claim("worker-b").id == job.id
    with pytest.raises(LeaseLost):
        queue.complete(job.id, "worker-a", {})


def test_cache_loads_once_for_concurrent_callers(clock):
    cache, calls = TTLCache(ttl_s=60, clock=clock), []

    def slow_loader():
        calls.append(1)
        threading.Event().wait(0.05)
        return {"redaction_policy": "court"}

    threads = [threading.Thread(target=cache.get_or_load, args=("policy:court", slow_loader)) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(calls) == 1


def test_metrics_endpoint_counts_jobs(queue):
    client = TestClient(create_app(queue))
    r = client.post("/v1/jobs", json={"kind": "ocr_page", "payload": {"page_id": "p9"}})
    assert r.status_code == 202 and r.headers["location"] == f"/v1/jobs/{r.json()['id']}"
    metrics = client.get("/metrics").text
    assert "tanweer_jobs_enqueued_total 1.0" in metrics
