"""Reader for hive's ~/.hive/cache/activity.jsonl.

The file is NOT strictly line-delimited. hive's `common/activity.rs` appends without locking,
so concurrent writers occasionally interleave and produce a physical line holding two
concatenated JSON objects. Measured 2026-07-30: 8,691 lines -> 8,700 objects, 9 lines affected.

`json.loads(line)` therefore raises on those lines. Every consumer must use raw_decode in a
loop, which is what read_events does. A consumer that wraps json.loads in try/except silently
drops real events instead.
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import os
from typing import Any

DEFAULT_PATH = os.path.expanduser("~/.hive/cache/activity.jsonl")

_DECODER = json.JSONDecoder()

# Lifecycle events that end a window's presence, for concurrency reconstruction.
_CLOSING = {"window_close", "window_freeze", "session_kill"}


def read_events(path: str = DEFAULT_PATH) -> list[dict[str, Any]]:
    """Parse every JSON object in the file, tolerating interleaved appends."""
    if not os.path.exists(path):
        return []
    events: list[dict[str, Any]] = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            s = line.strip()
            i = 0
            while i < len(s):
                try:
                    obj, end = _DECODER.raw_decode(s, i)
                except ValueError:
                    break  # trailing garbage on this line; take what we got
                if isinstance(obj, dict):
                    events.append(obj)
                i = end
                while i < len(s) and s[i] in " \t":
                    i += 1
    return events


def integrity(path: str = DEFAULT_PATH) -> dict[str, int]:
    """How badly interleaved is the file? Surfaced in DATA HEALTH."""
    if not os.path.exists(path):
        return {"lines": 0, "objects": 0, "interleaved_lines": 0}
    lines = [l for l in open(path, encoding="utf-8", errors="replace").read().splitlines() if l.strip()]
    objects = 0
    interleaved = 0
    for s in lines:
        n, i = 0, 0
        s = s.strip()
        while i < len(s):
            try:
                _, end = _DECODER.raw_decode(s, i)
            except ValueError:
                break
            n += 1
            i = end
            while i < len(s) and s[i] in " \t":
                i += 1
        objects += n
        if n > 1:
            interleaved += 1
    return {"lines": len(lines), "objects": objects, "interleaved_lines": interleaved}


def parse_ts(value: str) -> dt.datetime | None:
    """activity.jsonl timestamps are ISO8601 WITH offset. Never compare them to epoch ints."""
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed


def focus_by_session(events: list[dict[str, Any]]) -> dict[str, list[dt.datetime]]:
    """Sorted focus timestamps per tmux session — the right-hand side of the blocked join."""
    out: dict[str, list[dt.datetime]] = collections.defaultdict(list)
    for e in events:
        if e.get("event") != "focus":
            continue
        session = e.get("session")
        stamp = parse_ts(e.get("ts", ""))
        if session and stamp:
            out[session].append(stamp)
    for key in out:
        out[key].sort()
    return dict(out)


def concurrency(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Reconstruct concurrent-window counts from the open/close event stream.

    The plan claimed this is invalid because opens and closes are unbalanced (124 vs 184).
    They are unbalanced — windows open before the log begins get closed inside it — but
    discarding unknown ids handles that safely, and the result agrees with hive_windows_open
    over the window where both exist (activity log last-7-days 7..10, Prometheus 34h peak 9).
    Both numbers are reported; neither is presented alone.
    """
    lifecycle = [
        e for e in events
        if e.get("event") == "window_open" or e.get("event") in _CLOSING
    ]
    lifecycle.sort(key=lambda e: e.get("ts", ""))

    live: set[str] = set()
    per_day: dict[str, int] = collections.defaultdict(int)
    peak = 0
    peak_at = None
    for e in lifecycle:
        key = e.get("sid") or f"{e.get('session')}#{e.get('window')}"
        if e.get("event") == "window_open":
            live.add(key)
        else:
            live.discard(key)
        day = str(e.get("ts", ""))[:10]
        if day:
            per_day[day] = max(per_day[day], len(live))
        if len(live) > peak:
            peak, peak_at = len(live), e.get("ts")

    daily = sorted(per_day.values())
    median_daily_peak = daily[len(daily) // 2] if daily else 0
    return {
        "peak": peak,
        "peak_at": peak_at,
        "median_daily_peak": median_daily_peak,
        "days": len(daily),
        "last_7": [per_day[d] for d in sorted(per_day)[-7:]],
        "opens": sum(1 for e in lifecycle if e.get("event") == "window_open"),
        "closes": sum(1 for e in lifecycle if e.get("event") in _CLOSING),
    }


def window(events: list[dict[str, Any]]) -> tuple[str, str]:
    """First and last timestamp present, for provenance strings."""
    stamps = [str(e.get("ts", "")) for e in events if e.get("ts")]
    if not stamps:
        return ("", "")
    return (min(stamps)[:10], max(stamps)[:10])
