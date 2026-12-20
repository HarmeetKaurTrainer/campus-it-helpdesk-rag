"""P8: structured operational events with no raw queries or credentials."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
import uuid
import warnings

LOG_PATH = Path(__file__).with_name("logs") / "events.jsonl"
NUMERIC_FIELDS = {"inserted", "updated", "skipped", "embeddings_generated",
                  "metadata_updated", "total", "matches", "top_similarity",
                  "headers_removed", "page_footers_removed"}
OPERATIONS = {"document_ingestion", "faq_retrieval", "section_retrieval"}


def write_event(event):
    """Append one record; telemetry failure must not break the main app."""
    try:
        LOG_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        payload = (json.dumps(event, allow_nan=False) + "\n").encode("utf-8")
        fd = os.open(LOG_PATH, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, payload)
        finally:
            os.close(fd)
    except (OSError, ValueError):
        warnings.warn("Operational event could not be written.", RuntimeWarning)


@contextmanager
def observe(operation, target, role=None):
    """Record end-to-end duration, status and safe numeric metrics."""
    metrics = {}
    started = time.perf_counter()
    event = {
        "trace_id": uuid.uuid4().hex,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "operation": operation if operation in OPERATIONS else "unknown",
        "database": target if target in ("local", "neon") else "unknown",
        "status": "success",
    }
    if role is not None:
        event["role"] = role if role in ("staff", "student", "guest") else "unknown"
    try:
        yield metrics
        if metrics.get("status") in ("no_matches", "denied"):
            event["status"] = metrics["status"]
    except Exception as exc:
        event["status"] = "error"
        # Error class only, never an exception message or connection URL.
        event["error_type"] = type(exc).__name__
        raise
    finally:
        event["duration_ms"] = round((time.perf_counter() - started) * 1000, 3)
        event.update({k: v for k, v in metrics.items()
                      if k in NUMERIC_FIELDS and isinstance(v, (int, float))})
        write_event(event)


def record_matches(metrics, rows):
    metrics["matches"] = len(rows)
    if rows:
        metrics["top_similarity"] = round(float(rows[0][-1]), 6)
    else:
        metrics["status"] = "no_matches"
