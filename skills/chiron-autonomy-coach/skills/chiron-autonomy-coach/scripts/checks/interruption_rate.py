"""How often does the agent get stopped mid-flight, and where?

An interruption is the most expensive round-trip there is. It means the agent worked in the
wrong direction until a human noticed — so the cost is the wasted work PLUS the hand-back PLUS
re-briefing. A tool rejection (`toolDenialKind: user-rejected`) is the same failure caught one
step earlier.

Crucially this is a BRIEFING defect, not an agent defect. A project with a high interruption
rate is a project whose CLAUDE.md or task framing is not carrying enough context — which is the
one place CLAUDE.md length is worth paying for.
"""
from __future__ import annotations

import collections

from lib import transcripts

RATE_THRESHOLD = 0.08  # interruptions per round-trip before it is worth acting on
MIN_SESSIONS = 3       # do not rank a project on one noisy session


def run(ctx) -> dict:
    sessions = ctx["sessions"]
    coverage = ctx["session_coverage"]
    if not sessions:
        return {"id": "interruption-rate", "status": "SKIP", "headline": "no transcripts in window"}

    total_int = sum(s["interruptions"] for s in sessions)
    total_rt = sum(s["roundtrips"] for s in sessions)
    rejected = sum(s["denials"].get("user-rejected", 0) for s in sessions)
    by_rule = sum(s["denials"].get("permission-rule", 0) for s in sessions)

    per_project: dict[str, dict] = collections.defaultdict(
        lambda: {"sessions": 0, "interruptions": 0, "roundtrips": 0, "rejected": 0})
    for s in sessions:
        node = per_project[transcripts.project_label(s["project"])]
        node["sessions"] += 1
        node["interruptions"] += s["interruptions"]
        node["roundtrips"] += s["roundtrips"]
        node["rejected"] += s["denials"].get("user-rejected", 0)

    ranked = []
    for name, v in per_project.items():
        if v["sessions"] < MIN_SESSIONS or not v["roundtrips"]:
            continue
        rate = v["interruptions"] / v["roundtrips"]
        ranked.append({"project": name, "rate": round(rate, 3), **v})
    ranked.sort(key=lambda r: -r["rate"])

    overall = total_int / total_rt if total_rt else 0
    hot = [r for r in ranked if r["rate"] >= RATE_THRESHOLD]
    fires = bool(hot) or overall >= RATE_THRESHOLD

    return {
        "id": "interruption-rate",
        "status": "ACTION" if fires else "PASS",
        "headline": "Work thrown away before it lands",
        "detail": (
            f"{total_int} interruptions and {rejected} rejected tool calls across "
            f"{total_rt:,} round-trips ({100 * overall:.1f}%). "
            + (f"Concentrated in {hot[0]['project']} at {100 * hot[0]['rate']:.0f}%."
               if hot else "No project is above threshold.")
        ),
        "evidence": {
            "interruptions": total_int,
            "user_rejected_tools": rejected,
            "blocked_by_permission_rule": by_rule,
            "roundtrips": total_rt,
            "overall_rate": round(overall, 3),
            "by_project": ranked[:10],
            "coverage": coverage,
        },
        "provenance": f"transcripts · {coverage['files_read']} files · {coverage['window_days']}d",
        "threshold": f"interruptions per round-trip >= {RATE_THRESHOLD:.0%} in a project with "
                     f">= {MIN_SESSIONS} sessions",
        "action": {
            "grammar": "WHEN a project's interruption rate is high, THEN fix the briefing, "
                       "not the agent.",
            "targets": [f"{r['project']}: {r['interruptions']} interruptions in "
                        f"{r['roundtrips']} round-trips ({100 * r['rate']:.0f}%)" for r in hot[:3]],
            "drilldown": [f"run /doctor in {r['project']} and review its CLAUDE.md for missing "
                          f"context" for r in hot[:2]],
        } if fires else None,
        "caveats": [
            "an interruption can also mean you changed your mind, which is not a defect",
            f"{by_rule} tool calls were blocked by a permission RULE rather than by hand — those "
            "cost nothing and are the desired shape",
        ],
    }
