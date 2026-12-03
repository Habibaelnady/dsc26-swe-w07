"""The job API: submit, status, health and Prometheus metrics. Keep `create_app` exactly as
named; the public and hidden tests import it."""
from prometheus_client import CollectorRegistry
from fastapi import FastAPI
import time
import uuid
from typing import Literal
from app.queue import JobQueue, JobView
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field
from starlette.responses import Response


class JobIn(BaseModel):
    kind: Literal["ocr_page"]
    payload: dict = Field(default_factory=dict)
    dedupe_key: str | None = None
def _job_json(job: JobView) -> dict:
    return {"id": job.id, "kind": job.kind, "status": job.status,
            "attempts": job.attempts, "last_error": job.last_error, "result": job.result}






def create_app(queue: JobQueue, registry: CollectorRegistry | None = None) -> FastAPI:
    if registry is None:
        registry = CollectorRegistry()
    jobs_enqueued = Counter("tanweer_jobs_enqueued", "New jobs accepted", registry=registry)
    queue_depth = Gauge("tanweer_queue_depth", "Jobs currently queued", registry=registry)
    queue_depth.set_function(lambda: queue.stats()["queued"])  
    http_duration = Histogram("tanweer_http_request_duration_seconds", "HTTP request duration",
                              ["method", "route", "status"], registry=registry)
    app = FastAPI(title="Tanweer OCR jobs")
    @app.middleware("http")



    
    async def request_id_and_metrics(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex   
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        route = request.scope.get("route")
        route_label = getattr(route, "path", None) or "unmatched"
        http_duration.labels(request.method, route_label, str(response.status_code)).observe(elapsed)
        response.headers["X-Request-ID"] = request_id
        return response
    @app.post("/v1/jobs")



    def submit_job(body: JobIn):
        job, created = queue.enqueue(body.kind, body.payload, dedupe_key=body.dedupe_key)
        if created:
            jobs_enqueued.inc()
        return JSONResponse(status_code=202 if created else 200, content=_job_json(job),
                            headers={"Location": f"/v1/jobs/{job.id}"})
    @app.get("/v1/jobs/{job_id}")


    def get_job(job_id: int):
        job = queue.get(job_id)
        if job is None:
            return JSONResponse(status_code=404, media_type="application/problem+json",
                                content={"type": "about:blank", "title": "Not Found",
                                         "status": 404, "detail": f"job {job_id} not found"})
        return _job_json(job)
    @app.get("/healthz")


    def healthz():
        return {"status": "ok"}
    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)
    return app
