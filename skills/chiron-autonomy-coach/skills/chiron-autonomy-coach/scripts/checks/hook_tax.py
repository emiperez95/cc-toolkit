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
TOTAL_SEC_PER_HOUR_THRESHOLD = 5.0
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
    slow = [r for r in rows if r["median_ms"] > MEDIAN_MS_THRESHOLD]
    fires = bool(slow) or per_hour > TOTAL_SEC_PER_HOUR_THRESHOLD

    return {
        "id": "hook-tax",
        "status": "ACTION" if fires else "PASS",
        "headline": ("Hooks are taxing every agent turn" if fires
                     else "Hook overhead is negligible"),
        "detail": (
            f"{total_s:.1f}s of hook wall-time over {WINDOW_HOURS}h ({per_hour:.2f} s/h). "
            + (f"Slowest: {slow[0]['hook']} at {slow[0]['median_ms']}ms median."
               if slow else f"Worst is {rows[0]['hook']} at {rows[0]['median_ms']}ms median.")
        ),
        "evidence": {"per_hook": rows[:10], "total_s": total_s, "per_hour": round(per_hour, 2),
                     "events": len(records)},
        "provenance": f"Loki hook_execution_complete · {WINDOW_HOURS}h",
        "threshold": f"any hook median > {MEDIAN_MS_THRESHOLD}ms, or total > "
                     f"{TOTAL_SEC_PER_HOUR_THRESHOLD} s/h",
        "action": {
            "grammar": "WHEN a hook exceeds 500ms median, THEN make it async or remove it.",
            "slow_hooks": slow,
        } if fires else None,
        "caveats": ["a hook that spawns a subprocess per event is the usual cause — "
                    "two duckdb spawns cost 5s on SubagentStop before 2026-07-29"],
    }
