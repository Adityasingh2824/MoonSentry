"""Content-free local telemetry for the testing service."""
import math
from collections import deque
from threading import Lock
from time import monotonic

from sqlalchemy import text

WINDOW = 300
samples = {}
lock = Lock()


def observe(tenant, status, latency, is_report):
    now = monotonic()
    with lock:
        for key, entries in list(samples.items()):
            while entries and entries[0][0] <= now - WINDOW:
                entries.popleft()
            if not entries:
                samples.pop(key)
        samples.setdefault(tenant, deque(maxlen=10000)).append((now, status, latency, is_report))


def report(conn, tenant):
    queue = conn.execute(text("""SELECT count(*) FILTER(WHERE status='pending') AS pending,
        count(*) FILTER(WHERE status='running') AS running,
        count(*) FILTER(WHERE status='incomplete') AS incomplete,
        COALESCE(sum(greatest(fence-1,0)),0) AS retries,
        COALESCE(extract(epoch FROM now()-min(available_at) FILTER (WHERE status='pending')),0) AS oldest_pending_seconds
        FROM trials""")).mappings().one()
    with lock:
        recent = [row for row in samples.get(tenant, ()) if row[0] > monotonic()-WINDOW]
    total = len(recent)
    failed = sum(status >= 500 for _, status, _, _ in recent)
    timings = sorted(entry[2] for entry in recent)
    errors = None if not total else failed/total
    age = max(0.0, float(queue["oldest_pending_seconds"]))
    exports = sum(status >= 500 and export for _, status, _, export in recent)
    alerts = []
    if age > 60:
        alerts.append({"condition": "queue_age_over_60_seconds", "responder": "engineering"})
    if total >= 20 and errors > .01:
        alerts.append({"condition": "five_minute_server_error_rate_over_1_percent", "responder": "support"})
    if exports:
        alerts.append({"condition": "export_failure", "responder": "engineering"})
    if queue["incomplete"]:
        alerts.append({"condition": "incomplete_work_present", "responder": "engineering"})
    return {**dict(queue), "oldest_pending_seconds": age, "window_seconds": WINDOW, "requests": total,
            "server_errors": failed, "error_rate": errors,
            "p95_ms": round(timings[math.ceil(.95*total)-1], 2) if timings else None,
            "report_failures": exports, "external_cost_inr": 0, "alerts": alerts}
