"""Measure a capped, read-only workload against SIRA Karmolab's public Azure demo."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.client import HTTPException, HTTPSConnection
import json
from math import ceil
from ssl import create_default_context
from threading import Barrier
from time import perf_counter, sleep

HOST = "sira-karmolab-tatuhin09.azurewebsites.net"
ROUTES = (
    ("/", b"SIRA Karmolab"),
    ("/api/policy", b'"policy_version"'),
    ("/docs/retrieval?case=initial&method=hybrid", b"Explore policy retrieval"),
    ("/docs/judging", b"Evidence by judging criterion"),
)
STAGES = (1, 5, 10, 20, 20)
REQUESTS_PER_USER = 8
THINK_SECONDS = 1
TIMEOUT_SECONDS = 6
ESCALATION_P95_MS = 2000
TLS_CONTEXT = create_default_context()


def get(connection, path, expected_body):
    started = perf_counter()
    status = None
    error = None
    try:
        connection.request("GET", path, headers={"User-Agent": "SIRA-Karmolab-Evidence/1.0"})
        response = connection.getresponse()
        status = response.status
        content = response.read()
        if status != 200:
            error = f"http_{status}"
        elif expected_body not in content:
            error = "unexpected_body"
    except (OSError, HTTPException) as exc:
        error = "timeout" if isinstance(exc, TimeoutError) else type(exc).__name__
        connection.close()
    finished = perf_counter()
    return {"path": path, "status": status, "error": error,
            "started": started, "finished": finished}


def run_user(user, gate):
    connection = HTTPSConnection(HOST, timeout=TIMEOUT_SECONDS, context=TLS_CONTEXT)
    samples = []
    try:
        gate.wait()
        for step in range(REQUESTS_PER_USER):
            path, marker = ROUTES[(user + step) % len(ROUTES)]
            samples.append(get(connection, path, marker))
            if step + 1 < REQUESTS_PER_USER:
                sleep(THINK_SECONDS)
    finally:
        connection.close()
    return samples


def summarize(samples):
    durations = sorted((row["finished"] - row["started"]) * 1000 for row in samples)
    errors = Counter(row["error"] for row in samples if row["error"])
    return {"requests": len(samples), "errors": sum(errors.values()),
            "error_rate": sum(errors.values()) / len(samples),
            "errors_by_type": dict(sorted(errors.items())),
            "p95_ms": round(durations[ceil(len(durations) * .95) - 1], 1)}


def run_stage(users):
    gate = Barrier(users, timeout=8)
    with ThreadPoolExecutor(max_workers=users) as pool:
        samples = [row for session in pool.map(lambda user: run_user(user, gate), range(users))
                   for row in session]
    events = [(row["started"], 1) for row in samples] + [(row["finished"], -1) for row in samples]
    open_requests = peak = 0
    for _, direction in sorted(events):
        open_requests += direction
        peak = max(peak, open_requests)
    window = max(row["finished"] for row in samples) - min(row["started"] for row in samples)
    return {
        "virtual_users": users, "peak_in_flight": peak, "window_seconds": round(window, 2),
        "requests_per_second": round(len(samples) / window, 2), **summarize(samples),
        "http_statuses": dict(sorted(Counter(str(row["status"]) for row in samples).items())),
        "routes": {path: summarize([row for row in samples if row["path"] == path]) for path, _ in ROUTES},
    }


def readiness_check():
    connection = HTTPSConnection(HOST, timeout=TIMEOUT_SECONDS, context=TLS_CONTEXT)
    try:
        for path, marker in (("/healthz", b'"status":"ok"'), *ROUTES):
            result = get(connection, path, marker)
            if result["error"]:
                raise RuntimeError(f"Readiness check failed: {path}, {result['error']}")
    finally:
        connection.close()


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def main():
    readiness_check()
    started = utc_now()
    results = []
    for index, users in enumerate(STAGES, start=1):
        stage = {"stage": index, **run_stage(users)}
        results.append(stage)
        if stage["errors"] or stage["p95_ms"] >= ESCALATION_P95_MS:
            break
        if index < len(STAGES):
            sleep(4)
    readiness_check()
    print(json.dumps({"host": HOST, "dataset": "SIMULATED", "started_at_utc": started,
                      "finished_at_utc": utc_now(), "requests_per_user": REQUESTS_PER_USER,
                      "think_seconds": THINK_SECONDS, "timeout_seconds": TIMEOUT_SECONDS,
                      "planned_stages": STAGES, "escalation_p95_ms": ESCALATION_P95_MS,
                      "route_mix": [path for path, _ in ROUTES], "stages": results}, indent=2))


if __name__ == "__main__":
    main()
