"""Claude Code settings enumeration and permission audit.

Two traps this module exists to prevent:

1. `glob.glob('**', recursive=True)` does NOT descend into dotdirs, so it misses every
   `.claude/settings.json`. Measured: glob found 5 files where `find` found 106. Use os.walk.

2. Globbing alone misses the documented precedence chain. `~/.claude.json` (per-project
   allowedTools) and the enterprise managed-settings file are not named `settings*.json` and
   are not under a scanned root, yet managed settings have the HIGHEST precedence. An audit
   that reports "deny 2" without reading them can be wrong about effective policy.

Precedence is deny -> ask -> allow, first match wins, specificity ignored. That is why an
allow-only configuration is structurally incapable of expressing "mostly yes, except".
"""
from __future__ import annotations

import json
import os
from typing import Any

MANAGED = "/Library/Application Support/ClaudeCode/managed-settings.json"
USER_SETTINGS = os.path.expanduser("~/.claude/settings.json")
USER_LOCAL = os.path.expanduser("~/.claude/settings.local.json")
USER_CONFIG = os.path.expanduser("~/.claude.json")

SCAN_ROOTS = [os.path.expanduser("~/.claude"), os.path.expanduser("~/Projects")]
SKIP_DIRS = {"node_modules", ".git", "target", "dist", "build", ".venv", "venv"}

# Editor configs also match settings*.json. They are not Claude settings and must not be
# reported as broken Claude config — they only survive the audit because they lack a
# `permissions` key. Measured: all 4 "unparseable" files were these.
NOT_CLAUDE_MARKERS = ("/.vscode/", "/.zed/", "/.idea/")

# Claude Code ships a NON-CONFIGURABLE read-only Bash allowlist. Rules duplicating it are
# inert noise: they grant nothing that is not already granted.
#
# The split below is load-bearing and must not be collapsed. A rule is only safe to delete as
# "redundant" when the built-in covers the ENTIRE argument space the rule grants. `Bash(cmd:*)`
# grants every invocation of `cmd`, so any command with a destructive flag is NOT fully covered:
#
#   Bash(git branch:*)  also grants `git branch -D`  -> deletes branches
#   Bash(git remote:*)  also grants `git remote add` -> mutates remotes
#   Bash(find:*)        also grants `find -delete` / `find -exec rm`
#
# Deleting those would silently REVOKE a real permission while being advertised as a no-op.
# They go to a REVIEW bucket and are never auto-suggested.
BUILTIN_READONLY_SAFE = {
    "ls", "cat", "echo", "pwd", "head", "tail", "grep", "wc",
    "which", "diff", "stat", "du", "cd",
}
BUILTIN_READONLY_REVIEW = {"find"}

READONLY_GIT_SAFE = {"status", "log", "diff", "show", "describe", "rev-parse"}
READONLY_GIT_REVIEW = {"branch", "remote"}

# Since v2.1.210 file permissions are checked against Edit()/Read() rules ONLY. Path rules on
# these tools are accepted, warn at startup, and do nothing.
INERT_PATH_TOOLS = {"Write", "Glob", "MultiEdit", "NotebookEdit"}

IRREVERSIBLE = ("chmod", "git push", "curl", "wget", "rm", "pkill", "kill", "sudo", "dd", "mv")


def enumerate_files() -> tuple[list[str], list[str]]:
    """Return (claude_settings_files, non_claude_matches) via the precedence chain + walk."""
    found: list[str] = []
    for explicit in (MANAGED, USER_CONFIG):
        if os.path.exists(explicit):
            found.append(explicit)

    for root in SCAN_ROOTS:
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for name in filenames:
                if name.startswith("settings") and name.endswith(".json"):
                    found.append(os.path.join(dirpath, name))

    claude, other = [], []
    for path in dict.fromkeys(found):
        (other if any(m in path for m in NOT_CLAUDE_MARKERS) else claude).append(path)
    return claude, other


def _rule_tool_and_arg(rule: str) -> tuple[str, str]:
    if "(" in rule and rule.endswith(")"):
        tool, arg = rule.split("(", 1)
        return tool.strip(), arg[:-1].strip()
    return rule.strip(), ""


def classify_readonly(rule: str) -> str | None:
    """'safe' | 'review' | None — is this allow-rule redundant against the built-in allowlist?

    'safe'   the built-in covers every invocation the rule grants; deleting changes nothing.
    'review' the command is read-only in its common form but has a destructive flag, so the
             rule grants MORE than the built-in. Never auto-suggest deleting these.
    """
    tool, arg = _rule_tool_and_arg(rule)
    if tool != "Bash" or not arg:
        return None
    cmd = arg.split(":", 1)[0].strip().strip("*").strip()
    parts = cmd.split()
    if not parts:
        return None
    if parts[0] == "git" and len(parts) > 1:
        if parts[1] in READONLY_GIT_SAFE:
            return "safe"
        return "review" if parts[1] in READONLY_GIT_REVIEW else None
    if len(parts) != 1:
        return None
    if parts[0] in BUILTIN_READONLY_SAFE:
        return "safe"
    return "review" if parts[0] in BUILTIN_READONLY_REVIEW else None


def _is_inert_path_rule(rule: str) -> bool:
    tool, arg = _rule_tool_and_arg(rule)
    return tool in INERT_PATH_TOOLS and bool(arg)


def _tally(pairs: list[tuple[str, str]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for _path, rule in pairs:
        counts[rule] = counts.get(rule, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


def audit() -> dict[str, Any]:
    claude_files, other_files = enumerate_files()

    counts = {"allow": 0, "deny": 0, "ask": 0}
    with_perms = 0
    unparseable: list[str] = []
    default_mode_set = 0
    readonly_safe: list[tuple[str, str]] = []
    readonly_review: list[tuple[str, str]] = []
    inert_rules: list[tuple[str, str]] = []
    irreversible: dict[str, int] = {k: 0 for k in IRREVERSIBLE}
    per_file: list[tuple[str, int]] = []
    managed_present = os.path.exists(MANAGED)

    for path in claude_files:
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            unparseable.append(path)
            continue
        if not isinstance(data, dict):
            continue
        perms = data.get("permissions")
        if not isinstance(perms, dict):
            continue
        with_perms += 1
        if perms.get("defaultMode"):
            default_mode_set += 1

        allow = perms.get("allow", []) or []
        for bucket in ("allow", "deny", "ask"):
            counts[bucket] += len(perms.get(bucket, []) or [])
        per_file.append((path, len(allow)))

        for rule in allow:
            if not isinstance(rule, str):
                continue
            kind = classify_readonly(rule)
            if kind == "safe":
                readonly_safe.append((path, rule))
            elif kind == "review":
                readonly_review.append((path, rule))
            if _is_inert_path_rule(rule):
                inert_rules.append((path, rule))
            low = rule.lower()
            for marker in IRREVERSIBLE:
                if f"bash({marker}" in low.replace(" ", " "):
                    irreversible[marker] += 1

    per_file.sort(key=lambda x: -x[1])
    return {
        "files_scanned": len(claude_files),
        "non_claude_matches": len(other_files),
        "with_permissions": with_perms,
        "unparseable": unparseable,
        "counts": counts,
        "default_mode_set": default_mode_set,
        "default_mode_unset": with_perms - default_mode_set,
        # Split is deliberate: only `readonly_safe` may be auto-suggested for deletion.
        "readonly_safe": len(readonly_safe),
        "readonly_safe_rules": _tally(readonly_safe),
        "readonly_review": len(readonly_review),
        "readonly_review_rules": _tally(readonly_review),
        "inert_path_rules": len(inert_rules),
        "inert_path_rules_list": inert_rules,
        "irreversible": {k: v for k, v in irreversible.items() if v},
        "files_over_50": sum(1 for _, n in per_file if n > 50),
        "worst_file": per_file[0] if per_file else None,
        "managed_settings_present": managed_present,
    }
