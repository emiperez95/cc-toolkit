"""How many times does the agent hand control back, and what does that cost in elapsed time?

The round-trip is the unit of cost. Measured: the agent works 2.4s per turn while a human stop
costs a median 16.5 min of wall-clock — a ~52:1 ratio. Task duration is therefore almost
entirely a function of round-trip COUNT, not agent speed.

This check names the projects where round-trips concentrate, which is where a `/doctor` pass or
a CLAUDE.md change buys the most elapsed time back.
"""
from __future__ import annotations

import collections
import statistics

from lib import transcripts

# Median human wait measured from this corpus. Used only to translate counts into an
# order-of-magnitude cost; see caveats — it includes time away from the machine.
MIN_PER_ROUNDTRIP = 16.5
HEAVY_SESSION = 30  # round-trips in one session before it counts as conversation-heavy
# A /doctor pass fixes a project's standing config. A single expensive session in a
# short-lived worktree is a fact about that TASK, not about a project worth drilling into —
# and the worktree is often already deleted. Only recurring projects get a drilldown.
MIN_SESSIONS_FOR_DRILLDOWN = 3


def run(ctx) -> dict:
    sessions = ctx["sessions"]
    coverage = ctx["session_coverage"]
    if not sessions:
        return {"id": "roundtrip-cost", "status": "SKIP", "headline": "no transcripts in window"}

    counts = sorted(s["roundtrips"] for s in sessions if s["roundtrips"])
    if not counts:
        return {"id": "roundtrip-cost", "status": "SKIP", "headline": "no typed prompts in window"}

    by_project: dict[str, dict] = collections.defaultdict(
        lambda: {"sessions": 0, "roundtrips": 0, "heavy": 0})
    for s in sessions:
        label = transcripts.project_label(s["project"])
        node = by_project[label]
        node["sessions"] += 1
        node["roundtrips"] += s["roundtrips"]
        if s["roundtrips"] >= HEAVY_SESSION:
            node["heavy"] += 1

    ranked = sorted(
        ({"project": k, **v, "per_session": round(v["roundtrips"] / max(v["sessions"], 1), 1)}
         for k, v in by_project.items()),
        key=lambda r: -r["roundtrips"],
    )
    total = sum(counts)
    heavy = [s for s in sessions if s["roundtrips"] >= HEAVY_SESSION]

    return {
        "id": "roundtrip-cost",
        "status": "FINDING",
        "headline": "Task time is round-trips, not agent speed",
        "detail": (
            f"{total:,} typed round-trips across {len(counts)} sessions — median "
            f"{statistics.median(counts):.0f} per session, p90 "
            f"{counts[int(0.9 * len(counts))]}, max {counts[-1]}. At ~{MIN_PER_ROUNDTRIP:.0f} min "
            f"of elapsed time per hand-back, the median session spans "
            f"{statistics.median(counts) * MIN_PER_ROUNDTRIP / 60:.1f}h of waiting while the "
            f"agent works for seconds at a time."
        ),
        "evidence": {
            "total_roundtrips": total,
            "sessions": len(counts),
            "median": statistics.median(counts),
            "p90": counts[int(0.9 * len(counts))],
            "max": counts[-1],
            "by_project": ranked[:10],
            "heavy_sessions": len(heavy),
            "coverage": coverage,
        },
        "provenance": f"transcripts · {coverage['files_read']} files · {coverage['window_days']}d",
        "threshold": "reported — ranks where to spend effort, does not gate",
        "action": {
            "grammar": "WHEN one project dominates round-trips, THEN drill into it.",
            "drilldown": [
                f"run /doctor in {r['project']} — {r['roundtrips']} round-trips over "
                f"{r['sessions']} sessions ({r['per_session']}/session)"
                for r in ranked if r["sessions"] >= MIN_SESSIONS_FOR_DRILLDOWN
            ][:3],
            "one_off_heavy": [
                f"{r['project']}: {r['roundtrips']} round-trips in a single session"
                for r in ranked
                if r["sessions"] < MIN_SESSIONS_FOR_DRILLDOWN and r["roundtrips"] >= HEAVY_SESSION
            ][:5],
            "note": "/doctor is interactive-only and cannot be captured programmatically; this "
                    "check decides WHERE to run it, which /doctor cannot do for itself.",
        },
        "caveats": [
            f"the {MIN_PER_ROUNDTRIP:.0f}-min multiplier includes time away from the machine — "
            "round-trip COUNT is the trustworthy number, elapsed hours are indicative only",
            "a high count is not automatically bad: exploratory work is legitimately conversational",
        ],
    }
