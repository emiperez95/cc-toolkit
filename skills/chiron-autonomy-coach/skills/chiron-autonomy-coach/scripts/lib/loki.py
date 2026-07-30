"""Loki client.

THE trap this module exists to prevent: in Loki 3.x, Claude Code's event fields
(`event_name`, `hook_name`, `total_duration_ms`, ...) are **structured metadata**, not stream
labels. Selecting on them in the stream selector silently matches nothing:

    {event_name="hook_execution_complete"}                              -> 0 events
    {service_name="claude-code"} | event_name="hook_execution_complete" -> 1,247 events

Same window, same data. The first form returns HTTP 200 with an empty result, so a caller that
does not know this reports "no hooks ran" and is confidently wrong.

Always: stream-select on service_name, filter metadata with `|`.
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import urllib.parse
from typing import Any

BASE = "http://127.0.0.1:3100"
SERVICE = 'service_name="claude-code"'

# Loki refuses more than this per request and truncates SILENTLY.
MAX_ENTRIES = 5000
# Page size. Small enough that a busy window cannot hit MAX_ENTRIES inside one page.
PAGE_HOURS = 3


def available() -> bool:
    try:
        out = subprocess.run(
            ["curl", "-s", "-m", "4", "-o", "/dev/null", "-w", "%{http_code}", f"{BASE}/ready"],
            capture_output=True, text=True, timeout=8,
        )
        return out.stdout.strip() in {"200", "503"}  # 503 = up but still replaying WAL
    except Exception:
        return False


def _query_once(expr: str, start: dt.datetime, end: dt.datetime, limit: int,
                direction: str = "backward") -> list[dict[str, Any]]:
    params = {
        "query": expr,
        "start": str(int(start.timestamp() * 1e9)),
        "end": str(int(end.timestamp() * 1e9)),
        "limit": str(limit),
        # Loki defaults to backward (newest first). Asking for limit=1 without this returns
        # the NEWEST entry, so an "oldest entry" probe silently reports zero history.
        "direction": direction,
    }
    url = f"{BASE}/loki/api/v1/query_range?" + urllib.parse.urlencode(params)
    try:
        out = subprocess.run(["curl", "-s", "-m", "30", url], capture_output=True, text=True, timeout=45)
        payload = json.loads(out.stdout)
    except Exception:
        return []
    if payload.get("status") != "success":
        return []
    return payload.get("data", {}).get("result", [])


def events(event_name: str, hours: int = 24, extra: str = "") -> list[dict[str, Any]]:
    """Fetch one event type over `hours`, paged, returning flattened records.

    Each record is the stream's label/metadata dict plus `_ts`. Metadata lives on the stream
    object, so per-entry values (like total_duration_ms) come back already attached.
    """
    expr = "{%s} | event_name=\"%s\"%s" % (SERVICE, event_name, extra)
    now = dt.datetime.now(dt.timezone.utc)
    start = now - dt.timedelta(hours=hours)

    records: list[dict[str, Any]] = []
    cursor = start
    while cursor < now:
        chunk_end = min(cursor + dt.timedelta(hours=PAGE_HOURS), now)
        for stream in _query_once(expr, cursor, chunk_end, MAX_ENTRIES):
            labels = stream.get("stream", {})
            for ts, _line in stream.get("values", []):
                rec = dict(labels)
                rec["_ts"] = ts
                records.append(rec)
        cursor = chunk_end
    return records


def first_entry_age_hours() -> float | None:
    """How much history exists. Drives the 'no trend claims yet' guard."""
    now = dt.datetime.now(dt.timezone.utc)
    oldest_seen: float | None = None
    for days in (1, 3, 7, 30, 90, 365):
        res = _query_once("{%s}" % SERVICE, now - dt.timedelta(days=days), now, 1,
                          direction="forward")
        stamps = [v[0] for s in res for v in s.get("values", [])]
        if not stamps:
            continue
        oldest = min(int(x) for x in stamps) / 1e9
        # Widen until the oldest entry stops moving earlier — that is the true start.
        if oldest_seen is not None and abs(oldest - oldest_seen) < 1:
            break
        oldest_seen = oldest
    if oldest_seen is None:
        return None
    return (now.timestamp() - oldest_seen) / 3600.0
