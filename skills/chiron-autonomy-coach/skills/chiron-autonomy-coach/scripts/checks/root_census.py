"""Does any agent tree start without a human keystroke?

REPORTED ONLY. This check must NOT prescribe "install a routine" until its success detector
works, because it cannot currently detect its own prescription succeeding:

  - a launchd-invoked `claude -p` still reports entrypoint `cli` / `sdk-cli`
  - this machine has ALREADY run a fleet-dispatched session (~/.claude/daemon/roster.json holds
    a worker with source="fleet", its own PTY socket, and ~/.claude/jobs/<id>/timeline.jsonl)

So the entrypoint census already has a false negative in the corpus, and would report "0
non-human roots" forever after a successful install — scoring its own flagship prediction
NOT-APPLIED indefinitely.

Before this becomes an ACTION check it needs: a routine marker the installer stamps
(CHIRON_ROUTINE=1), plus roster.json workers with source != "user", plus jobs/*/timeline.jsonl,
verified against a synthetic fire.
"""
from __future__ import annotations

import glob
import json
import os
import subprocess

DAEMON_ROSTER = os.path.expanduser("~/.claude/daemon/roster.json")
JOBS_DIR = os.path.expanduser("~/.claude/jobs")


def _scheduler_inventory() -> dict:
    crontab = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    cron_lines = [l for l in crontab.stdout.splitlines()
                  if l.strip() and not l.strip().startswith("#")] if crontab.returncode == 0 else []
    agents = glob.glob(os.path.expanduser("~/Library/LaunchAgents/*.plist"))
    claude_agents = [a for a in agents if "claude" in os.path.basename(a).lower()]
    return {"crontab_entries": len(cron_lines), "launchd_total": len(agents),
            "launchd_claude": len(claude_agents)}


def _fleet_workers() -> dict:
    """The substrate the entrypoint census is blind to."""
    workers = []
    if os.path.exists(DAEMON_ROSTER):
        try:
            roster = json.load(open(DAEMON_ROSTER))
            entries = roster.get("workers") or roster.get("roster") or {}
            if isinstance(entries, dict):
                for key, w in entries.items():
                    src = (w.get("dispatch") or {}).get("source") or w.get("source")
                    workers.append({"id": key[:8], "source": src})
        except Exception:
            pass
    jobs = [d for d in glob.glob(os.path.join(JOBS_DIR, "*")) if os.path.isdir(d)]
    return {"roster_workers": workers, "non_user_workers":
            sum(1 for w in workers if w.get("source") and w["source"] != "user"),
            "job_dirs": len(jobs)}


def run(ctx) -> dict:
    sched = _scheduler_inventory()
    fleet = _fleet_workers()

    return {
        "id": "root-census",
        "status": "REPORT",
        "headline": "What starts work",
        "detail": (
            f"{sched['crontab_entries']} crontab entries · {sched['launchd_claude']} Claude "
            f"launchd agents · {fleet['non_user_workers']} non-user fleet workers in the daemon "
            f"roster · {fleet['job_dirs']} job directories."
        ),
        "evidence": {"scheduler": sched, "fleet": fleet},
        "provenance": "crontab + ~/Library/LaunchAgents + ~/.claude/daemon/roster.json + ~/.claude/jobs",
        "threshold": "n/a — reported only until the detector is fixed",
        "action": None,
        "caveats": [
            "entrypoint alone CANNOT detect a scheduled run: launchd-invoked `claude -p` is "
            "still `cli`. This check does not use it as evidence of anything.",
            "~/.claude/daemon is a live supervised-execution substrate and is probably a better "
            "first-routine target than a hand-rolled launchd plist — resolve before prescribing",
        ],
    }
