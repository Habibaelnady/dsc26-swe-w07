# dsc26-swe-w07 · Tanweer OCR job queue with metrics and CI

DSC Summer Internship 2026 · Software Engineering track · Week 7
**Python 3.12 · SQLAlchemy 2.0.54 · FastAPI 0.141.1 · prometheus-client 0.26.0 · pytest 9.1.1**
expected time 3–4 hours

## Scenario

Tanweer is digitising a notary's archive: hundreds of thousands of scanned pages, each
needing OCR and PII detection that takes seconds and sometimes crashes the worker. Hossam
needs every page processed exactly once in effect, nothing lost when a worker dies, failures
retried sensibly, and a dashboard that shows whether the backlog is shrinking before the
data-protection deadline. You build the queue, a small cache for redaction policies, the job
API with metrics, and the CI workflow.

## Set up

```bash
# your repository must be named exactly dsc26-swe-w07, public, in your own GitHub account
git init -b main
uv venv --python 3.12
source .venv/bin/activate          # Windows: .venv\Scripts\activate
uv pip install -r requirements.txt  # pinned versions; do not change them
pytest -q                           # public tests: they fail until you build the task
```

## Files

```
app/__init__.py       empty
app/models.py         given: Base and the Job table (do not edit; the grader replaces this file)
app/queue.py          you write: LeaseLost, JobView (given), JobQueue
app/cache.py          you write: TTLCache
app/main.py           you write: create_app
tests/conftest.py     given: FakeClock, an in-memory SQLite engine, the `queue` fixture (lease
                      30 s, 4 attempts, backoff 2 s capped at 60 s)
tests/test_public.py  the public tests (keep tests/__init__.py so `pytest -q` finds app/)
.github/workflows/ci.yml   you write: see "4. CI workflow" below — there is no starter copy
AI_USAGE.md            required, see the end of this file
requirements.txt       pinned versions; the grader has exactly these and no network
```

## What to build

### 1. `app/queue.py`

`LeaseLost` (exception), `JobView` (already defined for you: a frozen dataclass with `id`,
`kind`, `payload`, `status`, `attempts`, `run_at`, `worker_id`, `last_error`, `result`), and

```python
class JobQueue:
    def __init__(self, engine, clock, *, lease_seconds=30.0, max_attempts=4,
                 backoff_base_s=2.0, backoff_cap_s=60.0): ...
    def enqueue(self, kind: str, payload: dict, *, dedupe_key: str | None = None) -> tuple[JobView, bool]: ...
    def get(self, job_id: int) -> JobView | None: ...
    def claim(self, worker_id: str) -> JobView | None: ...
    def complete(self, job_id: int, worker_id: str, result: dict) -> JobView: ...
    def fail(self, job_id: int, worker_id: str, error: str) -> JobView: ...
    def stats(self) -> dict[str, int]: ...   # counts for queued, running, done, dead (all four keys)
```

- `enqueue` returns `(job, True)` for a new job; a repeated `dedupe_key` returns the existing
  job and `False`. New jobs are `queued` with `run_at = clock()`.
- `claim` returns the job with the smallest `run_at` (then smallest id) that is queued and
  due, or running with an expired lease (`lease_expires_at <= clock()`). It sets `running`,
  `attempts += 1`, `worker_id`, and a lease of `lease_seconds`. Returns `None` if nothing is
  due. A running job whose lease expired after its last allowed attempt becomes `dead`
  instead of being claimed.
- `complete` and `fail` raise `LeaseLost` unless the job is running, held by that worker, and
  its lease has not expired.
- `fail` stores `last_error`; if `attempts < max_attempts` the job is queued again with
  `run_at = clock() + min(backoff_cap_s, backoff_base_s × 2^(attempts − 1))`; otherwise it is
  `dead`. Dead jobs are never claimed.
- Use the provided `Job` model and the injected `clock` (seconds as a float). **Never call
  `time.time()` in the queue** — a hidden test checks timing purely through the fake clock,
  and real wall-clock jitter would make it flaky either way.

### 2. `app/cache.py`

`TTLCache(ttl_s, clock)` with `get_or_load(key, loader)` and `invalidate(key)`, plus integer
attributes `hits` and `misses`. **Concurrent callers for the same missing key run the loader
once** (not once per thread — use a per-key lock, not a single global lock that would also
serialise unrelated keys). A loader exception reaches the caller and nothing is cached.

### 3. `app/main.py`

```python
def create_app(queue: JobQueue, registry: CollectorRegistry | None = None) -> FastAPI: ...
```

- `POST /v1/jobs` with `{"kind": "ocr_page", "payload": {...}, "dedupe_key": optional}`: 202
  for a new job, 200 for a deduplicated one, both with `Location: /v1/jobs/{id}` and the job
  JSON (`id`, `kind`, `status`, `attempts`, `last_error`, `result`). Unknown `kind` is 422.
- `GET /v1/jobs/{job_id}`: 200 or a 404 problem document. `GET /healthz`: `{"status": "ok"}`.
- Every response carries `X-Request-ID`: the incoming one if present, otherwise a new random
  id of at least 16 characters.
- `GET /metrics` in Prometheus text format from the given registry, with at least:
  `tanweer_jobs_enqueued_total` (counter, new jobs only), `tanweer_queue_depth` (gauge,
  current queued count), and `tanweer_http_request_duration_seconds` (histogram, labels
  `method`, `route`, `status`, where `route` is the route **template**, for example
  `/v1/jobs/{job_id}`, never the real path with a job id baked in — a raw path would create
  one time series per job ever processed).

### 4. CI workflow

`.github/workflows/ci.yml`: runs on `push` and `pull_request`, one job on `ubuntu-latest`
with `timeout-minutes`, checks out the code, sets up Python `"3.12"`, installs
`requirements.txt` and runs `pytest`. There is **no starter copy of this file** — write it
from scratch. It must actually pass on GitHub (push your repository and check the Actions
tab); DSC's grader only parses the file with PyYAML, but your Track Mentor will look at
whether the run itself went green.

## `AI_USAGE.md`

AI tools are allowed. Keep the three headings `## Tools`, `## What AI got wrong` and
`## In my own words`. Under `## In my own words`, answer in one or two sentences each,
without AI: "A worker finishes OCR, writes the result, then crashes before calling
`complete`. What happens next, and why must the job be idempotent?" and "Why is `route`
labelled with the template and not the real path?"

## Public tests

`pytest -q` runs `tests/test_public.py` (5 tests). They fail on the starter and pass on a
correct solution. Passing them is necessary, not sufficient: the hidden tests decide the score.

## How grading works

Push to `dsc26-swe-w07`, then press **Submit for grading** on DSC Hex (5 runs per task per
day). The grader overwrites `app/models.py` with DSC's own copy, copies DSC's hidden tests
into `tests_hidden/`, removes any `conftest.py`/`pytest.ini` at the repository root, ignores
pytest settings in `pyproject.toml`/`setup.cfg`/`tox.ini`, and runs each hidden test with
`python -m pytest` from the repository root, network off, 30 s per test and 5 minutes in all.
Your own tests are not run by the grader. You see each hidden test's name, pass or fail, and a
short hint; never the test code.

| ID | Public name | What it checks | Weight |
|---|---|---|---|
| H01 | queue: enqueue, claim, complete and stats | Happy path; `stats()` has all four keys with correct counts | 6 |
| H02 | queue: dedupe_key returns the existing job | Same key twice: one job, `created` False; different keys: two jobs | 6 |
| H03 | queue: claim order and due time | Oldest `run_at` first, then id; jobs in backoff are not claimable; empty queue returns `None` | 6 |
| H04 | retry: exponential backoff, capped | Waits of exactly 2, 4, 8 s with defaults; with a small cap, waits stop at the cap | 10 |
| H05 | retry: max attempts leads to dead, and dead stays dead | `last_error` kept; never claimed again | 8 |
| H06 | lease: expiry lets another worker take over; the old worker loses the job | `complete` and `fail` from the old worker raise `LeaseLost`; also after its lease expired with no takeover | 10 |
| H07 | lease: a crash loop ends in dead | A job whose lease expires on every attempt is dead after `max_attempts` claims | 6 |
| H08 | queue invariants under random operations | Random enqueues, claims, completes, fails and clock ticks across three workers; no job is ever held by two workers with valid leases, `attempts` never exceeds the maximum, counts add up | 10 |
| H09 | cache: TTL hits and misses | Fake clock; expiry exactly at `ttl_s`; `hits` and `misses` counted; `invalidate` works | 6 |
| H10 | cache: one load for many concurrent callers | 20 threads, one key, loader called once; two keys load in parallel | 8 |
| H11 | cache: failures are not cached | Loader raises once; the next call loads again and succeeds | 4 |
| H12 | api: 202 with Location, 200 on dedupe, status, health, request ids | Including an echoed and a generated `X-Request-ID`, and 422 for an unknown kind | 6 |
| H13 | metrics: counters, depth and route templates | Enqueued counter ignores duplicates; depth follows the queue; histogram uses `/v1/jobs/{job_id}`, never a raw id | 8 |
| H14 | ci: workflow runs pytest on push and pull_request | YAML parses; triggers, `timeout-minutes`, checkout, Python 3.12, a `pytest` step | 6 |
| | | **Total** | **100** |

All timing in the hidden tests comes from an injected fake clock with different lease,
backoff and attempt settings from the public ones, so constants copied from the public tests
fail. A hidden test file that cannot import a name it needs fails all of its own tests, so
keep the names above exactly.

Late policy: ×1.0 within 72 hours of the session starting, ×0.6 for the following 7 days,
×0.5 after that. Your best attempt counts.
