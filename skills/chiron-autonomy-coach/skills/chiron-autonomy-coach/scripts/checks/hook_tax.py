"""How much wall-clock time do hooks add to every agent turn?

Hook latency is a direct tax on autonomous runtime (A), which is the lever that governs how
many agents one human can sustain. A slow hook on PostToolUse is paid on EVERY tool call.

Validated against a real change: removing the claude-logging hooks on 2026-07-29 23:39 took
total hook wall-time from 14.1 s/h to 0.56 s/h — a 25x reduction. The worst offender was
SubagentStop at a 5,077ms median (two duckdb process spawns per event), ~76s of pure overhead
per 15-subagent athena run.

/doctor flags slow hooks but does not attribute cost per hook or track it over time.
"""
from __future__ import annotations

import statistics

from lib import loki

MEDIAN_MS_THRESHOLD = 500

# Cost PER EVENT, not per hour. The original gate was `total > 5.0 s/h`, which scales with
# tool-call volume: on 2026-08-02 it fired at 10.28 s/h while the slowest hook sat at 45ms
# median — nine minutes of hook time spread over 8,515 events, i.e. 29ms each. A busier fleet
# trips that gate harder, so the check punished exactly the thing it exists to protect.
# Mean ms/event is volume-independent, and 150ms is ~6% of the 2.4s median agent turn.
MEAN_MS_PER_EVENT_THRESHOLD = 150
WINDOW_HOURS = 24


def run(ctx) -> dict:
    if not loki.available():
        return {"id": "hook-tax", "status": "SKIP", "headline": "Loki unavailable"}

    records = loki.events("hook_execution_complete", hours=WINDOW_HOURS)
    if not records:
        return {
            "id": "hook-tax", "status": "SKIP",
            "headline": "no hook_execution_complete events in window",
            "caveats": ["metadata must be filtered with `|`, not the stream selector — "
                        "{event_name=...} silently returns zero"],
        }

    by_hook: dict[str, list[float]] = {}
    for rec in records:
        raw = rec.get("total_duration_ms")
        if raw is None:
            continue
        try:
            by_hook.setdefault(rec.get("hook_name", "?"), []).append(float(raw))
        except ValueError:
            continue

    rows = []
    for name, values in by_hook.items():
        values.sort()
        rows.append({
            "hook": name,
            "n": len(values),
            "median_ms": round(statistics.median(values)),
            "p90_ms": round(values[int(0.9 * len(values))]),
            "total_s": round(sum(values) / 1000, 1),
        })
    rows.sort(key=lambda r: -r["total_s"])

    total_s = sum(r["total_s"] for r in rows)
    per_hour = total_s / WINDOW_HOURS
    measured = sum(r["n"] for r in rows)
    mean_ms = (total_s * 1000 / measured) if measured else 0.0
    slow = [r for r in rows if r["median_ms"] > MEDIAN_MS_THRESHOLD]
    fires = bool(slow) or mean_ms > MEAN_MS_PER_EVENT_THRESHOLD

    return {
        "id": "hook-tax",
        "status": "ACTION" if fires else "PASS",
        "headline": ("Hooks are taxing every agent turn" if fires
                     else "Hook overhead is negligible"),
        "detail": (
            f"{mean_ms:.0f}ms of hook time per tool call ({total_s:.1f}s over {WINDOW_HOURS}h, "
            f"{measured:,} events). "
            + (f"Slowest: {slow[0]['hook']} at {slow[0]['median_ms']}ms median."
               if slow else f"Worst is {rows[0]['hook']} at {rows[0]['median_ms']}ms median.")
        ),
        "evidence": {"per_hook": rows[:10], "total_s": total_s, "per_hour": round(per_hour, 2),
                     "mean_ms_per_event": round(mean_ms, 1), "events": len(records)},
        "provenance": f"Loki hook_execution_complete · {WINDOW_HOURS}h",
        "threshold": f"any hook median > {MEDIAN_MS_THRESHOLD}ms, or mean > "
                     f"{MEAN_MS_PER_EVENT_THRESHOLD}ms per event",
        "action": {
            "grammar": f"WHEN a hook exceeds {MEDIAN_MS_THRESHOLD}ms median, THEN make it async "
                       "or remove it.",
            "slow_hooks": slow,
        } if fires else None,
        "caveats": [
            "a hook that spawns a subprocess per event is the usual cause — "
            "two duckdb spawns cost 5s on SubagentStop before 2026-07-29",
            f"per_hour ({per_hour:.2f} s/h) is reported but NOT a gate: it rises with tool-call "
            "volume, so a busier fleet trips it without any hook getting slower",
        ],
    }
