"""DuckDB access for the claude-logging event archive.

Three traps:

1. The archive is NOT frozen. Hook-based collection was retired 2026-07-29, but before that
   `Notification`, `SubagentStop`, `SessionStart`, `SessionEnd` and `PreCompact` were written
   right up to the retirement, and the file may still be open. Always read a snapshot copy.

2. The `tool_name` COLUMN is empty for all 88,486 PreToolUse rows; the value lives in the JSON
   blob. `WHERE tool_name = 'Bash'` returns zero rows SILENTLY. Always use
   `json_extract_string(data, '$.tool_name')`.

3. `committed` is a reserved word in DuckDB and will not parse as a column alias.

Coverage note: the tool tier (PreToolUse/PostToolUse/UserPromptSubmit/Stop) stops 2026-02-16.
The lifecycle tier runs to 2026-07-30. Never draw a line across that boundary.
"""
from __future__ import annotations

import csv
import io
import os
import shutil
import subprocess
import tempfile
from typing import Any

DB = os.path.expanduser("~/Projects/00-Personal/claude-logging/logs/claude_events.duckdb")
TOOL_TIER_ENDS = "2026-02-16"

_snapshot: str | None = None


def available() -> bool:
    return os.path.exists(DB) and shutil.which("duckdb") is not None


def snapshot() -> str | None:
    """Copy once per process, then reuse. The source may still be written to."""
    global _snapshot
    if _snapshot and os.path.exists(_snapshot):
        return _snapshot
    if not available():
        return None
    tmp = os.path.join(tempfile.gettempdir(), "chiron-events-snapshot.duckdb")
    try:
        shutil.copy2(DB, tmp)
    except Exception:
        return None
    _snapshot = tmp
    return tmp


def query(sql: str, timeout: int = 180) -> list[dict[str, Any]]:
    """Run SQL against the snapshot, returning dict rows (via CSV, which duckdb -c emits cleanly)."""
    snap = snapshot()
    if not snap:
        return []
    wrapped = f"COPY ({sql.rstrip().rstrip(';')}) TO '/dev/stdout' (FORMAT CSV, HEADER)"
    try:
        out = subprocess.run(
            ["duckdb", snap, "-c", wrapped],
            capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return []
    if out.returncode != 0:
        return []
    return list(csv.DictReader(io.StringIO(out.stdout)))


def coverage() -> dict[str, Any]:
    rows = query(
        "SELECT event_type, count(*) AS n, min(timestamp)::DATE AS first_seen, "
        "max(timestamp)::DATE AS last_seen FROM all_events GROUP BY 1 ORDER BY n DESC"
    )
    return {
        "by_event": rows,
        "tool_tier_ends": TOOL_TIER_ENDS,
    }
