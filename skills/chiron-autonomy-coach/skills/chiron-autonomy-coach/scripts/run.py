#!/usr/bin/env python3
"""chiron — run all Phase 1 checks and emit JSON on stdout.

Deterministic. No LLM in this path: twelve of the numbers here must be exact, and a model in
the loop adds latency, cost, and a chance to hallucinate the one figure that must be right.
The skill's model-side job is only: score the ledger, apply the 3-finding cap, write artifacts,
and ask.

Usage:
    python3 run.py                # all checks, JSON
    python3 run.py --check ID     # one check
    python3 run.py --list         # check ids
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from checks import (  # noqa: E402
    auth_profile_drift,
    blocked_latency,
    hook_tax,
    interruption_rate,
    permission_surface,
    repeated_steering,
    root_census,
    roundtrip_cost,
    stop_reasons,
    supervision_capacity,
    worktree_drift,
)
from lib import activity, duck, loki, transcripts  # noqa: E402

# Two groups with different cadences and different units of analysis.
#
#   fleet    — state of the machine: what is configured, what is stuck, what has accumulated.
#              Weekly. Reads Prometheus/Loki/DuckDB/config.
#   latency  — cost of a task in ELAPSED time: how many times the agent hands control back.
#              Reads transcripts, which is expensive, so it is opt-in rather than weekly.
#
# The split exists because the agent is never the bottleneck: measured at ~52:1, human wait to
# agent work. Fleet checks tell you what is broken; latency checks tell you what is slow.
GROUPS = {
    "fleet": [
        permission_surface,
        worktree_drift,
        hook_tax,
        blocked_latency,
        supervision_capacity,
        root_census,
    ],
    "latency": [
        roundtrip_cost,
        auth_profile_drift,
        stop_reasons,
        repeated_steering,
        interruption_rate,
    ],
}

# Order matters within fleet: blocked_latency feeds supervision_capacity.
CHECKS = GROUPS["fleet"] + GROUPS["latency"]

# Prometheus and Loki both began 2026-07-28. No trend claim may be made from either until
# there are two weeks of history to compare.
TREND_UNLOCK = "2026-08-11"


def unattended_runtime_min(events, floor: str = "2026-07-01") -> float | None:
    """Median A: focus -> next Notification on the same session.

    The inverse leg of the blocked join. This is how long an agent runs before it needs a
    human, which is the numerator of the supervision-capacity model.
    """
    if not duck.available():
        return None
    rows = duck.query(
        "SELECT timestamp, json_extract_string(data,'$.tmux_session') AS sess "
        f"FROM all_events WHERE event_type='Notification' AND timestamp >= '{floor}'"
    )
    notifs: dict[str, list] = {}
    for r in rows:
        stamp = activity.parse_ts((r.get("timestamp") or "").replace(" ", "T"))
        if r.get("sess") and stamp:
            notifs.setdefault(r["sess"], []).append(stamp)
    for k in notifs:
        notifs[k].sort()

    runs = []
    for sess, stamps in activity.focus_by_session(events).items():
        if sess not in notifs:
            continue
        for f in stamps:
            nxt = next((n for n in notifs[sess] if n > f), None)
            if nxt:
                runs.append((nxt - f).total_seconds() / 60.0)
    return statistics.median(runs) if runs else None


def data_health(events) -> dict:
    integrity = activity.integrity()
    first, last = activity.window(events)
    loki_hours = loki.first_entry_age_hours() if loki.available() else None
    return {
        "activity_jsonl": {
            "span": f"{first} .. {last}",
            "objects": integrity["objects"],
            "interleaved_lines": integrity["interleaved_lines"],
            # hive's append was non-atomic until 2026-07-30 (writeln! split the JSON and the
            # newline into two syscalls, so concurrent hooks interleaved). Fixed upstream, but
            # the historical lines remain, so the raw_decode reader stays.
            "note": ("interleaved lines are pre-2026-07-30 damage from a non-atomic append, "
                     "since fixed upstream; parsed with raw_decode regardless"),
        },
        "loki": {"hours": round(loki_hours, 1) if loki_hours else None},
        "duckdb": {
            "available": duck.available(),
            "tool_tier_ends": duck.TOOL_TIER_ENDS,
            "note": "lifecycle events run to retirement 2026-07-29; the tool tier stops "
                    "2026-02-16. Never draw a line across that gap.",
        },
        "trend_claims_unlock": TREND_UNLOCK,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", help="run a single check by id")
    ap.add_argument("--group", choices=sorted(GROUPS), help="run one group (default: all)")
    ap.add_argument("--days", type=int, default=transcripts.WINDOW_DAYS, help="transcript window for latency checks")
    ap.add_argument("--limit", type=int, default=250, help="max transcripts to read")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    selected = GROUPS[args.group] if args.group else CHECKS
    if args.list:
        for group, mods in GROUPS.items():
            for m in mods:
                print(f"{group:8} {m.__name__.split('.')[-1].replace('_', '-')}")
        return 0

    events = activity.read_events()
    ctx: dict = {"activity_events": events}

    # Transcripts are only read when a latency check will actually use them — the corpus is
    # ~1,800 files and reading it for a fleet-only run would be pure waste.
    if any(m in GROUPS["latency"] for m in selected):
        sessions, coverage = transcripts.read_sessions(days=args.days, limit=args.limit)
        ctx["sessions"] = sessions
        ctx["session_coverage"] = coverage

    results = []
    for module in selected:
        name = module.__name__.split(".")[-1].replace("_", "-")
        if args.check and args.check != name:
            continue
        try:
            result = module.run(ctx)
        except Exception as exc:  # a broken check must not take the run down
            result = {"id": name, "status": "ERROR", "headline": f"{type(exc).__name__}: {exc}"}
        results.append(result)

        # Thread measured inputs forward to the capacity model.
        if result.get("id") == "blocked-latency" and result.get("status") == "FINDING":
            ctx["blocked_median_min"] = result["evidence"]["median_min"]
            ctx["unattended_median_min"] = unattended_runtime_min(events)

    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "checks": results,
        "summary": {
            "action": [r["id"] for r in results if r.get("status") == "ACTION"],
            "finding": [r["id"] for r in results if r.get("status") == "FINDING"],
            "quiet": [r["id"] for r in results if r.get("status") in {"PASS", "REPORT", "REFUSAL"}],
            "skipped": [r["id"] for r in results if r.get("status") in {"SKIP", "ERROR"}],
        },
        "data_health": data_health(events),
    }
    json.dump(payload, sys.stdout, indent=2, default=str)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
