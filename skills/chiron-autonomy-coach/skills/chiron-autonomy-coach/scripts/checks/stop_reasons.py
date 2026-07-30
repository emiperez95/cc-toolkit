"""Why does the agent hand control back?

Every hand-back costs ~16 min of elapsed time, so the MIX of reasons is the whole optimisation
target. Read from real transcript fields rather than inferred from prompt text:

  message.stop_reason == 'end_turn'   the agent decided it was done
  message.stop_reason == 'tool_use'   the agent kept working (not a hand-back)
  toolDenialKind                      a tool was refused — by a human, or by a rule
  subtype == 'compact_boundary'       context ran out mid-task
  subtype == 'scheduled_task_fire'    the turn started WITHOUT a human

That last one matters beyond this check: `root-census` reports zero non-human roots from the
entrypoint census, but scheduled fires are present in the transcripts. The census is
undercounting, exactly as its own caveat warns.

The ratio to watch is turns-per-handback: how much work the agent completes per interruption of
your attention. Raising it is the same lever as raising unattended runtime.
"""
from __future__ import annotations

from lib import transcripts


def run(ctx) -> dict:
    sessions = ctx["sessions"]
    coverage = ctx["session_coverage"]
    if not sessions:
        return {"id": "stop-reasons", "status": "SKIP", "headline": "no transcripts in window"}

    end_turns = sum(s["end_turns"] for s in sessions)
    tool_uses = sum(s["tool_uses"] for s in sessions)
    compactions = sum(s["compactions"] for s in sessions)
    scheduled = sum(s["scheduled_fires"] for s in sessions)
    rejected = sum(s["denials"].get("user-rejected", 0) for s in sessions)
    by_rule = sum(s["denials"].get("permission-rule", 0) for s in sessions)

    steering = {"approval": 0, "continuation": 0, "rework": 0}
    typed = 0
    for s in sessions:
        for prompt in s["typed"]:
            typed += 1
            kind = transcripts.classify_steering(prompt)
            if kind:
                steering[kind] += 1

    work_per_handback = tool_uses / end_turns if end_turns else 0
    eliminable = sum(steering.values()) + sum(s["interruptions"] for s in sessions)

    modes: dict[str, int] = {}
    for s in sessions:
        for mode, n in s["permission_modes"].items():
            modes[mode] = modes.get(mode, 0) + n

    return {
        "id": "stop-reasons",
        "status": "FINDING",
        "headline": "What ends a turn",
        "detail": (
            f"{tool_uses:,} tool turns against {end_turns:,} hand-backs — the agent completes "
            f"{work_per_handback:.0f} tool steps per interruption of your attention. "
            f"{eliminable} of {typed:,} round-trips carried no new instruction and are the "
            f"addressable set."
        ),
        "evidence": {
            "tool_turns": tool_uses,
            "hand_backs": end_turns,
            "work_per_handback": round(work_per_handback, 1),
            "typed_roundtrips": typed,
            "steering": steering,
            "interruptions": sum(s["interruptions"] for s in sessions),
            "eliminable_roundtrips": eliminable,
            "compactions": compactions,
            "scheduled_task_fires": scheduled,
            "tool_denials": {"user_rejected": rejected, "permission_rule": by_rule},
            "permission_modes": modes,
            "coverage": coverage,
        },
        "provenance": f"transcripts · {coverage['files_read']} files · {coverage['window_days']}d",
        "threshold": "reported — the mix is the target, not any single value",
        "action": None,
        "caveats": [
            (f"{scheduled} scheduled_task_fire events are present, so work HAS started without a "
             f"keystroke — root-census reports zero because the entrypoint census cannot see "
             f"this, which is the undercount its own caveat predicts")
            if scheduled else "no scheduled task fires in window",
            f"{compactions} compactions: context ran out mid-task, each costing a reload",
        ],
    }
