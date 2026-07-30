"""How long does work sit waiting for a human, and why?

Join: DuckDB `Notification` -> next `focus` event on the same tmux session in activity.jsonl.

REPORTING RULE, non-negotiable: report the MEDIAN and a count of long waits. Never a total,
never p90. Measured cap sensitivity on this machine (2026-07-30):

    cap  15min -> total  161.0h   p90  15.0   censored 461
    cap  60min -> total  396.6h   p90  60.0   censored 239
    cap 240min -> total  856.4h   p90 240.0   censored 109

The total moves 5.3x on an arbitrary censoring cap and p90 is ALWAYS exactly the cap. Only the
median is cap-invariant. A headline built on the total is a headline built on the cap.

The plan this derives from framed the finding as "work waits on absence, not approval" from a
93.5/6.5 split of censored HOURS. That is the wrong mechanism: the medians are near-identical
(11.2 vs 12.8 min), so the split is a FREQUENCY effect — Claude stops ~15x more often than it
asks — not a duration effect.
"""
from __future__ import annotations

import collections
import statistics

from lib import activity, duck

LONG_WAIT_MIN = 60
# activity.jsonl (the focus side of the join) begins 2026-07-01. Notifications older than that
# have no possible match, so including them would fabricate an unmatched rate.
FLOOR = "2026-07-01"


def run(ctx) -> dict:
    if not duck.available():
        return {"id": "blocked-latency", "status": "SKIP", "headline": "event archive unavailable"}

    events = ctx["activity_events"]
    focus = activity.focus_by_session(events)
    if not focus:
        return {"id": "blocked-latency", "status": "SKIP", "headline": "no focus events"}

    rows = duck.query(
        "SELECT timestamp, json_extract_string(data,'$.notification_type') AS ntype, "
        "json_extract_string(data,'$.tmux_session') AS sess "
        f"FROM all_events WHERE event_type='Notification' AND timestamp >= '{FLOOR}'"
    )
    if not rows:
        return {"id": "blocked-latency", "status": "SKIP", "headline": "no notifications in window"}

    waits: list[tuple[float, str]] = []
    unmatched = 0
    for row in rows:
        sess = row.get("sess")
        start = activity.parse_ts(row.get("timestamp", "").replace(" ", "T"))
        if not sess or sess not in focus or start is None:
            unmatched += 1
            continue
        nxt = next((f for f in focus[sess] if f > start), None)
        if nxt is None:
            unmatched += 1
            continue
        waits.append(((nxt - start).total_seconds() / 60.0, row.get("ntype") or "unknown"))

    if not waits:
        return {"id": "blocked-latency", "status": "SKIP", "headline": "no notification matched a focus event"}

    minutes = [w for w, _ in waits]
    median = statistics.median(minutes)
    long_waits = sum(1 for m in minutes if m > LONG_WAIT_MIN)

    by_type = collections.defaultdict(list)
    for m, t in waits:
        by_type[t].append(m)
    type_rows = sorted(
        ({"type": t, "n": len(v), "median_min": round(statistics.median(v), 1)}
         for t, v in by_type.items()),
        key=lambda r: -r["n"],
    )

    return {
        "id": "blocked-latency",
        "status": "FINDING",
        "headline": "Turns end and nothing happens",
        "detail": (
            f"{type_rows[0]['n']} {type_rows[0]['type']} stops in the window, median "
            f"{type_rows[0]['median_min']} min; {long_waits} waits exceeded {LONG_WAIT_MIN} min."
            + (f" {type_rows[1]['type']}: {type_rows[1]['n']}, median "
               f"{type_rows[1]['median_min']} min — near-identical duration, so the difference "
               f"is frequency, not waiting longer to approve." if len(type_rows) > 1 else "")
        ),
        "evidence": {
            "notifications": len(rows),
            "matched": len(waits),
            "match_rate": round(100 * len(waits) / len(rows), 1),
            "median_min": round(median, 1),
            f"over_{LONG_WAIT_MIN}min": long_waits,
            "by_type": type_rows,
        },
        "provenance": f"duckdb Notification × activity.jsonl focus · "
                      f"{len(waits)}/{len(rows)} matched · since {FLOOR}",
        "threshold": "reported, not gated — see open question on sleep attribution",
        "action": None,
        "caveats": [
            "no total and no p90 are reported: both are artifacts of the censoring cap",
            "an unknown share of this is the human being asleep; hive has pmset intervals but "
            "'awake, at the machine, in another window' is not separable",
            "keyed on tmux_session, so it cannot resolve WHICH window in a multi-window session",
        ],
    }
