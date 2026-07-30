# Adversarial review of plan.md

Produced by the completeness-critic phase of the same workflow. It re-executed the plan's own
queries against this machine. Section P3.16 lists what reproduced exactly and should NOT be
second-guessed.

I re-ran the plan's own queries against this machine. Most of the infrastructure claims hold up well; several of the load-bearing *findings* do not.

---

# P0 — Findings that are wrong or unfalsifiable, and would misdirect the user

## 1. The `verification-gate` number is off by 5x and flips the check from FAIL to PASS

Plan: *"272 committing sessions, 196 ran no test = **72.1%**"* → threshold 30% → FAIL → prescribes a PostToolUse test-marker hook, which is also **condition (b) of the self-continuation hook**.

Reproduced against the same table:

```sql
-- committing sessions: 274  (plan: 272 ✓)
-- of those, zero sessions matching test|pytest|cargo test|jest|rspec: 39 = 14.2%
```

`274 committing / 39 unverified = **14.2%**`, not 72.1%. Under the plan's own 30% threshold this check **does not fire**. The difference is entirely the test-command matcher, which the plan never states. Two prescriptions and one hook precondition rest on an unstated regex.

**Fix:** the matcher must be an explicit, versioned, per-project list in the check definition (`cargo test`, `npm test`, `pytest`, `rspec`, `jest`, `go test`, `make test`, and project-specific runners from `projects.toml`), and the check must print the matcher it used and the sensitivity band (`14.2% strict-narrow … 47% cargo-test-only`). If a finding's verdict swings on regex breadth, print both bounds or drop the finding.

## 2. The headline blocked-hours number is dominated by an arbitrary censoring cap, and does not reproduce

Plan: 928 matched (84.4%), median **8.8 min**, p90 **82.5 min**, total **420.4 h**, cap 4h.

My run of the documented method (DuckDB `Notification` → next `focus` on same `tmux_session`, 4h cap):

```
matched 1089/1100 (99.0%)   total 1064.4 h   median 13.2 min   p90 240.0 min
```

p90 is *exactly the cap*. Sensitivity:

| cap | total h | median | p90 | censored |
|---|---|---|---|---|
| 15 min | 174.0 | 13.2 | 15.0 | 514/1089 |
| 1 h | 448.6 | 13.2 | 60.0 | 291/1089 |
| 2 h | 698.8 | 13.2 | 120.0 | 218/1089 |
| 4 h | 1064.4 | 13.2 | 240.0 | 161/1089 |

**The total varies 6x on the cap alone. p90 is always the cap. At 4h, 161 censored observations are 60.5% of all blocked hours.** The plan's 420.4 h sits between the 1h and 2h rows — it was not produced by the documented 4h method.

Also: median wait for `idle_prompt` (13.5 min) and `permission_prompt` (13.0 min) are **identical**. The 93.5/6.5 split is purely a *count* effect (1019 vs 66 events), not a latency effect. "Work waits on absence, not approval" is true but the mechanism is "Claude stops 15x more often than it asks", which is a materially different statement and points at a different fix.

**Fix:** report the median (stable, cap-invariant) as the headline and **never** a censored total or a censored p90. If a total is wanted, report it as a survival estimate with the censoring rate printed, or report only "N blocks exceeded 1h" as a count. Answers Open Question 2: **drop the total, keep p50 and a censored-count.**

## 3. `root-census` cannot detect its own prescription succeeding

The #1 recommendation is "install the first routine"; the success metric is `entrypoint` ≠ `cli`/`sdk-cli`. Verified census: `cli` 158,160 / `sdk-cli` 15 / nothing else.

But a launchd-invoked `claude -p` is still `cli` or `sdk-cli`. And this machine has already run a **fleet-dispatched, non-keystroke session** — `~/.claude/daemon/roster.json` holds a worker with `"source": "fleet"`, launch `mode: "prompt"`, its own PTY socket, cliVersion 2.1.206, cwd `CSD-2754-touch-screen-support`. Its transcript is indistinguishable by entrypoint.

So the check **already has a false negative in the corpus**, and would report "0 non-human roots" forever after a successful install. The ledger would score the flagship prediction NOT-APPLIED indefinitely.

**Fix:** the routine installer must stamp its own marker (`CHIRON_ROUTINE=1` in the plist env, or `--append-system-prompt` sentinel, or simply a write to `~/.hive/cache/chiron/routine-fires.jsonl`), and root-census must count that plus `roster.json` workers with `source != "user"` plus `jobs/*/timeline.jsonl`. Verify the detector on a synthetic fire *before* recording the prediction.

## 4. The "archive-era 57% of the wait" comparison is impossible with this data

The sample output prints: *"In the 2025-08 → 2026-02 archive era permission blocking was 57% of the wait."*

- `activity.jsonl` begins **2026-07-01**. There is no focus data before July, therefore **no latency for any pre-July notification**, therefore no hours-weighted historical split exists.
- `notification_type` is **NULL for 2,465 events** (all of 2025-09, all of 2025-10, 587 of 2025-11). The field did not exist before ~Nov 2025.

The 57% can only be a share of notification *counts* over a partially-typed window, printed as a share of *hours*. This is precisely the over-claim the plan's own "one comparator, characterise data quality inline" rule exists to prevent — and it appears in the headline finding of the sample output.

## 5. The permission→idle "inversion" is very likely a Claude Code product change, not a change in the user's fleet

Monthly `permission_prompt` counts: 875 (Nov) → 1451 (Dec) → 2731 (Jan) → 998 (Feb) → **301 (Mar) → 79 (Apr) → 71 → 86 → 66 (Jul)**.

A 34x collapse between February and April. The plan itself states Anthropic shipped auto mode in **March 2026**. The break is at the product boundary. Presenting it as the user's posture inverting ("the shape has inverted") attributes a vendor default change to the operator — and it's the frame that justifies deprioritising permission work in favour of the continuation hook.

**Fix:** annotate the series with `app_version` from Loki / DuckDB and refuse trend claims that straddle a version boundary without saying so.

---

# P1 — Data-access defects that will crash or silently mis-read

## 6. `activity.jsonl` is not strictly line-delimited

`json.loads(line)` per line **dies on the first record**. 9 physical lines contain 2+ concatenated JSON objects (8,691 lines → 8,700 objects) — concurrent hive processes appending without locking. The plan's invariant table covers the `event` key and ISO8601 offsets but not this. Every consumer needs `raw_decode` in a loop. Worth also filing as a hive bug (`common/activity.rs` append is not atomic).

## 7. The settings audit globs non-Claude files

`find ~/.claude ~/Projects -name 'settings*.json'` → 106 files, of which **4 unparseable — and all 4 are `.vscode/settings.json` / `.zed/settings.json`** in vendored rust compiler trees. They are not Claude settings. The counts survive only because editor configs lack a `permissions` key.

Missing from scope entirely: `~/.claude.json` (per-project `allowedTools` in the main config), `/Library/Application Support/ClaudeCode/managed-settings.json` (enterprise, **highest precedence**), and the `~/.claude-work` profile's own settings. An audit that claims "deny 2" while never reading managed settings can be wrong about the actual effective policy.

**Fix:** enumerate the documented precedence chain explicitly, not by glob. Report "N files scanned, M were Claude settings, K unparseable-and-therefore-ignored-by-Claude-too" — the last category is a real finding (`/doctor` flags it) and the current design silently swallows it.

## 8. `glob.glob('**', recursive=True)` skips hidden directories

My first pass found **5** settings files; `find` found **106**. `**` does not descend into `.claude/`. Any Python scanner over `~/Projects` must use `os.walk` or shell out to `find`. This will bite `scan.py` too.

## 9. Loki cannot be backfilled

```
reject_old_samples: true
reject_old_samples_max_age: 1w
retention_period: 0s
enforce_retention_period: false
```

Confirms retention is not the constraint (correct in the plan) — but also means **history from DuckDB or transcripts can never be replayed into Loki** without a config change. If the plan intends any unification of historical + live cost, say so now.

`max_entries_limit_per_query: 5000` confirmed. Current volume is 734 `api_request` entries per 37h, so the ≤3h paging is prudent-but-not-yet-needed; fine.

## 10. The peak-concurrency anchor is a 34-hour sample presented as 7 days

`max_over_time(hive_windows_open[7d])` = **9**. Prometheus started 2026-07-28T17:15:18Z — the `[7d]` window contains ~34h. The plan correctly bans trend claims from Prometheus before 2026-08-11 but exempts "level assertions", and then anchors its entire thesis ("observed peak 9 vs N* 3.1, do not add agents") on a level assertion that is a **34-hour observation of a tail statistic**. The task brief claims peak 17; the plan overrides it with 9 and does not reconcile.

`activity.jsonl` has 29 days but the plan forbids reconstructing concurrency from it (124 opens / 179 closes — correct, verified). So **there is currently no valid multi-week concurrency measurement**, and the number that vetoes every concurrency recommendation is under-powered.

**Fix:** print it as `peak 9 (34h of gauge history — insufficient for a tail statistic; brief reports 17 over a longer unmeasured window)`. The *recommendation* (don't add agents) survives on the A-lever argument alone and doesn't need this number.

---

# P2 — Coverage gaps

## 11. Open Question 7 is already answerable, and the answer changes the routine tier

`~/.claude/daemon/` and `~/.claude/jobs/` are **not unused**. `roster.json` (5.7 KB, mtime Jul 25) has `supervisorPid`, a worker keyed `66d8a960` with rendezvous + PTY sockets and a full `dispatch` block including `source: "fleet"` and `--allowed-tools` args. `~/.claude/jobs/66d8a960/` has `state.json` + `timeline.jsonl`.

This is a supported headless execution + supervision substrate the user has already exercised once. It is a stronger first-routine target than a hand-rolled launchd plist (supervised, has a timeline log for verification, and is the thing `claude --bg` / `claude agents` manages). Resolve this before Phase 1 rather than shipping a plist writer.

## 12. Unexamined surfaces

- `~/.claude-monitor/` and `~/.claude-worktrees/` exist as profile roots (0 transcripts today, but `jsonl.rs` searches `~/.claude*/`). Hardcoding two roots will drift.
- `jobs/*/timeline.jsonl` — an unread structured event stream, likely the cleanest source for background-agent lifecycle.
- **Hook latency.** Loki emits `hook_execution_start` / `hook_execution_complete`. A slow hook is a direct tax on A (the runtime lever the whole thesis rests on) and the plan has no check for it despite the data existing today. `/doctor` flags slow hooks but does not attribute cost.
- **MCP.** `mcp_server_connection` events exist; the user has ~10 MCP servers configured. Zero checks. Context cost and connection failures are both A-levers.
- `git worktree list --porcelain` per repo is never cross-checked against `worktrees.json` — the plan only reads the registry, so an *unregistered* worktree (the "split-brain" the user's own memory warns about from the legacy shell `wt`) is invisible to `worktree-mortality`.

## 13. All 30 worktree paths exist on disk

Verified: `registered 30, live tmux 1, path missing 0`, ages 2–139d, 18 >30d, 15 >60d. So "29 dead" means "no tmux session", not "orphaned". `hive wt delete` removes the directory **and the branch**. The plan's PRUNE gate is well-constructed, but the finding text should say "29 have no running session" rather than "dead" — the word choice inflates the apparent safety of deletion.

Missing: the paired counter-metric for pruning. The plan mandates counter-metrics elsewhere and omits one here, on the only irreversible action. Add "worktrees recreated within 14 days of a prune" — if that is non-zero the gate is too aggressive.

---

# P3 — Phasing honesty and duplication

## 14. Phase 1 does not deliver three actions

Of the six Phase-1 checks:

| Check | Week-1 output |
|---|---|
| blocked-hours-by-cause | a finding whose artifact is **deliberately withheld** (correct, but it means no action) |
| supervision-capacity | **exists to refuse a prescription** — zero actions by design |
| decision-provenance | *"an approve/reject ratio cannot be computed"* — a caveat, not an action |
| root-census + scheduler-inventory | one action (install a routine), whose detector is broken (P0-3) |
| permission-surface | the real action: 4 ordered diffs |
| worktree-mortality | the real action: prune list |

**Two actions, not three**, and one of them is the irreversible one. That is still a good week 1 — but the plan should say so rather than showing a sample output with three numbered findings and an `apply?` prompt on the one artifact it has decided not to ship yet.

Also: **the ledger scores nothing on run 1**, and run 2 is 7 days out. The three-state scoring needs a fourth state (`NEW`) and the renderer needs a run-1 mode, or the first output has a prominent empty section.

## 15. Duplication with `/doctor` is larger than admitted

Diffs 1 and 2 of the permission patch (delete 180 read-only-redundant rules — verified 180; delete 2 inert `Write()` path rules — verified, both `Write(//tmp/**)` variants) are *exactly* `/doctor`'s dedup-and-unused-config territory, as is the unparseable-settings finding. The plan cedes "single-machine config hygiene" to `/doctor` and then ships two hygiene diffs as the credibility-building front half of its flagship patch.

That is defensible — `/doctor` doesn't know the read-only allowlist trick — but it must be stated, and the output should say "run `/doctor` first; these two diffs are the ones it won't make."

## 16. Verified-sound areas (no criticism manufactured)

These all reproduced exactly and the reasoning is good:

- **PromQL invariants.** Instant `claude_code_cost_usage_USD_total` → **0 series**; `last_over_time([7d])` → **22 series**. `resets([2d])` = 80. `hive_conversations_blocked` instant 0 / max_over_time 7d **2**. All three invariants are real and non-obvious.
- **DuckDB `tool_name` column is empty for all 88,486 PreToolUse rows** while `json_extract_string(data,'$.tool_name')` returns 88,486. Confirmed exactly — this would silently return zero rows.
- **DuckDB is not frozen.** Notification → 2026-07-30, SubagentStop → 2026-07-30, tool tier stops 2026-02-16. The reclassification to primary long-horizon source is correct and is the plan's best research call.
- **Permission audit.** allow 4,649 / deny 2 / ask 1; defaultMode unset in 91/91; chmod 48, git push 46, curl 23, rm 14, pkill 4, kill 2, sudo 1; 41 files >50 rules, max 116; 180 dead read-only; 2 inert path rules. Every figure verified.
- **Cost.** Loki `api_request` 37h sum = **$120.60**, exactly as claimed; 734 entries, 734 distinct `(ts, seq, sid)` — the "do not dedupe" note is right.
- **Spawn depth.** 1,547 metas, 895 `spawnDepth` values, all `1`. Confirmed.
- **Feature strings present in 2.1.220**: `sandbox` (1076), `excludedCommands` (10), `seatbelt`, `TeammateIdle` (30), `blocked_on_user` (5), `permission_mode_changed` (2), `ENHANCED_TELEMETRY` (6), `bypassPermissions` (213). The sandbox and traces recommendations are grounded in this binary.
- **`xargs -P1`**, transcript count (1,792 total / 105 root-level — a 17x undercount if you glob root-level only), `hive_conversations_archived`/`pinned` = 0 over 7d. All confirmed.
- The **anti-scorecard framing, the 3-finding cap, the voice lint, retirement-as-outcome, and supervision-capacity-as-a-refusal** are the strongest parts of the design and should not be diluted.

---

# Recommended changes, ranked

1. **Re-derive `verification-gate` with a published matcher and both bounds, or cut it from Phase 1.** It currently justifies a hook precondition on a number that is 14% under a reasonable reading.
2. **Replace the blocked-hours total with a censoring-aware statistic.** Headline = median (13.2 min, cap-invariant) + count of blocks >1h. Never print a censored total or a p90 that equals the cap. This also answers Open Question 2.
3. **Give the routine installer its own detector and test it on a synthetic fire before recording any prediction.** Add `roster.json` / `jobs/*/timeline.jsonl` as root sources.
4. **Delete the "57% archive-era" comparator** and every hours-weighted pre-July claim; annotate the permission-prompt collapse with `app_version`.
5. **Harden three readers**: `raw_decode` loop for `activity.jsonl`; precedence-chain enumeration (not glob) for settings incl. `~/.claude.json` + managed settings; `os.walk`/`find` instead of `glob(**)`.
6. **Restate the concurrency anchor as a 34-hour observation** and reconcile with the brief's 17.
7. **Resolve Open Question 7 now** — `~/.claude/daemon` is live, and it is probably the correct first-routine substrate instead of launchd.
8. **Add a counter-metric to the prune action** (recreated-within-14-days) and change "dead" to "no running session".
9. **Add two cheap high-value checks whose data already exists**: hook execution latency (Loki `hook_execution_start`/`complete`) and unregistered-worktree drift (`git worktree list --porcelain` vs `worktrees.json`).
10. **Say in the output that Phase 1 yields two actions**, and give run 1 an explicit no-ledger mode.

Snapshot and scratch queries: `/tmp/chiron-crit/` (`snap.duckdb`, `notif.csv`, `sfiles.txt`, `api.json`).