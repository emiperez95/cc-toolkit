"""Did a session run under the wrong Claude identity for its project?

Projects can pin an auth profile (`auth_profile = "work"` in projects.toml), which hive turns
into `CLAUDE_CONFIG_DIR=~/.claude-work` when it creates the tmux session or window. Worktrees
inherit their parent project's profile.

**hive is not the leak.** All six of its window-creation paths pass the env — verified
2026-08-02 across `open_new_conversation`, `new_task_in_session`, thaw, resume, `wt new` and
`ensure_tmux_session`. What bypasses it is any launch hive did not make:

  - fleet / background dispatch (`claude --bg`, the daemon) — inherits the launcher's env
  - a manual `cd <worktree> && claude`
  - a session that predates the project being given an auth_profile

Those cannot be prevented from inside hive, so this check exists to make them VISIBLE. The
damage of a split profile is not that a session fails — it succeeds, quietly, and its history
lands in a directory nobody looks in. One worktree's four sessions were found split 2/2 across
both profiles, with the most recent (a fleet worker) on the wrong side.

Ground truth is the transcript's ROOT DIRECTORY, not anything the session self-reports: the
transcript is written wherever CLAUDE_CONFIG_DIR pointed, so its location is what the identity
actually was.
"""
from __future__ import annotations

import collections
import json
import os

from lib import transcripts

PROJECTS_TOML = os.path.expanduser("~/.hive/projects.toml")
WORKTREES_JSON = os.path.expanduser("~/.hive/cache/worktrees.json")


def _expected_profiles() -> dict[str, str]:
    """cwd prefix -> expected profile name. Longest prefix wins at lookup time."""
    try:
        import tomllib
        with open(PROJECTS_TOML, "rb") as fh:
            registry = tomllib.load(fh)
    except Exception:
        return {}

    expected: dict[str, str] = {}
    projects = registry.get("projects", {}) or {}
    # Five registered projects use `project_root = "~"` (spotify, zshrc-config, ssh-mac-mini,
    # tmux-config, 00-dashboard). A prefix match against $HOME claims EVERY session on the
    # machine, so any session under a non-default profile gets reported as drift from a project
    # it has nothing to do with. Roots at or above $HOME carry no locality and are skipped.
    home = os.path.realpath(os.path.expanduser("~"))
    for key, cfg in projects.items():
        root = (cfg or {}).get("project_root") or ""
        if not root:
            continue
        path = os.path.realpath(os.path.expanduser(root))
        if path == home or not path.startswith(home + "/"):
            continue
        expected[path] = (cfg.get("auth_profile") or "default")

    # Worktrees inherit the parent project's profile, and their paths live outside the
    # project root — so they need their own entries or every worktree looks unmatched.
    try:
        with open(WORKTREES_JSON) as fh:
            worktrees = json.load(fh).get("worktrees", {}) or {}
    except Exception:
        worktrees = {}
    for entry in worktrees.values():
        path = entry.get("path")
        key = entry.get("project_key")
        if not path or key not in projects:
            continue
        expected[os.path.realpath(os.path.expanduser(path))] = (
            (projects[key] or {}).get("auth_profile") or "default"
        )
    return expected


def _lookup(cwd: str, expected: dict[str, str]) -> tuple[str, str] | None:
    """Longest matching prefix, so a worktree beats its parent project."""
    real = os.path.realpath(cwd)
    best: tuple[str, str] | None = None
    for root, profile in expected.items():
        if real == root or real.startswith(root + "/"):
            if best is None or len(root) > len(best[0]):
                best = (root, profile)
    return best


def run(ctx) -> dict:
    sessions = ctx.get("sessions")
    coverage = ctx.get("session_coverage", {})
    if not sessions:
        return {"id": "auth-profile-drift", "status": "SKIP", "headline": "no transcripts in window"}

    expected = _expected_profiles()
    if not expected:
        return {"id": "auth-profile-drift", "status": "SKIP", "headline": "no project registry"}

    drifted = []
    checked = 0
    by_project: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)

    for s in sessions:
        cwd = s.get("project")
        if not cwd:
            continue
        hit = _lookup(cwd, expected)
        if hit is None:
            continue
        root, want = hit
        got = s.get("profile", "default")
        checked += 1
        label = transcripts.project_label(root)
        by_project[label][got] += 1
        if got != want:
            drifted.append({
                "project": label,
                "expected": want,
                "actual": got,
                "cwd": cwd,
                "transcript": os.path.basename(s["path"]),
                "roundtrips": s.get("roundtrips", 0),
            })

    split = {p: dict(c) for p, c in by_project.items() if len(c) > 1}
    fires = bool(drifted)

    return {
        "id": "auth-profile-drift",
        "status": "ACTION" if fires else "PASS",
        "headline": "Sessions running under the wrong Claude identity",
        "detail": (
            f"{len(drifted)} of {checked} sessions in profile-pinned projects ran under the wrong "
            f"identity. {len(split)} project(s) have history split across profiles, so their "
            f"transcripts sit in two directories."
            if fires else
            f"All {checked} sessions in profile-pinned projects ran under the expected identity."
        ),
        "evidence": {
            "checked": checked,
            "drifted": drifted[:12],
            "projects_with_split_history": split,
            "coverage": coverage,
        },
        "provenance": "transcript root dir (ground truth for CLAUDE_CONFIG_DIR) × projects.toml "
                      "auth_profile × worktrees.json",
        "threshold": "any session whose transcript profile != its project's auth_profile",
        "action": {
            "grammar": "WHEN a session must run as a specific identity, THEN launch it through "
                       "hive rather than around it.",
            "note": "hive already sets CLAUDE_CONFIG_DIR on every path it controls. The drift "
                    "comes from launches it does not make — fleet/background dispatch, or a "
                    "manual `cd && claude`. There is no hive-side fix; the options are to start "
                    "those sessions via hive, or to export CLAUDE_CONFIG_DIR in the shell for "
                    "those directories.",
            "affected": sorted({d["project"] for d in drifted}),
        } if fires else None,
        "caveats": [
            "a session predating the project's auth_profile setting is drift by history, not by "
            "launch path — check the transcript date before treating it as live",
            "profile is read from the transcript's root directory, which is where "
            "CLAUDE_CONFIG_DIR actually pointed; nothing self-reported is trusted",
        ],
    }
