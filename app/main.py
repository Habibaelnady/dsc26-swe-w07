"""The job API: submit, status, health and Prometheus metrics. Keep `create_app` exactly as
named; the public and hidden tests import it."""
from prometheus_client import CollectorRegistry
from fastapi import FastAPI

from app.queue import JobQueue


def create_app(queue: JobQueue, registry: CollectorRegistry | None = None) -> FastAPI:
    """Return a NEW FastAPI app.

    - `POST /v1/jobs` with `{"kind": "ocr_page", "payload": {...}, "dedupe_key": optional}`:
      202 for a new job, 200 for a deduplicated one, both with `Location: /v1/jobs/{id}` and
      the job JSON (`id`, `kind`, `status`, `attempts`, `last_error`, `result`). An unknown
      `kind` is 422.
    - `GET /v1/jobs/{job_id}`: 200 or a 404 problem document.
    - `GET /healthz`: `{"status": "ok"}`.
    - Every response carries `X-Request-ID`: the incoming one if present, otherwise a new
      random id of at least 16 characters.
    - `GET /metrics` in Prometheus text format from `registry` (a fresh `CollectorRegistry`
      if none is given), with at least:
        * `tanweer_jobs_enqueued_total` (counter, new jobs only, not deduplicated repeats)
        * `tanweer_queue_depth` (gauge, current queued count)
        * `tanweer_http_request_duration_seconds` (histogram, labels `method`, `route`,
          `status`, where `route` is the route **template** such as `/v1/jobs/{job_id}`,
          never the real path with a concrete id in it)
    """
    raise NotImplementedError
