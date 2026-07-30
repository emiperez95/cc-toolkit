"""Round-trips that carry no information.

A prompt of "yes", "continue" or "try again" is a full hand-back — ~16 min of elapsed time —
that transfers no instruction. Each class has a different permanent fix:

  approval      you saying yes to something that could have been pre-authorised
  continuation  the agent stopped when it had more to do
  rework        the agent did it wrong and you sent it back

Repeated *substantive* prompts are the other half: an instruction typed across many sessions is
a CLAUDE.md gap, and it costs a round-trip every time it recurs.

Overlap note: /insights ships 30-day friction-point analysis and may already cover part of this.
It has never been run here (no ~/.claude/usage-data). The output should say so.
"""
from __future__ import annotations

import collections

from lib import transcripts

MIN_PER_ROUNDTRIP = 16.5
REPEAT_THRESHOLD = 3      # a prompt typed this many times is a config gap
MIN_SUBSTANTIVE_LEN = 25  # shorter than this is steering, not instruction


def run(ctx) -> dict:
    sessions = ctx["sessions"]
    coverage = ctx["session_coverage"]
    if not sessions:
        return {"id": "repeated-steering", "status": "SKIP", "headline": "no transcripts in window"}

    steering = collections.Counter()
    steering_examples: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    substantive = collections.Counter()
    total = 0

    for s in sessions:
        for prompt in s["typed"]:
            total += 1
            kind = transcripts.classify_steering(prompt)
            if kind:
                steering[kind] += 1
                steering_examples[kind][transcripts.normalise(prompt)] += 1
            elif len(prompt) >= MIN_SUBSTANTIVE_LEN:
                substantive[transcripts.normalise(prompt)] += 1

    steer_total = sum(steering.values())
    repeated = [(p, n) for p, n in substantive.most_common(40) if n >= REPEAT_THRESHOLD]

    fires = steer_total > 0 or bool(repeated)
    return {
        "id": "repeated-steering",
        "status": "ACTION" if fires else "PASS",
        "headline": "Round-trips that carry no instruction",
        "detail": (
            f"{steer_total} of {total:,} typed prompts ({100 * steer_total / max(total, 1):.0f}%) "
            f"were pure steering — "
            + ", ".join(f"{k} ×{v}" for k, v in steering.most_common())
            + f". That is roughly {steer_total * MIN_PER_ROUNDTRIP / 60:.0f}h of elapsed waiting "
              f"spent transferring no information."
        ),
        "evidence": {
            "total_prompts": total,
            "steering_total": steer_total,
            "by_kind": dict(steering),
            "examples": {k: dict(v.most_common(5)) for k, v in steering_examples.items()},
            "repeated_instructions": [{"prompt": p[:120], "times": n} for p, n in repeated[:10]],
            "coverage": coverage,
        },
        "provenance": f"transcripts · {coverage['files_read']} files · {coverage['window_days']}d",
        "threshold": "any steering class > 0, or an instruction repeated ≥3 times",
        "action": {
            "grammar": "WHEN a round-trip carries no instruction, THEN remove the need for it.",
            "fixes": [
                {"class": "approval", "n": steering.get("approval", 0),
                 "fix": "pre-authorise the specific action with a permission rule, or use an "
                        "auto/acceptEdits mode for the session — see permission-surface"},
                {"class": "continuation", "n": steering.get("continuation", 0),
                 "fix": "the agent stops with work left. A CLAUDE.md line stating the "
                        "completion bar is the cheap fix; a Stop hook is the expensive one and "
                        "must wait for the policy patch"},
                {"class": "rework", "n": steering.get("rework", 0),
                 "fix": "the brief was ambiguous — this is a CLAUDE.md or prompt-template gap, "
                        "not an agent defect"},
            ],
            "repeated_instruction_fix": "each repeated instruction belongs in that project's "
                                        "CLAUDE.md; it currently costs a round-trip per session",
        } if fires else None,
        "caveats": [
            "/insights ships 30-day friction analysis and may overlap — it has never been run "
            "here, so run it once before building on this",
            "single-letter prompts ('c', 'a') are inferred as steering and may be project shorthand",
        ],
    }
