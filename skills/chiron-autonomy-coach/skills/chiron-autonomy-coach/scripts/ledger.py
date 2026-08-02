#!/usr/bin/env python3
"""The ledger: every recommendation records a prediction, and the next run scores it.

This is what separates the skill from a report generator. A recommendation that is never
checked is an opinion. Four outcomes:

  NEW               recorded this run, nothing to score yet (run 1 is all NEW)
  NOT-APPLIED       the artifact was never installed; carry forward unchanged, do not re-argue
  HIT               the metric reached its target -> RETIRE the check, announce the retirement
  APPLIED-AND-MISSED  the intervention happened and the number did not move. The causal theory
                      is FALSIFIED. Retire the recommendation, and the next finding on that
                      metric must name what was disproved.

That last state is the important one. Without it the skill can recommend the same thing forever
while the number never moves.

Usage:
    python3 ledger.py score --results out.json      # score open predictions
    python3 ledger.py record --results out.json --id ID --metric M --target T --by DATE
    python3 ledger.py show
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os

LEDGER = os.path.expanduser("~/.hive/cache/chiron/ledger.json")


def _load() -> dict:
    if not os.path.exists(LEDGER):
        return {"predictions": [], "retired": []}
    try:
        with open(LEDGER) as fh:
            return json.load(fh)
    except Exception:
        return {"predictions": [], "retired": []}


def _save(data: dict) -> None:
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    tmp = LEDGER + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(data, fh, indent=2)
    os.replace(tmp, LEDGER)  # atomic, same idiom hive uses


def _metric_value(results: dict, check_id: str, path: str):
    """Pull a dotted path out of a check's evidence: 'readonly_safe' or 'counts.deny'."""
    for check in results.get("checks", []):
        if check.get("id") != check_id:
            continue
        node = check.get("evidence", {})
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return None
            node = node[part]
        return node
    return None


def score(results: dict) -> list[dict]:
    data = _load()
    today = dt.date.today().isoformat()
    scored = []

    for pred in data["predictions"]:
        if pred.get("outcome"):
            continue
        current = _metric_value(results, pred["check"], pred["metric"])
        pred["current"] = current
        pred["last_scored"] = today

        if current is None:
            pred["state"] = "UNMEASURABLE"
        elif pred.get("applied") is False:
            # Never installed. Carry forward unchanged — do not re-argue it every week.
            pred["state"] = "NOT-APPLIED"
        elif current <= pred["target"]:
            pred["state"] = "HIT"
            pred["outcome"] = "retired"
            data["retired"].append({**pred, "retired_on": today})
        elif today > pred["by"]:
            # Applied, deadline passed, number did not move: the causal theory is wrong.
            pred["state"] = "APPLIED-AND-MISSED"
            pred["outcome"] = "falsified"
            data["retired"].append({**pred, "retired_on": today, "falsified": True})
        else:
            pred["state"] = "OPEN"
        scored.append(pred)

    data["predictions"] = [p for p in data["predictions"] if not p.get("outcome")]
    _save(data)
    return scored


def record(check: str, metric: str, target: float, by: str, baseline, applied: bool) -> dict:
    data = _load()
    pred = {
        "check": check, "metric": metric, "target": target, "by": by,
        "baseline": baseline, "applied": applied,
        "recorded": dt.date.today().isoformat(), "state": "NEW",
    }
    data["predictions"].append(pred)
    _save(data)
    return pred


def apply(check: str, metric: str | None = None) -> list[dict]:
    """Mark an open prediction's intervention as installed.

    Without this the loop cannot close: `applied` was only settable at record time, and score()
    short-circuits to NOT-APPLIED before it ever compares against the target — so a prediction
    recorded before the fix landed stayed NOT-APPLIED forever, no matter what the metric did.
    Flipping it is what arms APPLIED-AND-MISSED, the one state that can falsify a causal theory.
    """
    data = _load()
    touched = []
    for pred in data["predictions"]:
        if pred["check"] != check or pred.get("outcome"):
            continue
        if metric and pred["metric"] != metric:
            continue
        pred["applied"] = True
        pred["applied_on"] = dt.date.today().isoformat()
        touched.append(pred)
    if touched:
        _save(data)
    return touched


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("score"); s.add_argument("--results", required=True)
    r = sub.add_parser("record")
    r.add_argument("--check", required=True); r.add_argument("--metric", required=True)
    r.add_argument("--target", type=float, required=True); r.add_argument("--by", required=True)
    r.add_argument("--baseline"); r.add_argument("--applied", action="store_true")
    a = sub.add_parser("apply", help="mark a prediction's intervention as installed")
    a.add_argument("--check", required=True); a.add_argument("--metric")
    sub.add_parser("show")

    args = ap.parse_args()
    if args.cmd == "score":
        with open(args.results) as fh:
            print(json.dumps(score(json.load(fh)), indent=2))
    elif args.cmd == "record":
        print(json.dumps(record(args.check, args.metric, args.target, args.by,
                                args.baseline, args.applied), indent=2))
    elif args.cmd == "apply":
        touched = apply(args.check, args.metric)
        if not touched:
            print(f"no open prediction for {args.check}"
                  + (f" / {args.metric}" if args.metric else ""))
            return 1
        print(json.dumps(touched, indent=2))
    else:
        print(json.dumps(_load(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
