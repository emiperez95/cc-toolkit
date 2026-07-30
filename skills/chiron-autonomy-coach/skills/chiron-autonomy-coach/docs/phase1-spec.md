# chiron — Phase 1 spec

> Derived from [`plan.md`](plan.md) after applying [`critique.md`](critique.md).
> **Every number in this file was reproduced independently on 2026-07-30**, not carried over from
> the plan. Where my measurement differs from the plan's, mine is used and both are shown.

Phase 1 is deliberately small. The plan proposed 15 checks; six survive scrutiny with data that
exists today, and only **three produce an action**. Shipping five checks that work beats fifteen
where a third rest on numbers that do not reproduce.

---

## Scope

**In.** Six checks, a renderer, and a ledger with a run-1 mode.

**Out, and why:**

| Dropped | Reason |
|---|---|
| `verification-gate` | Plan said 72.1% unverified; reproduces at **14.2%** under a reasonable test-matcher. Flips FAIL→PASS. Cannot ship on an unstated regex. |
| self-continuation Stop hook | Highest-leverage runtime lever *and* the only artifact here that can cause harm. Not until the policy patch lands. See Deferred. |
| Adoption-ladder scoring | No primary source exists for the 5-step model — third-party talk write-ups only. A "Step 2 of 5" gauge is an opinion in the costume of a measurement. |
| `root-census` as an *action* | Its success detector is broken (see Deferred). Ships as a reported number, prescribes nothing. |
| Cost checks | `/usage` is the source of record. A second cost number that disagrees poisons every other number. |
| Prompt-friction analysis | `/insights` ships this. Read its HTML if present; never recompute. |
| Config hygiene generally | `/doctor` ships this. Two exceptions below, stated explicitly. |

---

## Data-access invariants

Non-negotiable. Each one is a **silent-wrong-answer** trap — the query succeeds and returns a
plausible number that is wrong.

| Rule | Evidence |
|---|---|
| Loki structured metadata must be filtered with `\|`, not the stream selector | `{event_name="hook_execution_complete"}` → **0 events**. `{service_name="claude-code"} \| event_name="hook_execution_complete"` → **1,247**. Same window. |
| `activity.jsonl` needs `raw_decode` in a loop, not `json.loads` per line | 8,691 lines hold 8,700 objects. 9 lines carry two concatenated objects. Naive parse **fails on 9 lines**. (Also a hive bug — `common/activity.rs` append is not atomic.) |
| DuckDB: `json_extract_string(data,'$.tool_name')`, never the `tool_name` column | Column is empty for all 88,486 PreToolUse rows. Column queries return **zero rows silently**. |
| `cp` the DuckDB before reading | Still being appended to today. It is **not** a frozen archive — `Notification`, `SubagentStop`, `SessionStart`, `SessionEnd`, `PreCompact` still write. Only the tool tier stopped, on 2026-02-16. |
| Enumerate settings by precedence chain, not `glob('**')` | `glob('**')` does not descend into dotdirs: found 5 files where `find` found **106**. Chain must include `~/.claude.json` and `/Library/Application Support/ClaudeCode/managed-settings.json` (absent here, but highest precedence). |
| Cost never from PromQL | `claude_code_*` counters reset 238× in 2d and disagree with Loki by up to 20× on one session. Use Loki `api_request`, or cite `/usage`. |
| Wrap `claude_code_*` PromQL in `last_over_time(...[Nd])` | Instant query returns **0 series**. A naive skill reports "$0, all clear" and is confidently wrong. |
| Detect base branch per repo | 27 `origin/main`, 2 `origin/master`, 1 no remote. Hardcoding `main` yields an empty prune list. |
| No trend claim from Prometheus/Loki before **2026-08-11** | Both started 2026-07-28. ~34h and ~37h of history. |

---

## Checks

### 1. `permission-surface` — ACTION ✅ verified independently

The strongest check in the set. I reproduced every figure exactly.

```
files scanned 106 · with a permissions block 92 · unparseable 4
allow 4,649 · deny 2 · ask 1 · defaultMode unset in 92/92
180 rules redundant against the built-in read-only Bash allowlist
2 inert path rules on Write() (Claude checks Edit()/Read() only)
137 irreversible wildcards: chmod 48 · git push 46 · curl 23 · rm 13 · pkill 4 · kill 2 · sudo 1
```

The 4 unparseable files are `.zed/` and `.vscode/settings.json` in vendored rustc trees — **not
Claude settings**. Report them as "scanned but not Claude's", never as broken config.

**Threshold:** `deny + ask == 0` while irreversible wildcards > 0. Currently 3 vs 137.

**Finding text:** policy is expressible only as exhaustion. Rule precedence is
deny → ask → allow, first match wins, specificity ignored — so an allow-only config is
*structurally incapable* of expressing "mostly yes, except".

**Action — four diffs, in order, first two change no behaviour:**

1. Delete 180 rules redundant against the built-in read-only allowlist
2. Delete 2 inert `Write()` path rules *(these are the source of the `Write(//tmp/**)` warning printed on every session start)*
3. Hoist ~110 rules duplicated across clear-session worktrees to project root
4. Add the first real policy: deny `curl`/`wget`, ask on `git push` and `rm`, deny Read on credential paths, `sandbox.enabled` with `excludedCommands` for Go CLIs that fail TLS under Seatbelt

**Duplication note the output must print:** diffs 1–2 are `/doctor`'s dedup territory. Say
"run `/doctor` first; these are the two it won't make" — `/doctor` doesn't know the read-only
allowlist trick.

---

### 2. `worktree-drift` — ACTION ✅ verified, and materially larger than the plan thought

The plan checked `worktrees.json` only. Cross-checking against git found a second problem it
could not see:

```
registered in worktrees.json : 30   (29 with no running tmux session, 1 live)
git-known worktrees          : 42
UNREGISTERED (git has, hive does not): 9
STALE (hive has, git does not)       : 0
all 30 registered paths exist on disk; ages 2–139d; 18 >30d; 15 >60d; only 2 merged
```

The 9 invisible worktrees are **not** the legacy shell-`wt` split-brain the project memory warns
about. They are:

- 3 × `~/.codex/worktrees/…` — Codex CLI
- 6 × `01-clear-session/.claude/worktrees/agent-…` — **Claude Code's own agent isolation**

That second group matters: as agent-created worktrees become routine, hive's registry drifts
further from reality, and `hive wt list` under-reports the real disk and branch footprint.

**Two findings, two thresholds:**
- registry drift: `unregistered > 0` → currently 9
- mortality: no session AND (merged into detected base) OR (no commit and no conversation in 30d AND older than 60d)

**Language fix (critique):** say **"no running session"**, never "dead". "Dead" inflates the
apparent safety of deletion — `hive wt delete` removes the directory *and the branch*.

**Required counter-metric:** worktrees recreated within 14 days of a prune. This is the only
irreversible action the skill can suggest; if that counter is non-zero the gate is too aggressive.

**Structural fix, ranked above the prune:** `hive wt new` should hand back an idle registered
worktree instead of creating a 31st. Launch cost, not disk, is what caps sustainable concurrency.

---

### 3. `hook-tax` — ACTION (already banked) ✅ new check, validated with a real before/after

Not in the plan. Proposed by the critique, validated here. Directly measures a tax on autonomous
runtime — the lever the whole thesis rests on.

```logql
{service_name="claude-code"} | event_name="hook_execution_complete"
```
Group by `hook_name`, aggregate `total_duration_ms`.

Measured across the claude-logging hook removal on 2026-07-29 23:39:

| Window | total | normalised | worst hook |
|---|---|---|---|
| before (16h) | 226.0s | 14.1 s/h | `SubagentStop` median **5,077ms** ×48 |
| after (7h) | 3.9s | **0.56 s/h** | `PreToolUse:Bash` median 24ms |

**25× reduction.** `SubagentStop` at 5.1s median was 73% of all hook wall-time — with athena
spawning 15 subagents, ~76s of pure overhead per review run. Cause: two `duckdb` process spawns
per event.

**Threshold:** any hook with median > 500ms, or total hook wall-time > 5 s/h.
**Current status:** PASS. Ships as a regression guard, not a prescription.

> This check would have caught the claude-logging cost months earlier. It is the cheapest
> high-value check in the set and the best argument that the category is worth building.

---

### 4. `blocked-latency` — FINDING, no action in Phase 1 ✅ reproduced, plan's numbers corrected

DuckDB `Notification` × `activity.jsonl` `focus`, same tmux session, since 2026-07-01.

My reproduction (plan's figures in brackets where they differ):

```
1,048 notifications · 1,037 matched = 99.0% [plan: 84.4%]
median wait 11.2 min [plan: 8.8]   blocks over 60 min: 239
idle_prompt 969 (median 11.2 min) · permission_prompt 64 (median 12.8 min)
```

**Report the median and the over-60-min count. Never a total, never p90.** Cap sensitivity:

| cap | total | p90 | censored |
|---|---|---|---|
| 15 min | 161.0 h | 15.0 | 461 |
| 60 min | 396.6 h | 60.0 | 239 |
| 240 min | 856.4 h | 240.0 | 109 |

The total moves **5.3×** on an arbitrary cap and p90 is *always exactly the cap*. Only the median
is cap-invariant.

**The plan's headline was wrong in mechanism.** It framed this as "work waits on absence, not
approval" from a 93.5/6.5 *hours* split. But the two medians are near-identical (11.2 vs 12.8) —
the split is entirely a **frequency** effect: Claude stops ~15× more often than it asks. That
points at a different fix, and the correct statement is:

> Turns end and nothing happens, a median of 11 minutes at a time, 969 times in 30 days.

**Two claims from the plan that must not ship:** the "2025-08→2026-02 archive era was 57%
permission" comparison is impossible (`activity.jsonl` starts 2026-07-01, and `notification_type`
is NULL for 3,052 events before Nov 2025 — verified); and the permission→idle "inversion" tracks
Anthropic shipping auto mode in March 2026, not a change in this fleet.

**Open question blocking the action:** how much of this is a person asleep? hive has pmset sleep
intervals, but "awake, at the machine, in a different window" is not separable. Until that is
decided, this reports a latency, not a defect.

---

### 5. `supervision-capacity` — REFUSAL, by design

Exists to **refuse** a prescription. Prints no action, ever.

```
G/G/1, human as server:  N* = (U × A) / (R × (1 − U))
A (unattended run, median) = 6.8 min      R (reply latency, median) = 11.2 min
U = 0.80  →  N* ≈ 3.1        observed concurrency = 8 median daily peak
Inverted: 100 agents at R=11.2min needs A ≈ 3.7 h
```

**Never prescribe more concurrency.** Anthropic's published guidance is 3–5 parallel worktrees;
Cherny runs ~10; this fleet is already at 8 median / 17 peak.

**Concurrency provenance, stated inline** (the plan asserted 9 and did not reconcile with the
brief's 17 — both are right):

| source | window | value |
|---|---|---|
| `activity.jsonl` reconstruction | 29 days | median daily peak **8**, all-time peak **17** (Jul 7) |
| `max_over_time(hive_windows_open[7d])` | ~34h | **9** |

Last 7 days from the activity log read 7–10, so the two methods **agree on the overlap** — which
also refutes the critique's claim that no valid multi-week measurement exists. Print both.

**Framing:** must be labelled a model fed real inputs, not a measurement. Its author has no
empirical data on context-switching cost; A and R are probably correlated.

---

### 6. `root-census` — REPORTED, prescribes nothing (detector is broken)

```
entrypoint census: cli 158,160 · sdk-cli 15 · nothing else
crontab: none · launchd agents: 0
```

Ships as a number only. **It must not prescribe "install a routine" until its success detector
works** — a launchd-invoked `claude -p` is still `cli`, so the check would report "0 non-human
roots" forever after a successful install, and score its own flagship prediction NOT-APPLIED
indefinitely.

It already has a false negative in the corpus: `~/.claude/daemon/roster.json` holds a worker with
`source: "fleet"` and its own PTY socket, and `~/.claude/jobs/<id>/timeline.jsonl` exists.

---

## Output contract

```
CHIRON · run 1 · 30 Jul 2026 · weekly

LEDGER
  (no prior run — predictions begin next run)

1  POLICY IS EXPRESSIBLE ONLY AS EXHAUSTION
   4,649 allow · 2 deny · 1 ask across 92 files · defaultMode unset in all 92.
   137 irreversible wildcards. Zero of 667 tool decisions in 37h were human-made.
        [92 settings files via precedence chain · Loki tool_decision 37h]
   WHEN policy cannot express "mostly yes, except", THEN add the exceptions.
     → 4 diffs written, first two behaviour-neutral   [214 lines]
     → run /doctor first; diffs 1-2 are the ones it won't make
     apply? [y/N/why/never]

2  HIVE'S WORKTREE REGISTRY IS 9 SHORT OF REALITY
   git knows 42 worktrees; hive registered 30. The 9 it cannot see are 3 Codex
   and 6 Claude Code agent worktrees. Separately, 29 of 30 registered have no
   running session; 15 meet the prune gate, 12 go to REVIEW.
        [worktrees.json + git worktree list --porcelain across 4 repos · now]

3  TURNS END AND NOTHING HAPPENS
   969 idle stops in 30d, median 11.2 min; 239 waits exceeded an hour.
   Permission prompts: 64, median 12.8 min. Near-identical duration — the
   difference is frequency, not waiting longer to approve.
        [duckdb Notification x activity.jsonl focus · 1037/1048 matched · 30d]
   No action this run — see open question on sleep attribution.

MORE AGENTS IS NOT THE MOVE
   At 11.2-min reply latency, 100 agents needs 3.7-hour unattended runs.
   Current is 6.8 min. Model puts sustainable concurrency at 3.1 vs observed 8.
        [G/G/1, U=0.80 — a model fed real inputs, not a measurement]

CHECKED, QUIET (2)
   hook tax        0.56 s/h, worst 24ms      was 14.1 s/h before 29 Jul  [PASS]
   agent roots     cli 158,160 / sdk-cli 15  detector incomplete, no action

DATA HEALTH
   Prometheus 34h, Loki 37h — no trend claim before 11 Aug. activity.jsonl 29d.
   DuckDB 11mo but tool-tier stops 2026-02-16; no line is drawn across that gap.
   1.1% of notifications matched no focus event and were dropped.
```

### Renderer rules, enforced mechanically

- **Three findings, hard cap.** Everything else → CHECKED or dropped.
- **Voice lint.** Regex rejects a second-person subject within N tokens of a metric. "The permission gate is the top blocking edge" ships; "you are blocked 33% of the time" does not. *(Kluger & DeNisi 1996: 38% of feedback interventions made performance worse; effectiveness falls as attention moves toward the self.)*
- **One comparator per finding.** Never both a trend and a threshold on the same number.
- **Every claim carries surface and window inline.** No exceptions.
- **Silence is a valid run.** Never manufacture a third finding.
- **Retirement is announced.** A closed gap must not become a permanent open loop.
- **Run 1 has no ledger.** Ledger states are HIT / NOT-APPLIED / APPLIED-AND-MISSED / **NEW**.

---

## File layout

```
cc-toolkit/skills/chiron-autonomy-coach/
├── SKILL.md                    trigger, the 3-phase order, renderer rules
├── scripts/
│   ├── run.py                  runs all 6 checks → JSON on stdout
│   ├── checks/
│   │   ├── permission_surface.py
│   │   ├── worktree_drift.py
│   │   ├── hook_tax.py
│   │   ├── blocked_latency.py
│   │   ├── supervision_capacity.py
│   │   └── root_census.py
│   ├── lib/
│   │   ├── activity.py         raw_decode reader
│   │   ├── settings.py         precedence-chain enumeration
│   │   ├── loki.py             `|` metadata filter, ≤3h paging
│   │   └── duck.py             snapshot-then-read, json_extract only
│   └── ledger.py
└── ledger.json                 predictions + outcomes
```

**No Workflow.** Six deterministic checks emitting a few KB of JSON; the model only scores the
ledger, picks ≤3, writes artifacts, and asks. A 15-agent report generator would be self-refuting
given the skill's own thesis. `/chiron why N` may fan out on demand — never on the weekly run.

---

## Deferred, with the condition that unblocks each

| Item | Unblocked by |
|---|---|
| Self-continuation Stop hook | Policy patch landed **and** enforced in the installer's state file, not in prose. On 4,649 allow rules with `rm` in 13 files and `git push` in 46, an unattended continuation loop can push and delete. Recommendation: report-only mode for two weeks first. |
| `verification-gate` | A published, versioned, per-project test matcher, reporting both bounds (14.2% strict … 47% cargo-only). |
| Routine installation | A working success detector: stamp `CHIRON_ROUTINE=1`, count `roster.json` workers with `source != "user"`, and verify on a synthetic fire *before* recording a prediction. Resolve whether `~/.claude/daemon` is the right substrate instead of launchd — it is already live here. |
| Week-over-week anything | 2026-08-11. |
| Cost per worktree/ticket | First worktree session to run since telemetry started. |
| Shewhart limits | ~6 runs. Until then report raw values tagged "no baseline yet". |

## Instrument next, ranked

1. **`OTEL_LOG_TOOL_DETAILS=1`** — one env var, local stack, near-zero privacy cost. Unlocks `agent.name` / `skill.name` / `mcp_server.name` on cost and token series, which is what makes "what does an athena run cost?" answerable.
2. **`hive_conversation_blocked_seconds{id,project}`** — one gauge; `common/registry.rs` already knows the transition. Converts the headline from a 30-day retrospective join into a live, per-agent, alertable number.
3. **Fix `common/activity.rs` atomic append** — 9 corrupted lines today; it will get worse as concurrency rises.
4. **`gh` PR collector** (~40 lines) — the only surface crossing the merge boundary. Everything else is upstream of merge: the skill can prove work started without a human, not that it was good.
5. **Traces/Tempo** — enable now, design nothing on it for 4–6 weeks. Prospective only; a permanently empty panel reads as broken.

## Risks

- **Not a dashboard.** Grafana has these numbers already. The value is entirely interpretation.
- **Not a scorecard.** No FAIL/WARN/PASS headline, no "Step N of 5". A persistent unmoving failure count is the guilt configuration.
- **Self-measurement hazard.** Etkin 2016: measurement raises output, lowers enjoyment, and when withdrawn leaves subjects doing *less* than never-measured controls. Mitigations — capability framing, episodic not ambient, no streaks, graceful retirement — are load-bearing. The honest position: this might make the work feel like work, and should be abandoned if it does.
- **Causal Goodhart.** Every prescription prints its causal assumption so it can be rejected.
- **No baseline exists** for blocked-agent rate, worktree mortality, or cost-per-merged-PR. All findings are self-relative.
