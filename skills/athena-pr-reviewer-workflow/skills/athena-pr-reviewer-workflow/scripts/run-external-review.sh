#!/usr/bin/env bash
# Run one external (non-Claude) reviewer over an athena work directory.
#
# Usage: run-external-review.sh <codex|gemini> <workDir> <repoPath>
#
# Always exits 0 and always writes <workDir>/reviews/<key>.json, in the same
# shape the Claude specialists produce. If the CLI is missing, logged out,
# times out or returns garbage, the file is a "skipped" review with the reason,
# so a broken external tool never fails the whole review.
#
# Raw CLI output and logs land in <workDir>/external/ for forensics.
#
# Env:
#   ATHENA_EXTERNAL_TIMEOUT  seconds per reviewer (default 540)
#   ATHENA_GEMINI_MODEL      agy model id (default gemini-4-neon-high)
#   ATHENA_CODEX_MODEL       codex model id (default: codex's configured model)

set -uo pipefail

KEY="${1:-}"
WORK="${2:-}"
REPO="${3:-}"

if [[ -z "$KEY" || -z "$WORK" || -z "$REPO" ]]; then
  echo "usage: $0 <codex|gemini> <workDir> <repoPath>" >&2
  exit 2
fi

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd -P)"
PROMPT_FILE="$SKILL_DIR/prompts/external-reviewer.md"
SCHEMA="$SKILL_DIR/scripts/external-review-schema.json"
TIMEOUT="${ATHENA_EXTERNAL_TIMEOUT:-540}"

OUT="$WORK/reviews/$KEY.json"
EXT="$WORK/external"
RAW="$EXT/$KEY.raw"
LOG="$EXT/$KEY.log"
mkdir -p "$WORK/reviews" "$EXT"
rm -f "$OUT" "$RAW" "$LOG" "$LOG".attempt*

skip() {
  python3 - "$KEY" "$1" "$OUT" <<'PY'
import json, sys
key, reason, out = sys.argv[1:4]
json.dump({"reviewerKey": key, "skipped": True, "skipReason": reason, "findings": []},
          open(out, "w"), indent=2)
PY
  echo "$KEY: skipped ($1)"
  exit 0
}

# Kill the command after N seconds; macOS has no timeout(1) by default.
with_timeout() {
  local secs="$1"; shift
  perl -e 'my $s = shift; my $pid = fork(); if (!$pid) { exec @ARGV or exit 127 }
           local $SIG{ALRM} = sub { kill "TERM", $pid; sleep 2; kill "KILL", $pid; exit 124 };
           alarm $s; waitpid($pid, 0); exit($? >> 8)' "$secs" "$@"
}

[[ -f "$WORK/context.md" && -f "$WORK/diff.patch" ]] || skip "context.md or diff.patch missing in $WORK"
[[ -d "$REPO" ]] || skip "repo path not found: $REPO"

# Per-CLI tool guidance. Codex reads files through its (read-only sandboxed)
# shell, so it must be free to use it, and it explores the repo quickly.
# agy in headless plan mode auto-denies shell commands and aborts the turn, and
# with a repo checkout it reads file after file (10-15s a step) until the time
# limit, so it runs from the work dir and reviews the diff and context only.
case "$KEY" in
  gemini) TOOL_NOTE="Review from those three files alone: the repository is not available to you. Use only your file-reading tool and do not run shell commands (they are denied in this headless run and abort the review)." ;;
  *)      TOOL_NOTE="Your current directory is a checkout of the repository; it may not be on the PR branch, so treat the diff as the source of truth. You may run read-only shell commands to read files and search the repository." ;;
esac

PROMPT="You are the \"$KEY\" external reviewer in a multi-reviewer PR review pipeline. Read your instructions from $PROMPT_FILE, the PR context from $WORK/context.md and the annotated diff from $WORK/diff.patch, all in full. $TOOL_NOTE Review the PR and reply with only the JSON object your instructions describe."

cd "$REPO" || skip "cannot cd to $REPO"

case "$KEY" in
  codex)
    command -v codex >/dev/null 2>&1 || skip "codex CLI not installed"
    MODEL_ARGS=()
    [[ -n "${ATHENA_CODEX_MODEL:-}" ]] && MODEL_ARGS=(--model "$ATHENA_CODEX_MODEL")
    # --disable apps: the sandbox does not cover the account's ChatGPT connectors
    # (Gmail, GitHub, Drive), and the diff under review can be someone else's text.
    with_timeout "$TIMEOUT" codex exec --disable apps --sandbox read-only --skip-git-repo-check --ephemeral \
      ${MODEL_ARGS[@]+"${MODEL_ARGS[@]}"} \
      --output-schema "$SCHEMA" -o "$RAW" "$PROMPT" </dev/null >"$LOG" 2>&1
    RC=$?
    ;;
  gemini)
    command -v agy >/dev/null 2>&1 || skip "Antigravity CLI (agy) not installed"
    cd "$WORK" || skip "cannot cd to $WORK"
    # agy exits 0 with an empty response when the model reaches for a tool that
    # headless mode auto-denies; that is model whim, so give it one more try.
    # The retry only gets the time the first attempt left over, so the script
    # as a whole stays inside TIMEOUT.
    STARTED=$SECONDS
    for ATTEMPT in 1 2; do
      LEFT=$(( TIMEOUT - (SECONDS - STARTED) ))
      [[ $LEFT -lt 60 ]] && break
      with_timeout "$LEFT" agy --mode plan --model "${ATHENA_GEMINI_MODEL:-gemini-4-neon-high}" \
        --add-dir "$SKILL_DIR" \
        --json-schema "$SCHEMA" --output-format json -p "$PROMPT" </dev/null >"$RAW" 2>"$LOG"
      RC=$?
      [[ $RC -eq 0 ]] && grep -q 'no output produced' "$LOG" || break
      cp "$LOG" "$LOG.attempt$ATTEMPT"
    done
    if [[ $RC -eq 0 ]] && grep -q 'no output produced' "$LOG"; then
      skip "agy produced no output twice: $(head -1 "$LOG" | cut -c1-160)"
    fi
    ;;
  *)
    skip "unknown external reviewer: $KEY"
    ;;
esac

[[ $RC -eq 124 ]] && skip "timed out after ${TIMEOUT}s"
if [[ $RC -ne 0 ]]; then
  REASON="$(grep -iE 'error|authenticat|not supported|denied' "$LOG" "$RAW" 2>/dev/null | head -1 | cut -c1-200)"
  skip "CLI exited $RC${REASON:+: $REASON}"
fi

# Normalise whatever the CLI returned into { reviewerKey, findings, notes }.
python3 - "$KEY" "$RAW" "$OUT" 2>>"$LOG" <<'PY' || skip "could not parse CLI output (see $RAW)"
import json, re, sys
key, raw_path, out = sys.argv[1:4]
text = open(raw_path, encoding="utf-8", errors="replace").read().strip()

def load(s):
    s = s.strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s)
    try:
        return json.loads(s)
    except ValueError:
        a, b = s.find("{"), s.rfind("}")
        if a == -1 or b <= a:
            raise
        return json.loads(s[a:b + 1])

doc = load(text)
# agy --output-format json wraps the answer in an envelope.
if isinstance(doc, dict) and "findings" not in doc:
    if isinstance(doc.get("structured_output"), dict):
        doc = doc["structured_output"]
    elif isinstance(doc.get("response"), str):
        doc = load(doc["response"])
if not isinstance(doc, dict) or not isinstance(doc.get("findings"), list):
    sys.exit(1)

SEVERITIES = {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low"}
findings = []
for f in doc["findings"]:
    if not isinstance(f, dict):
        continue
    sev = SEVERITIES.get(str(f.get("severity", "")).strip().lower())
    try:
        conf = max(0, min(100, int(f.get("confidence"))))
    except (TypeError, ValueError):
        continue
    if not sev or conf < 50 or not f.get("file") or not f.get("issue") or not f.get("fix"):
        continue
    line = f.get("line")
    findings.append({
        "file": str(f["file"]),
        "line": line if isinstance(line, int) and not isinstance(line, bool) else None,
        "severity": sev,
        "confidence": conf,
        "issue": str(f["issue"]),
        "impact": str(f.get("impact") or ""),
        "fix": str(f["fix"]),
    })

json.dump({"reviewerKey": key, "findings": findings[:10], "notes": str(doc.get("notes") or "")},
          open(out, "w"), indent=2)
print(f"{key}: {len(findings[:10])} findings -> {out}")
PY
exit 0
