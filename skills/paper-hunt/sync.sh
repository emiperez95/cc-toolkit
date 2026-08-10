#!/usr/bin/env bash
# Keep the published copy of paper-hunt in step with the working copy.
#
# The skill is developed inside a live research project (where it gets exercised against a
# real corpus) and published from here. The SCRIPTS are kept identical in both — they are
# layout-agnostic — but that is an invariant to maintain, not a guarantee: docstrings and
# --help strings are user-facing and have leaked project vocabulary before, so the leak
# check below covers *.py as well and --push is only safe once it passes. The DOCS differ
# on purpose: the working copy names its own project, the published copy is generalised.
#
#   ./sync.sh --check    what differs (default)
#   ./sync.sh --push     copy scripts from the working copy into this one
#
# Point PAPER_HUNT_DEV at the working copy:
#   export PAPER_HUNT_DEV=~/path/to/project/.claude/skills/paper-hunt

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PUB="$HERE/skills/paper-hunt"
DEV="${PAPER_HUNT_DEV:-}"

if [[ -z "$DEV" ]]; then
  echo "set PAPER_HUNT_DEV to the working copy, e.g."
  echo "  export PAPER_HUNT_DEV=~/Projects/thesis/.claude/skills/paper-hunt"
  exit 2
fi
[[ -d "$DEV/scripts" ]] || { echo "no scripts/ under $DEV"; exit 2; }

mode="${1:---check}"

case "$mode" in
  --check)
    echo "== scripts (should be identical) =="
    if diff -rq -x '__pycache__' "$DEV/scripts" "$PUB/scripts" >/dev/null 2>&1; then
      echo "  in sync"
    else
      diff -rq -x '__pycache__' "$DEV/scripts" "$PUB/scripts" || true
      echo "  -> run: $0 --push"
    fi

    echo
    echo "== docs (expected to differ: published copy is generalised) =="
    # Glob against the working copy, not the cwd — this script lives one level above
    # references/, so a bare `references/*.md` never expands here.
    docs=("SKILL.md")
    for p in "$DEV"/references/*.md; do docs+=("references/$(basename "$p")"); done
    for f in "${docs[@]}"; do
      [[ -f "$PUB/$f" ]] || { echo "  MISSING in published: $f"; continue; }
      a=$(wc -w < "$DEV/$f" 2>/dev/null || echo 0)
      b=$(wc -w < "$PUB/$f")
      printf "  %-28s dev %5s w   published %5s w\n" "$f" "$a" "$b"
    done

    echo
    echo "== leak check on the published copy =="
    # Terms that must not survive generalisation. Timbo/ANII/Uruguay are allowed only inside
    # the labelled "Worked example" blocks in access.md and sources.md (and the one-line
    # pointer in SKILL.md), so they are checked separately below.
    if grep -rniE 'thesis-corpus|marco-teorico|triage-notes|UdelaR|FING|Vallespir|informe|tesis|Estado del Arte' \
         "$PUB" --include='*.md' --include='*.py' 2>/dev/null | grep -v '^Binary'; then
      echo "  ^ project-specific references found — generalise these before publishing"
      exit 1
    fi

    # Timbo/ANII/Uruguay are permitted only in the files that carry the labelled worked
    # example of the EZproxy pattern. Anywhere else they read as the author's entitlement.
    stray=$(grep -rliE 'timbo|anii\.org\.uy|uruguay' "$PUB" --include='*.md' --include='*.py' 2>/dev/null \
              | grep -vE '/(SKILL\.md|references/(access|sources)\.md)$' || true)
    if [[ -n "$stray" ]]; then
      echo "$stray"
      echo "  ^ institution-specific reference outside the labelled worked examples"
      exit 1
    fi

    echo "  clean"
    ;;

  --push)
    rsync -a --delete --exclude '__pycache__' "$DEV/scripts/" "$PUB/scripts/"
    echo "scripts pushed from $DEV"
    diff -rq -x '__pycache__' "$DEV/scripts" "$PUB/scripts" >/dev/null && echo "verified identical"
    ;;

  *)
    echo "usage: $0 [--check|--push]"; exit 2 ;;
esac
