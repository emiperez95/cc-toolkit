"""Reader for Claude Code session transcripts.

The unit of analysis is the ROUND-TRIP, not the token. Measured on this machine 2026-07-30:

    human wait      98.1% of elapsed time, median 16.5 min per stop
    agent working    1.9% of elapsed time, median  2.4 s  per turn

The agent is essentially never the bottleneck (~52:1). What costs wall-clock is how many times
it has to hand control back. Eliminating one round-trip saves ~16 minutes; making the agent
twice as fast saves about a second. Every check built on this module measures round-trips.

Field notes, established by inspecting the corpus rather than assumed:

  isSidechain      subagent traffic. Excluded — subagents have no human to wait for, so
                   counting them would dilute every round-trip metric.
  promptSource     'typed' is a real keystroke. 'system' / 'queued' / 'sdk' are not, and
                   counting them as human turns inflates the cost of every session.
  message.stop_reason
                   'tool_use' = the agent kept working. 'end_turn' = it handed back. Only
                   end_turn is a round-trip.
  toolDenialKind   'user-rejected' (you said no) vs 'permission-rule' (config said no). The
                   first costs a round-trip; the second is free.
  cwd / gitBranch  per-record, so a session's work is attributable to a project.
  durationMs       present on turn_duration records — real turn time, better than diffing
                   timestamps across tool calls.
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re
from typing import Any, Iterator

# Both auth profiles. Globbing only ~/.claude silently drops all work-profile history.
ROOTS = os.path.expanduser("~/.claude*/projects")

# Matched case-INSENSITIVELY: the harness writes "[Request interrupted by user]" with a
# capital R, and a case-sensitive match silently reports zero interruptions.
INTERRUPT_MARKERS = ("[request interrupted",)

# Steering prompts that exist only to restart or redirect the agent. Each is a full
# round-trip whose cause is usually a config or briefing gap, not a real instruction.
STEERING = {
    "continue": "continuation",
    "go on": "continuation",
    "keep going": "continuation",
    "c": "continuation",
    "next": "continuation",
    "yes": "approval",
    "y": "approval",
    "ok": "approval",
    "sure": "approval",
    "do it": "approval",
    "go ahead": "approval",
    "yes, go ahead": "approval",
    "yes go ahead": "approval",
    "a": "approval",
    "yes, push": "approval",
    "try again": "rework",
    "check again": "rework",
    "again": "rework",
    "no": "rework",
}


# Only projects touched inside this window are part of the current process. A repo untouched
# for a month is history: any finding about it produces advice nobody will act on, and it
# dilutes the cross-repo signal that tells you whether a problem is systemic.
WINDOW_DAYS = 30


def session_files(days: int | None = WINDOW_DAYS, limit: int | None = 250) -> tuple[list[str], int]:
    """Main-thread transcripts, newest first. Returns (files, total_available).

    Bounded by default because the corpus is ~1,800 files / 596 MB. The caller MUST report
    the bound — a silent cap reads as full coverage.
    """
    everything = [p for p in glob.glob(os.path.join(ROOTS, "*", "*.jsonl"))
                  if "/subagents/" not in p]
    everything.sort(key=os.path.getmtime, reverse=True)
    total = len(everything)
    if days is not None:
        cutoff = dt.datetime.now().timestamp() - days * 86400
        everything = [p for p in everything if os.path.getmtime(p) >= cutoff]
    if limit is not None:
        everything = everything[:limit]
    return everything, total


def _text_of(message: dict) -> str:
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content
                        if isinstance(b, dict) and b.get("type") == "text")
    return ""


def _is_tool_result(message: dict) -> bool:
    content = message.get("content")
    return isinstance(content, list) and any(
        isinstance(b, dict) and b.get("type") == "tool_result" for b in content)


def read_session(path: str) -> dict[str, Any]:
    """Summarise one session into round-trip terms."""
    typed: list[str] = []          # real human prompts
    interruptions = 0
    denials = {"user-rejected": 0, "permission-rule": 0}
    end_turns = 0
    tool_uses = 0
    compactions = 0
    scheduled_fires = 0
    cwds: dict[str, int] = {}
    stamps: list[dt.datetime] = []
    permission_modes: dict[str, int] = {}

    for line in open(path, encoding="utf-8", errors="replace"):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("isSidechain"):
            continue

        if rec.get("cwd"):
            cwds[rec["cwd"]] = cwds.get(rec["cwd"], 0) + 1
        if rec.get("permissionMode"):
            pm = rec["permissionMode"]
            permission_modes[pm] = permission_modes.get(pm, 0) + 1
        if rec.get("subtype") == "compact_boundary":
            compactions += 1
        if rec.get("subtype") == "scheduled_task_fire":
            scheduled_fires += 1
        kind = rec.get("toolDenialKind")
        if kind in denials:
            denials[kind] += 1

        ts_raw = rec.get("timestamp")
        if ts_raw:
            try:
                stamps.append(dt.datetime.fromisoformat(ts_raw.replace("Z", "+00:00")))
            except ValueError:
                pass

        message = rec.get("message")
        if rec.get("type") == "assistant" and isinstance(message, dict):
            reason = message.get("stop_reason")
            if reason == "end_turn":
                end_turns += 1
            elif reason == "tool_use":
                tool_uses += 1
            continue

        if rec.get("type") != "user" or not isinstance(message, dict):
            continue
        if _is_tool_result(message):
            continue

        text = _text_of(message).strip()
        lowered = text.lower()
        if any(m in lowered for m in INTERRUPT_MARKERS):
            interruptions += 1
            continue
        # Only genuine keystrokes count as round-trips. Older records predate promptSource,
        # so absence is treated as typed rather than dropped.
        if rec.get("promptSource") in (None, "typed") and text and not text.startswith("<"):
            typed.append(text)

    project = max(cwds, key=cwds.get) if cwds else None
    return {
        "path": path,
        "project": project,
        "profile": profile_of(path),
        "typed": typed,
        "roundtrips": len(typed),
        "interruptions": interruptions,
        "denials": denials,
        "end_turns": end_turns,
        "tool_uses": tool_uses,
        "compactions": compactions,
        "scheduled_fires": scheduled_fires,
        "permission_modes": permission_modes,
        "first": min(stamps) if stamps else None,
        "last": max(stamps) if stamps else None,
    }


def read_sessions(days: int | None = WINDOW_DAYS,
                  limit: int | None = 250) -> tuple[list[dict], dict]:
    files, total = session_files(days, limit)
    sessions = []
    for path in files:
        try:
            summary = read_session(path)
        except OSError:
            continue
        if summary["roundtrips"] or summary["end_turns"]:
            sessions.append(summary)
    coverage = {
        "files_read": len(files),
        "sessions_with_activity": len(sessions),
        "total_transcripts_available": total,
        "window_days": days,
        "limit": limit,
        "note": (f"bounded to the {limit} most recent of {total} transcripts"
                 if limit and total > limit else "full corpus in window"),
    }
    return sessions, coverage


def profile_of(path: str) -> str:
    """Which Claude auth profile owns this transcript, from its root directory.

    `~/.claude/projects/...`      -> "default"
    `~/.claude-work/projects/...` -> "work"

    The profile is a property of WHERE the transcript was written, which is decided by
    CLAUDE_CONFIG_DIR at launch. That makes it the ground truth for what identity a session
    actually ran as — independent of what the project was configured to use.
    """
    home = os.path.expanduser("~")
    rel = path[len(home):].lstrip("/") if path.startswith(home) else path
    root = rel.split("/", 1)[0]          # ".claude" or ".claude-work"
    if root == ".claude":
        return "default"
    return root.removeprefix(".claude-") or "default"


def project_label(cwd: str | None) -> str:
    if not cwd:
        return "(unknown)"
    return os.path.basename(cwd.rstrip("/")) or cwd


def normalise(prompt: str) -> str:
    return re.sub(r"\s+", " ", prompt.strip().lower()).rstrip(".!?")


def classify_steering(prompt: str) -> str | None:
    """'continuation' | 'approval' | 'rework' | None (a real instruction)."""
    return STEERING.get(normalise(prompt))
