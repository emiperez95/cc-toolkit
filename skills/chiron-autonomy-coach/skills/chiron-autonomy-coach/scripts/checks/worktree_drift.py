"""Does hive's worktree registry match what git actually has, and what is prunable?

Two distinct findings from one walk:

  drift     — git knows worktrees hive does not. Measured 2026-07-30: git 42, hive 30, 9 invisible
              (3 Codex, 6 Claude Code `agent-*` isolation worktrees). This grows as agent
              isolation gets used, and it is NOT the legacy shell-`wt` split-brain.
  mortality — registered worktrees with no running session that meet a conservative gate.

Language: say "no running session", never "dead". `hive wt delete` removes the directory AND
the branch, so the word choice matters for how safe deletion sounds.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess

STATE = os.path.expanduser("~/.hive/cache/worktrees.json")

MERGED_GATE_DAYS = 30
AGE_GATE_DAYS = 60


def _git(cwd: str, *args: str) -> str:
    try:
        out = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=30)
        return out.stdout.strip() if out.returncode == 0 else ""
    except Exception:
        return ""


def _tmux_sessions() -> set[str]:
    try:
        out = subprocess.run(["tmux", "list-sessions", "-F", "#{session_name}"],
                             capture_output=True, text=True, timeout=10)
        return set(out.stdout.split("\n")) if out.returncode == 0 else set()
    except Exception:
        return set()


def run(ctx) -> dict:
    if not os.path.exists(STATE):
        return {"id": "worktree-drift", "status": "SKIP", "headline": "no hive worktree registry"}

    reg = json.load(open(STATE)).get("worktrees", {})
    live_sessions = _tmux_sessions()
    reg_paths = {os.path.realpath(e["path"]): e for e in reg.values() if e.get("path")}

    # Every distinct main repo any registered worktree belongs to.
    mains: set[str] = set()
    for path in list(reg_paths):
        if os.path.isdir(path):
            common = _git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
            if common:
                mains.add(os.path.dirname(common))

    git_known: set[str] = set()
    for main in mains:
        for line in _git(main, "worktree", "list", "--porcelain").splitlines():
            if line.startswith("worktree "):
                git_known.add(os.path.realpath(line.split(" ", 1)[1]))

    unregistered = sorted(git_known - set(reg_paths) - mains)
    stale = sorted(set(reg_paths) - git_known)

    now = dt.datetime.now(dt.timezone.utc)
    prune, review, no_session = [], [], 0
    for path, entry in reg_paths.items():
        running = entry.get("session_name") in live_sessions
        if running:
            continue
        no_session += 1

        created = entry.get("created_at", "")
        try:
            age_days = (now - dt.datetime.fromisoformat(created.replace("Z", "+00:00"))).days
        except Exception:
            age_days = -1

        base = ""
        for cand in ("origin/main", "origin/master"):
            if _git(path, "rev-parse", "--verify", cand):
                base = cand
                break
        branch = entry.get("branch", "")
        merged = bool(base and branch and _git(path, "branch", "--merged", base) and
                      branch in _git(path, "branch", "--merged", base))

        row = {"key": f"{entry.get('project_key')}/{branch}", "path": path,
               "age_days": age_days, "base": base or "(no remote)", "merged": merged}
        # Conservative conjunctive gate. "No commit in 30d" alone cannot distinguish a parked
        # long-lived branch from an abandoned one, hence the age floor as well.
        if merged or (age_days > AGE_GATE_DAYS and age_days > MERGED_GATE_DAYS):
            prune.append(row)
        else:
            review.append(row)

    fires = bool(unregistered) or bool(prune)
    return {
        "id": "worktree-drift",
        "status": "ACTION" if fires else "PASS",
        "headline": "hive's worktree registry is behind what git actually has",
        "detail": (
            f"git knows {len(git_known)} worktrees across {len(mains)} repos; hive registered "
            f"{len(reg)}. {len(unregistered)} are invisible to hive. Separately, {no_session} of "
            f"{len(reg)} registered have no running session."
        ),
        "evidence": {
            "registered": len(reg), "git_known": len(git_known), "repos": len(mains),
            "unregistered": unregistered, "stale_registry_entries": stale,
            "no_running_session": no_session,
            "prune_candidates": sorted(prune, key=lambda r: -r["age_days"]),
            "review_bucket": sorted(review, key=lambda r: -r["age_days"]),
        },
        "provenance": f"worktrees.json + git worktree list --porcelain across {len(mains)} repos · now",
        "threshold": "unregistered > 0, or prune-gate matches > 0",
        "action": {
            "grammar": "WHEN a worktree is merged into its detected base, OR has no session and "
                       "exceeds 60 days, THEN delete it.",
            "prune_count": len(prune),
            "review_count": len(review),
            "counter_metric": "worktrees recreated within 14 days of a prune — if non-zero the "
                              "gate is too aggressive",
            "structural_fix": "`hive wt new` should hand back an idle registered worktree "
                              "instead of creating another. Launch cost, not disk, caps "
                              "sustainable concurrency.",
            "irreversible": True,
        } if fires else None,
        "caveats": [
            "`hive wt delete` removes the directory AND the branch",
            "base branch is detected per repo — hardcoding main yields an empty prune list",
        ],
    }
