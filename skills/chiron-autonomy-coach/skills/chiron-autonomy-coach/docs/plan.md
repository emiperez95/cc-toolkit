> **Status: research output, not yet implemented.** Produced by a 14-agent workflow on
> 2026-07-30 (`wf_2bd90553-b92`, 1.8M tokens, 403 tool calls).
>
> **Read [`critique.md`](critique.md) alongside this.** An adversarial pass
> re-ran the queries below and found five load-bearing numbers that do not reproduce —
> most importantly the `verification-gate` percentage (72.1% → 14.2%, which flips the check
> from FAIL to PASS) and the blocked-hours total (varies 6× on an arbitrary censoring cap).
> Do not implement a check from this document without checking it against the critique first.

# Log Analysis Skill — Research & Plan

**Target:** `chiron-autonomy-coach` — a Claude Code skill that reads the local telemetry fleet and prescribes the next action for moving from ~10 parallel agents to supervised autonomy.

**Status of numbers in this document:** every figure below was re-measured against this machine on 2026-07-30 immediately before writing. Where a prior brief disagreed with what I measured, I use my measurement and say so.

---

## What the research actually says

### Five shipped features already do part of this. Build around them, not over them.

This is the finding that most changes the plan. The naive version of this skill — "read my session data, find friction, tell me what's wrong" — is shipped functionality four times over.

| Shipped | What it owns | Consequence for us |
|---|---|---|
| `/insights` | 30-day session-log analysis → HTML at `~/.claude/usage-data/report.html`: friction points ranked by frequency, task categories, session efficiency, copy-paste CLAUDE.md rules | **Cede prompt-friction analysis entirely.** Read its HTML output if present; never recompute it. |
| `/usage` (alias `/cost`) | Attributes recent consumption to skills, subagents, plugins, individual MCP servers; auto-flags any behaviour >10% of usage | **Cede cost totals.** Cite it as source of record. A second cost number that disagrees destroys trust in every other number we print. |
| `/doctor` (alias `/checkup`) | Install health, unparseable settings, unused skills/MCP/plugins vs context cost, slow hooks, CLAUDE.md dedup | **Cede single-machine config hygiene.** Emit "run `/doctor`" as a prescription. |
| `claude agents` | Background sessions grouped by state, "Needs input" pinned top, Haiku activity summaries refreshed 15s | **Do not build a blocked-agent view.** hive already has one; this is now native for `--bg` sessions. |
| `session-report` plugin (Anthropic Verified, 11k installs) | HTML report from `~/.claude/projects`: tokens, cache efficiency, subagents, skills, most expensive prompts | **Cede transcript token analytics.** |

What none of them can see is the fleet: cross-process concurrency, worktree lifecycle, permission-rule posture, and — the one number that requires joining two independent data sources — how long agents wait on a human who isn't there. That is the entire defensible wedge.

### The adoption ladder has no primary source. Do not score against it.

I could not find the Gated/Assisted/Parallel/Supervised-Autonomy/AI-Native model published by Anthropic anywhere — not docs.claude.com, not code.claude.com, not the engineering blog. It appears only in third-party write-ups of Cherny/Wu talks. There is also **no official metric or threshold for agents-per-human, concurrent-agent count, or agent-tree depth**, and no published risk taxonomy for which work must stay supervised.

Consequence: the skill must not render a "Step 2 of 5" score or a pass/fail gate table against ladder criteria. It can use the ladder's *vocabulary* as a frame, but any table that looks like a grade is an editorial opinion wearing the costume of a measurement.

What Cherny does say, and what is load-bearing, is the Step 2 bottleneck: *"Ten agents can finish assignments faster than one person can understand and approve their combined results… a review queue that consumes the productivity gain."* And the trap: *"scaling agent count before the loop earns widespread trust."* Plus the readiness test — "routine work can start, self-check, report status, and escalate without micromanagement."

### Nobody runs 100 persistent interactive agents. The number is a category error.

Every "100+ agents" account is ephemeral batch fan-out in sandboxes that exits on completion:

- **Anthropic's C compiler**: 16 agents, Docker containers, ~2,000 sessions, 2 weeks, ~$20k. The harness was literally `while true; do claude --dangerously-skip-permissions -p "$(cat AGENT_PROMPT.md)"; done`. Task claiming was **git itself as the lock** — agents write a file into `current_tasks/`, push conflicts force a second claimant elsewhere. Stated principle: *"it's important that the task verifier is nearly perfect, otherwise Claude will solve the wrong problem."* They added GCC as a differential-testing oracle.
- **Imbue**: 100+ Modal sandboxes; the hard part was **integration**, solved with a dedicated integrator agent that classified commits and produced one reviewable PR of separately-revertable commits.
- **Anthropic's own guidance**: *"The biggest productivity unlock is running 3-5 Claude sessions in parallel, each in its own git worktree."*
- **Cherny**: ~10 concurrent. **Kun Chen** (40+ PRs/day): 5-10 interactive, 20-30 counting background. **Kilo Code team**: 1-3 foreground, rest fire-and-forget. **Mitchell Hashimoto**: at most two.

This user's measured peak is **9** (`max_over_time(hive_windows_open[7d])`, verified). That already exceeds Anthropic's recommendation and matches Cherny. **The skill must never prescribe more concurrency.** Every practitioner who scaled did the same thing instead: split the fleet into a small watched foreground and a large unwatched background that produces PRs.

### The queueing model is the reframe that makes this actionable

There is a published G/G/1 model treating the human as the server:

```
N = (U × A) / (R × (1 − U))
```

where A = agent autonomous runtime, R = human reply latency, U = target utilisation. Fed this environment's own measurements (below): **N\* ≈ 3.1 against an observed peak of 9**. Inverted, to justify 100 agents at R = 8.8 min you need **A ≈ 3.7 hours** of unattended runtime. Current A is **6.8 minutes**.

> **Step 3 is not "9 agents → 100 agents". It is "7-minute autonomous runs → 3.7-hour autonomous runs."**

This is the skill's thesis. N scales linearly in A, so every prescription is judged on whether it raises A or lowers R, and nothing else ships. Caveat stated honestly in the output: the model's own author has no empirical data on context-switching cost and suspects it is non-linear; A and R are probably correlated (you reply faster to agents you're watching). It is a model, not a measurement, and must be labelled as one.

### Approval fatigue is a documented, named failure mode with a number

Anthropic measured that **users approve 93% of permission prompts**, and shipped auto mode in March 2026 explicitly in response. Their autonomy research found **only 0.8% of actions are irreversible** and 73% of tool calls had some human involvement. Real internal incidents cited: deleting remote git branches from misread instructions, uploading GitHub auth tokens, attempted unauthorised production DB migrations.

Rule precedence is **deny → ask → allow, first match wins, specificity ignored**. A broad deny cannot carry an allowlist exception. Which means an allow-only configuration is structurally incapable of expressing "mostly yes, except" — the exact posture this machine is in.

Two cheap, deterministic audit wins nobody else does:
- There is a **non-configurable built-in read-only Bash allowlist** (`ls cat echo pwd head tail grep find wc which diff stat du cd` + read-only git). Rules duplicating it are pure noise. I measured **180** such rules here.
- Since v2.1.210, *"Claude Code checks file permissions against `Edit(path)` and `Read(path)` rules only."* Path rules on `Write`/`Glob`/`MultiEdit`/`NotebookEdit` are accepted, emit a startup warning, and do nothing. I measured **2**.

### Sandboxing is free on macOS and is the highest-leverage single setting

Built in, no install — macOS uses Seatbelt. `sandbox.enabled: true` in `~/.claude/settings.json`. Auto-allow mode runs sandboxed Bash without prompting; explicit deny rules and content-scoped ask rules still hold. Critically for this setup: **the sandbox special-cases linked git worktrees**, allowing writes to the main repo's shared `.git` so `git commit` works.

The caveat must ship with the prescription: Go-based CLIs (`gh`, `gcloud`, `terraform`), plus `docker` and `watchman`, fail under Seatbelt and need `excludedCommands`. A prescription that breaks `gh` breaks `janus-wt-portal` on first run and never gets retried.

### Verification, not orchestration, is the constraint — and the review queue is where it lands

- Faros AI (22,000 developers): median PR review time **+441.5%**; incidents per PR **+242.7%**; **31.3% of PRs reached production with zero human review** (not by design — reviewers couldn't keep pace); code churn +861% at high AI adoption.
- Addy Osmani: agent PRs run **51% larger**; reviewer abandonment accounts for **38%** of rejected agent PRs.
- One engineer ran four AI reviewers across 146 PRs: of 617 flagged locations, **93.4% were caught by exactly one of the four tools**. This validates athena's heterogeneous 15-agent design and argues for making it a *gate* rather than a manual command.
- Kun Chen, on his own "no-mistakes" pipeline: **"68% of the changes I pushed through the no-mistakes tool had bugs in them."**

Anthropic's mechanism for this: `Stop` / `SubagentStop` / `TeammateIdle` hooks returning **exit 2** keep an agent working. Hard constraint the skill must state: **Claude overrides a Stop hook after 8 consecutive blocks.** It is a leash, not a loop. The parallel non-hook mechanism is `/goal <condition>`, re-evaluated after every turn.

### Routines: three tiers, and the obvious one is wrong for this setup

| Tier | Machine | Open session | Local files | Min interval |
|---|---|---|---|---|
| Cloud routines (`/schedule`) | Anthropic cloud | no | **no** | 1 hour |
| Desktop scheduled tasks | yours | no | **yes** | 1 minute |
| `/loop` (CronCreate) | yours | **yes** | yes | 1 min, 7-day expiry |

Worktree pruning needs the local worktree tree, so it **cannot be a cloud routine**. Desktop scheduled tasks (or a launchd agent) are the tier that removes the human from the root while keeping file access — the most under-known option relative to this setup.

Anthropic's internal use is narrow: *"backlog, docs, and ops."* Published patterns all end in a **draft PR, never an auto-merge**. Selection rule: *"Best jobs are read-heavy and low-stakes: morning reports, nightly cleanups, weekly research pulls."* Also flag: `/schedule` is hidden if `DISABLE_TELEMETRY` / `DO_NOT_TRACE` / `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` is set — a heavily instrumented setup may have silently disabled it.

### Feedback design: the format is the intervention

This is a self-measurement tool for one person on self-directed projects. That is a hazard, and the evidence is specific.

- **Kluger & DeNisi 1996** (607 effect sizes, 23,663 observations): mean d = .41, but **over 38% of feedback interventions made performance worse**. Mechanism: *"FI effectiveness decreases as attention moves up the hierarchy closer to the self and away from the task."* → **Every sentence must be about the system, never the operator.** "The permission gate on `Bash(git push)` is the top blocking edge" ships; "you are blocked 33% of the time" does not. Enforce with a regex lint, not with taste.
- **Cochrane audit-and-feedback** (Ivers 2012, 140 RCTs): median **4.3%** absolute improvement. Effective when it includes **both an explicit target and an action plan**, and is delivered **more than once**. → move one number at a time, run repeatedly.
- **Gollwitzer & Sheeran 2006** (94 tests, d = .65): if-then implementation intentions. → recommendation grammar is `WHEN <situation> THEN <action>`, with the artifact pre-written.
- **Etkin 2016** (six experiments): measurement raises output, lowers enjoyment, and **when withdrawn, previously-measured participants did less than never-measured controls**. Moderator that neutralised it: framing the activity as goal-directed rather than fun. → capability frame, never streaks/targets/personal-bests; episodic not ambient.
- **Epstein 2016** (CHI): abandonment causes include "discomfort with information revealed"; guilt is a named outcome. → checks must **retire** when a gap closes, so no permanent open loop.
- **Deming's funnel**: adjusting a stable process in response to noise increases variance. → distribution metrics need control limits before reporting.
- **Brehaut 2016** (Annals): one comparator per finding — *"using several comparators can create mixed messages"*; short actionable messages with optional detail; characterise data quality inline.

### Thin evidence, flagged as such

- **METR**: 16 developers, 246 tasks — 19% *slower* with AI while self-reporting 20% faster. But METR revised the methodology in Feb 2026 (developers who benefit most refused no-AI conditions even at $50/hr), now estimate an 18% *speedup*, and concluded *"We don't know if AI makes developers more productive."* Cite with caveats or not at all.
- **No research exists on solo developers measuring themselves.** DORA and SPACE both explicitly warn against the individual level. The entire psychological layer above is transplanted from clinical audit-and-feedback and consumer psychology. That transplant is unvalidated.
- **No published baseline for blocked-agent rate, worktree mortality, or cost-per-merged-PR.** All self-relative.

---

## What our data can and cannot answer

### The retention shape (measured, not assumed)

```
Prometheus   started 2026-07-28T17:15:18Z, retention 1y  →  ~34h of history
Loki         first log 2026-07-28T14:18                  →  ~37h of history
activity.jsonl  2026-07-01 → now, 8,700 events           →  29 days
DuckDB       2025-08-30 → today, 208k+ rows              →  11 months  (NOT frozen)
transcripts  1,791 files (1,653 = subagent)              →  ~6 months, with an 8-month hole
```

**Retention is not the constraint — the start date is.** Prometheus is running `--storage.tsdb.retention.time=365d`; Loki reports `retention_enabled: false`. Both simply began two days ago.

Consequence: **no trend, rate, or week-over-week claim may come from Prometheus or Loki for several weeks.** All history comes from three file-based surfaces the original brief under-weighted.

**Correction to the brief: the DuckDB archive is NOT frozen.** Five event types are still being written today — `Notification` (latest 2026-07-30), `SubagentStop`, `SessionStart`, `SessionEnd`, `PreCompact`. What stopped on **2026-02-16** is the tool tier: `PreToolUse` (88,486 rows), `PostToolUse`, `UserPromptSubmit`, `Stop`. This reclassifies DuckDB from historical curiosity to **primary long-horizon source**, and it is the only surface carrying `cwd` and `tmux_session` on live events.

**Correction: the transcript corpus is 1,791 files, not 105.** 1,653 of them are subagent transcripts under `<session-uuid>/subagents/`. A root-level `*.jsonl` glob undercounts by 12x, and globbing only `~/.claude` silently drops all `~/.claude-work` history.

**Correction: there is an 8-month hole in the transcripts.** 2025-08 through 2026-03 have zero records. Effective transcript history is ~6 months, 75% of it in the last 8 weeks. Any "over the past year" claim from transcripts is wrong.

### Answerable today, exactly

| Question | Source | Measured 2026-07-30 |
|---|---|---|
| Where does work wait, and on what? | DuckDB `Notification` × activity.jsonl `focus` | 1,100 notifications / 30d, 928 matched (84.4%), median **8.8 min**, p90 **82.5 min**, total **420.4 h**. `idle_prompt` **393.2 h (93.5%)**, `permission_prompt` 27.2 h (6.5%) |
| Agent unattended runtime (A) | inverse leg of same join | n=5,310, median **6.8 min** |
| Does any agent tree start without a keystroke? | `entrypoint` in transcripts | `cli` 104,605 / `sdk-cli` 15 / **nothing else** |
| Anything scheduled? | crontab, launchd | `no crontab`, **0** launchd agents |
| Has any agent delegated to an agent? | `subagents/*.meta.json` | 1,546 metas, **894 spawnDepth values, all exactly 1, zero at 2** |
| Fan-out per human prompt, 12 months | DuckDB SubagentStop/SessionStart | 2025-09 **0.25** → 2026-07 **3.29**; SessionStart *falling* 993 (Feb) → 182 (Jul) |
| Has any gate ever said no? | Loki `tool_decision` | 667 decisions, `decision`=accept ×667, `source`= hook 435 / config 232, **zero `user_*`** |
| Permission posture | 106 settings files | 92 with a permissions block: **allow 4,649 / deny 2 / ask 1**, `defaultMode` unset in **92/92**, **137** irreversible wildcards (chmod 48, git push 46, curl 23, rm 13, pkill 4, kill 2, sudo 1), **180** dead read-only rules, **2** inert path rules, **41** files over 50 rules (worst: 116) |
| Cost, by project and by caller | Loki `api_request` | 734 events / ~37h = **$120.60**. Sessions: $47.72, $25.49, $21.60, $13.93, $10.37, $1.34, $0.14. `query_source`: repl_main_thread $102.76, `agent:builtin:general-purpose` $8.34, away_summary $5.60, prompt_suggestion $1.92, compact $0.96, title $0.003 → **non-work overhead 6.9%** |
| Cache efficiency | Loki token fields | cache_read 125.9M of 131.0M = **96.1%** |
| Worktree state | worktrees.json + git | 30 registered, **29 dead / 1 live**; base branches: origin/main 27, origin/master 2, none 1; **only 2 merged**; 18 older than 30d, 15 older than 60d, oldest **139d** |
| Cross-session file collisions | DuckDB PreToolUse | **712** files edited by ≥2 distinct sessions historically |
| Context thrash | `compact_boundary` grep | 9 (Eve-online a89e2f9d), 7 (CSD-2729, work profile), 5, 4, 3×4. All 53 sampled compactions are `trigger: manual` |
| Verification coverage | DuckDB PreToolUse | **272 committing sessions, 196 ran no test = 72.1%** — window ends 2026-02-16 |
| Tool loop baseline | Loki `tool_result` | max exact `(tool, input)` repeat in any session = **2**; failure rate 12/667 = **1.8%** |
| hive feature usage | Prometheus gauges | `hive_conversations_archived` = 0, `pinned` = 0 over the full window — **built, never once used** |

### Answerable after N weeks of accumulation

| Question | Blocked by | Ready |
|---|---|---|
| Week-over-week anything from Prom/Loki | 34h of history | **~2026-08-11** (14d) |
| Cost per worktree / per ticket | Mechanism works (transcript dir encodes the cwd, `CSD-\d+` is a regex on it) but **no worktree session has run since telemetry started** | when one runs — render "no ticket-scoped sessions in window", never "$0" |
| Cost per named subagent | Only `general-purpose` has appeared in-window; the other 7 named agents haven't run | 2-3 weeks |
| Current-era rework rate | 37h yields only ~32 distinct file paths | 4-6 weeks |
| Shewhart control limits on distribution metrics | n=1 weekly observations | ~6-8 runs; fall back to the 11-month DuckDB distribution where the metric exists there |

### Needs new instrumentation (do not fake these)

| Question | Why not | Cost to unlock |
|---|---|---|
| **Merged without human review** | No commit SHA, branch, PR number, or merge state in *any* surface. `claude_code_commit_count_total` is broken: exactly one series ever recorded, value 1, for a session that made 3 commits in a repo that gained 5. The session→PR half *does* exist (`pr-link` transcript records, 871 of them, 19 PRs) | ~40-line `gh` collector |
| **Time-to-unblock per conversation** | No `blocked_since` anywhere. The Notification×focus join is a 30-day retrospective keyed on `tmux_session`, so it cannot resolve *which* window in a multi-window session is stuck | one gauge in hive |
| **Blocked time per tool** | Needs the traces beta (`claude_code.tool.blocked_on_user` span with `duration_ms`/`decision`/`source`) | 3 env vars, prospective only |
| **Permission mode drift** | `claude_code.permission_mode_changed` is documented but absent from the 14 event names actually emitted | upstream |
| **Current-era test-before-commit** | DuckDB PreToolUse stopped 2026-02-16; Loki truncates `tool_input` at ~256 chars (42% of Bash commands) | re-enable one hook |
| **API error / retry cost** | `api_error` has **zero** events. Genuine absence, not a collection gap | n/a — report `tool_result.success` instead |
| **Effort-vs-cost** | `effort` label has one value (`xhigh`) | n/a |

---

## The skill

**Name:** `chiron-autonomy-coach`
**Trigger:** `/chiron`, plus `/chiron <check>` for one check expanded, `/chiron why N` for root-cause fan-out.
**Cadence:** weekly or on demand. **Never daily, never ambient.** hive's TUI header and Grafana already carry the always-on numbers; n=1 daily counts for a solo developer are almost entirely common-cause variation.

### What it does

Three phases, in a fixed order:

1. **Score the ledger.** Re-execute every open prediction from the previous run *before generating anything new*. Three outcomes: HIT (retire the check — the gap closed), NOT-APPLIED (the artifact was never installed; carry forward unchanged), APPLIED-AND-MISSED (the intervention happened and the number didn't move — **the causal theory is falsified**; retire the recommendation, and the next finding on that metric must name what was disproved).
2. **Run 15 checks.** Deterministic scripts. Level assertions always report; distribution metrics must clear Shewhart limits first.
3. **Prescribe at most three things**, each as an if-then implementation intention with the artifact already written, and for the routine case, already installed and verified to have fired.

The distinguishing property versus every other tool in this space: **it closes the loop.** It doesn't suggest a launchd routine, it writes the prompt, writes the plist, does a dry `-p` run, bootstraps it, polls the log for a real fire, and only then records the prediction. A ledger is only worth keeping if its predictions actually get tested.

### What the user sees

```
CHIRON · run 4 · 30 Jul 2026 · weekly

LAST RUN'S PREDICTIONS                        scored before anything new is generated
  HIT       prune routine installed → dead worktrees under 10        29 → 6   [retiring]
  NOT-APPL  deny-starter → reject_rate leaves zero                   patch never applied
  OPEN      self-continuation → blocked h/wk under 60      6d of 14d, 101 → 84

────────────────────────────────────────────────────────────────────────────
1  WORK WAITS ON ABSENCE, NOT APPROVAL — and the shape has inverted

   393 of 420 blocked hours (93.5%) are idle_prompt: a turn ended and nothing
   happened for a median 8.8 min, p90 82.5 min.  Permission prompts are 6.5%.
   In the 2025-08 → 2026-02 archive era permission blocking was 57% of the wait.
        [duckdb Notification × activity.jsonl focus · 928/1100 matched · 30d]

   WHEN a turn ends with an unfinished hive todo and this session's tests passed,
   THEN continue instead of stopping.
     → written   ~/.claude/hooks/chiron-continue.sh + settings patch   [34 lines]
     → BLOCKED   on finding 3. Will not install over 2 deny rules with
                 defaultMode unset in 92/92 files and Bash(rm:*) in 13 of them.
     → predicts  blocked h/wk 101 → under 60 by 13 Aug
     → assumes   human wait is a binding constraint, not a life schedule
     apply? [y/N/why/never]

2  NOTHING PRUNES WORKTREES, AND THE OBVIOUS TEST DOESN'T WORK HERE

   29 of 30 registered worktrees are dead; 18 exceed 30 days, oldest 139.
   Only 2 are merged into their base — and both are on origin/master, not main.
   27 sit on origin/main unmerged; 1 has no remote at all.
        [hive_worktrees gauge + worktrees.json + per-repo git walk · now]

   WHEN a worktree is merged into its detected base, OR has no commit and no
   conversation in 30d and is older than 60d, THEN delete it.  15 candidates:
     $ hive wt delete clear-session jira-reports          139d, no activity 94d
     ... 14 more, plus 12 listed REVIEW (never auto-suggested for deletion)
     → and the structural fix, ranked higher: `hive wt new` should hand back an
       idle registered worktree instead of creating a 31st. Launch cost, not
       disk, is what caps sustainable concurrency.  [hive issue drafted]

3  POLICY IS EXPRESSIBLE ONLY AS EXHAUSTION

   4,649 allow rules across 92 files · 2 deny · 1 ask · defaultMode unset in all 92.
   Bash(chmod:*) in 48 files, Bash(git push:*) in 46, Bash(curl:*) in 23, Bash(rm:*) in 13.
   Zero of 667 tool decisions in 37h were made by a human (hook 435, config 232);
   `decision` has exactly one value, so an approve/reject ratio cannot be computed.
   The absence is the finding.
        [92 settings files · Loki tool_decision 37h]

   Four diffs, in order — the first two change no behaviour at all:
     1  DELETE 180 rules redundant against the built-in read-only Bash allowlist
     2  DELETE 2 inert path rules on Write/Glob (Claude checks Edit()/Read() only)
     3  HOIST ~110 rules duplicated across 21 clear-session worktrees to project root
     4  ADD the first real policy: deny curl/wget, ask on git push and rm,
        deny Read on credential paths, sandbox.enabled with excludedCommands
        for gh/docker/watchman/gcloud/terraform (Go CLIs fail TLS under Seatbelt)
     $ chiron apply policy --dry-run                                [diff: 214 lines]

────────────────────────────────────────────────────────────────────────────
MORE AGENTS IS NOT THE MOVE

   At a measured 8.8-minute reply latency, 100 agents needs 3.7-hour unattended
   runs. Current unattended run is 6.8 minutes. The model puts sustainable
   concurrency at 3.1 against an observed peak of 9.
   The lever is runtime, not window count.
        [G/G/1, U=0.80 — a model fed real inputs, not a measurement.
         Assumes constant context-switch cost; its author says that is untested.]

CHECKED, NO ACTION (9)
   cost $78/day, overhead 6.9%          within limits — /usage is source of record
   cache read share 96.1%                within limits
   concurrency peak 9                    within limits
   tool loop  max exact repeat 2         under threshold 5
   tool failure rate 1.8%                under threshold 15%
   write collisions  1 in 37h            Eve-online/memory/MEMORY.md, 2 sessions
   context thrash  1 conv at 9, 1 at 7   over threshold — deferred, 3-finding cap
   spawn depth  max 1 of 894             unchanged 11 months, suppressed until it moves
   fan-out ratio 0.25 → 3.29 over 12mo   verifies finding 1 next run; no action now

DATA HEALTH
   Prometheus 34h, Loki 37h. No trend claim is made from either before 11 Aug.
   activity.jsonl 29d. DuckDB 11mo, but tool-level events stop 2026-02-16 —
   no line is drawn across that gap. Transcripts ~6mo with an 8-month hole
   (2025-08 → 2026-03). 16% of notifications matched no focus event and were dropped.
   Cost is API-list reconstruction from Loki, never PromQL (claude_code_* counters
   reset 238× in 2d and disagree with Loki by up to 20× on a single session).

NOT MEASURED
   merged-without-human-review   — needs a gh collector (~40 lines, scaffolded)
   time-to-unblock per agent     — needs hive_conversation_blocked_seconds{id}
   blocked time per tool         — needs CLAUDE_CODE_ENHANCED_TELEMETRY_BETA

RETIRED
   worktree mortality — under target 3 runs running. Check removed. Nothing to do.
```

### Rules the renderer enforces mechanically

- **Three findings, hard cap.** Everything else goes to CHECKED or is dropped. A finding that cannot name both the action it triggers *and* the action a good result would trigger is dropped by construction (Google's GSM gate: *"if no action will be taken, there is no point in measuring"*).
- **Voice lint.** Regex rejects any second-person subject within N tokens of a metric.
- **One comparator per finding.** Never both a trend and a threshold on the same number — the reader picks the flattering one.
- **Every claim carries surface and window inline.** No exceptions.
- **Silence is a valid run.** If nothing clears the limits, print the ledger and stop. Do not manufacture a third finding. (The mature tools in this space drift into badges and "personality insights" precisely because they ran out of real findings.)
- **Retirement is a first-class outcome**, announced.
- **`skip N` → permanent suppression**, filtered before triage. A rejected recommendation never reappears.

---

## Checks

Grouped by failure mode. Every query below was executed against this machine.

### ROOT — what starts work

| Check | Query | Threshold | Action | Data today |
|---|---|---|---|---|
| **root-census** | `find ~/.claude/projects ~/.claude-work/projects -name '*.jsonl' \| tr '\n' '\0' \| xargs -0 -P1 grep -hao '"entrypoint":"[a-z-]*"' \| sort \| uniq -c` — **`-P1` is mandatory**; parallel greps to shared stdout interleave and lose matches (I measured 99,217 vs 98,461 over the same files) | Any root whose entrypoint is neither `cli` nor `sdk-cli` in 7d. Currently **0** | Install the first routine — custodial and reversible only (worktree prune), never code-writing. Tier by local-file need: launchd/Desktop task if it touches worktrees, cloud routine if read-only. Follow `workflows/install-routine.md` end to end | **yes** |
| **scheduler-inventory** | `crontab -l`; `ls ~/Library/LaunchAgents \| grep -iE 'claude\|hive'`; `CronList`; `/schedule list` | 0 registered = FAIL | Leading indicator for root-census. If scheduler >0 but roots still 0, the job is registered and silently not firing — read `~/.hive/cache/routines/*.log` and report the failure instead of re-recommending the install | **yes** |

> Collapse these two into **one binary line** in the output. Once a routine exists they flip to PASS permanently and measure nothing thereafter — they are compliance metrics, not outcome metrics.

### DRAIN — where work waits

| Check | Query | Threshold | Action | Data today |
|---|---|---|---|---|
| **blocked-hours-by-cause** *(headline)* | `cp` the DuckDB, then `SELECT epoch(timestamp) ts, json_extract_string(data,'$.tmux_session') tmux, json_extract_string(data,'$.notification_type') nt FROM all_events WHERE event_type='Notification' AND timestamp >= now() - INTERVAL 30 DAY`. Join each to the first `focus` event on the same `session` in activity.jsonl with `ts > notif.ts`, capped 4h. **`ts` is ISO8601 with offset — `datetime.fromisoformat().timestamp()` before comparing.** Use `$.notification_type` (3 clean values), never parse `$.message` | `idle_prompt` share of blocked hours >50% ⇒ the constraint is absence, not approval. Measured **93.5%**. Separately count blocks >60 min as unattended-agent incidents (~1h is also the documented supervisor idle timeout — past it the agent may be dead, not waiting) | Self-continuation Stop hook, **not** allowlist work. Conditions: (a) `hive todo next` returns a todo, (b) this session's test marker exists, (c) fewer than 6 consecutive continues (hard cap under the documented 8-block override). **Refuses to install until permission-surface passes** | **yes** |
| **blocked-hours-by-project** | same join, `GROUP BY tmux_session` → map to project via projects.toml / worktrees.json. Denominator: `topk(8, max_over_time(hive_active_seconds_total[29d]))` | Any single session >25% of total blocked hours; or blocked hours exceeding focused hours | Name **one** project. It gets the first verification loop, wired to its existing CI. Never prescribe fleet-wide off a single-project signal | **yes** |
| **supervision-capacity** | R from the forward leg (median **8.8 min**); A from the inverse leg, focus → next Notification, same session, ≤4h (n=5,310, median **6.8 min**). Cross-check A against `{"subtype":"turn_duration"}` records. Concurrency **from `max_over_time(hive_windows_open[7d])`**, never from activity.jsonl open/close pairing (124 opens vs 179 closes — reconstruction halves it) | `observed_peak > 1.5 × N*`. Measured 9 vs **N\* ≈ 3.1** | **This check exists to refuse a prescription.** It is what stops the skill ever recommending more concurrency. Report A_required: 20 min for 9 agents, 3.7 h for 100. Print the assumptions as assumptions | **yes** |
| **time-to-unblock per conversation** | Fleet proxy only: `count_over_time((hive_conversations_needs_attention > bool 0)[6h:1m])`. **Always probe gauges with `max_over_time` first** — `hive_conversations_blocked` reads 0 instantly and 2 over 2d | >30 consecutive minutes with `needs_attention` > 0 | Report the proxy; state plainly that the real metric doesn't exist. File the hive issue naming `common/registry.rs` | **no** |

### VERIFIER — what checks the work

| Check | Query | Threshold | Action | Data today |
|---|---|---|---|---|
| **permission-surface** | Walk all `settings*.json` under `~/.claude` and `~/Projects`. Classify each rule: live / dead-readonly / inert-path-rule / irreversible. **Regenerate the redundancy lists every run** — both are version-fragile behaviours | Any file with `allow>0 AND deny==0 AND defaultMode unset` = FAIL (**92/92**). Any irreversible wildcard (**137**). `allow>50` in one file (**41 files**) | Four ordered diffs (delete-redundant → delete-inert → hoist duplicates → add first real policy + sandbox). The first two change no behaviour and buy the credibility the fourth needs | **yes** |
| **decision-provenance** | Loki, paged ≤3h, dedupe on `(ts, event_sequence, session_id)`: `{service_name="claude-code"} \| event_name=`tool_decision`` grouped by `source`, `decision`, `tool_name` | `human_decision_rate < 5%` over 7d with >200 decisions. Measured **0.00% of 667**. `reject_rate == 0` ⇒ no evidence any rule was ever load-bearing | Report that an approve/reject ratio **cannot be computed** — do not fabricate 100% approval. Create a signal: move the highest-fired irreversible patterns from `allow` to `ask` so the next run has a denominator. Note the 5% figure is reasoned, not calibrated — there is no non-zero sample | **yes** |
| **verification-gate** | DuckDB, **`json_extract_string(data,'$.tool_name')` — the `tool_name` COLUMN is an empty string for all 88,486 PreToolUse rows and returns zero rows silently.** Also `committed` is a reserved word; alias as `did_commit`. Current era: transcripts, and commits are first-class — `select(.toolUseResult\|type=="object") \| select(.toolUseResult.gitOperation.commit)`, never a bash regex | >30% of committing sessions ran no test. Measured **72.1%** (272 committing / 196 unverified), labelled *through 2026-02-16* | PostToolUse hook on `Bash(git commit*)` writes a per-session `tests_passed` marker; Stop hook **reports** (does not block) commits without one. Escalate to blocking only after two clean runs. This marker is condition (b) of the self-continuation hook | **partial** |
| **merged-without-human-review** | `select(.type=="pr-link")` gives session→PR (871 records, 19 PRs). The review side needs `gh pr list --state merged --json number,mergedAt,reviews,additions,deletions` | >30% merged with zero human reviews | Scaffold `scripts/collect_pr.py` and install it as the **second** routine (read-only → cloud-eligible). Until then, state the blind spot verbatim | **no** |

### WASTE — work that never lands

| Check | Query | Threshold | Action | Data today |
|---|---|---|---|---|
| **worktree-mortality** | `sum by (state) (hive_worktrees)` (**dead=29, live=1**) + `jq '.worktrees \| to_entries[]'` (nested under `.worktrees`, not root) + per-repo base detection: enumerate `refs/remotes/origin`, pick main/master/develop. **Do not hardcode `origin/main`** — 2 of 30 are on master, 1 has no remote, and merged-only yields exactly 2 candidates | PRUNE = merged into detected base **OR** (no commit in 30d AND no conversation in 30d AND age >60d) → **15 candidates**. Everything else → REVIEW, never suggested for deletion | Emit the literal `hive wt delete` block for PRUNE only. Rank **pooling above pruning**: `hive wt new` should hand back an idle worktree. Pruning cleans up; pooling raises sustainable concurrency. File as a hive issue | **yes** |
| **abandoned-work** | Classify each top-level transcript by its trailing meaningful record: dangling `tool_use` with no `tool_result` = abandoned mid-tool; trailing human prompt with no reply = abandoned after prompt | Abandoned share >15% (baseline 18%). Paired counter-metric: commit-reaching rate (12%), so "fewer abandoned" can't be gamed by starting fewer sessions | Name each session; offer `claude --resume <sid>` or archive via hive's `A`. **`hive_conversations_archived` and `hive_conversations_pinned` are both 0 across the entire window — built, never used once.** Cheapest action in the set: shipped functionality, no new config | **yes** |
| **context-thrash** | `grep -c '"subtype":"compact_boundary"'` across **both** profile roots (a single-root scan misses the 7-compaction CSD-2729 conversation). Live proxy: `cache_read_tokens` from Loki `api_request` | ≥3 compactions = thrashing, ≥5 = split the task. Live: >700k on a 1M model = 70% fill. All 53 sampled compactions are `trigger: manual` — this is a human pattern | Restart from a fresh context seeded by hive's conversation note + `hive todo list`; write the handoff into `conversations.json`. Append the CLAUDE.md rule that most extends context: redirect output to a log and tail it. Directly serves the A-lever — a 3.7h run is impossible if context dies at 40 min | **yes** |
| **shared-state-collision** | Historical: DuckDB PreToolUse with the `json_extract` fix → **712 colliding files**. Live: Loki `tool_result` filtered to Edit/Write/MultiEdit; `file_path` survives the ~256-char truncation because it is short and first, `command` and `content` do not | ≥2 distinct sessions writing one path within 1h. Partition: inside a registered worktree (isolation failed) vs outside (isolation never applied) | The finding is *where*, not *that*. Collisions cluster in `~/.claude/plans/*.md` (17 sessions on single files) and per-project `memory/MEMORY.md` — **outside** the worktree, so worktree isolation does not protect them. Per-session plan filenames; serialize memory writes; route in-repo collisions through `hive wt new` | **yes** |

### GUARDS — runaway

| Check | Query | Threshold | Action | Data today |
|---|---|---|---|---|
| **runaway-cost** | Loki **only**, paged ≤3h, sum `cost_usd` by `session_id` → project via `ls ~/.claude*/projects/*/<sid>.jsonl` (100% attribution; there is no project label anywhere in Prometheus or Loki) | Calibrated to this machine, not blog defaults: per-request >$1.20 (measured p99); per-session-day >$25 WARN, >$50 FAIL. Anchor to ~$78/day. **No week-over-week before 14d of Loki** | Report by project and `query_source`. Overhead is 6.9% — below the 10% threshold, so report as quiet. Cite `/usage` for totals | **yes** |
| **tool-loop** | `md5(tool_name + '\0' + tool_input)` per session from Loki `tool_result` | ≥5 identical repeats (measured baseline max = **2**), FAIL at ≥10. **Do not alert on per-tool call volume** — the widely-cited "cap at 8 calls per tool" would fire constantly on healthy sessions here (Bash 465 calls in 37h). Secondary: failure rate >15% over a sliding 20-call window (baseline **1.8%**) | Name the session and the repeated call; prescribe interrupt + fresh-context restart. Print the known precision defect: the hash is a **prefix** hash because `tool_input` truncates at ~256 chars | **yes** |

### Context, reported but not actioned

| Check | Note |
|---|---|
| **fan-out-vs-trust** | Ratio 0.25 (2025-09) → **3.29** (2026-07) while SessionStart *fell* 993 → 182, and human decision rate is 0%. This is Cherny's named trap as a single trend line. Use it to **veto** concurrency recommendations; it is not itself an action. |
| **spawn-depth** | 894 values, all exactly 1. Zero at depth 2 across 11 months. Report **once**, then suppress until it moves — a finding repeated weekly with no change is how the whole briefing gets skimmed. Note the correct diagnosis: 108 workflow manifests exist with a max fan-out of 109 agents, so the user is **not** capacity-limited. The ceiling is that fan-out only ever starts with a keystroke. |

---

## Implementation plan

```
~/Projects/00-Personal/03-agents/cc-toolkit/skills/chiron-autonomy-coach/
├── SKILL.md
├── prompts/
│   ├── score-ledger.md      runs FIRST, before collection
│   ├── triage.md            GSM gate, level-vs-distribution split, 3-finding cap,
│   │                        one-comparator rule, voice lint, suppression filter
│   └── prescribe.md         if-then grammar, artifact templates, ordering constraints,
│                            prediction recording
├── scripts/
│   ├── run.py               --quick (Prom+Loki+fs+hive, ~15s)
│   │                        --full  (+DuckDB, ~60s)   [default]
│   │                        --deep  (+full transcript corpus, background, minutes)
│   ├── lib/promql.py        LINT: raises on any bare `claude_code_` selector not wrapped
│   │                        in last_over_time/max_over_time; refuses rate()/increase()
│   │                        on hive_* (all-time projections, they never reset)
│   ├── lib/loki.py          paging client, ≤3h windows, dedupe on
│   │                        (ts, event_sequence, session_id), backtick metadata syntax
│   ├── lib/duck.py          cp to a read-only snapshot first (still being appended);
│   │                        SELF-TEST: asserts json_extract_string(data,'$.tool_name')
│   │                        returns >0 rows and fails loudly if not
│   ├── lib/scan.py          globs BOTH profile roots; subagent transcripts first-class;
│   │                        workflow manifests by regex `.*/workflows/wf_[^/]*\.json`;
│   │                        mtime-keyed cache (hive's conversation-scan.json idiom);
│   │                        NEVER xargs -P with grep to shared stdout
│   ├── lib/attribute.py     session_id → transcript path → project / worktree / CSD-\d+
│   ├── lib/gitbase.py       per-repo base branch detection + no-remote handling
│   ├── blocked.py           the headline join; emits both R and A legs;
│   │                        subtracts hive's pmset sleep intervals
│   ├── permissions.py       92-file audit + four ordered patches
│   ├── worktrees.py         registry × git × age, PRUNE/REVIEW split
│   ├── outcomes.py          session classification, gitOperation, pr-link, spawnDepth,
│   │                        entrypoint, compaction counts
│   ├── capacity.py          N* and A_required; prints assumptions as assumptions
│   ├── control.py           Shewhart limits — DISTRIBUTION metrics only
│   ├── ledger.py            predictions.jsonl with three-state scoring
│   └── emit/                each artifact + a one-command rollback
├── workflows/
│   ├── install-routine.md   write → dry-run → install → verify a real fire → record
│   └── remediate.md         user-invoked only: the 92-file settings migration
└── state/  →  ~/.hive/cache/chiron/{ledger,suppressed,baseline}.json
```

### Is a Workflow required? No — with two bounded exceptions.

The weekly run is **single-pass**. Twelve of fifteen checks are deterministic queries; an LLM adds latency, cost, and a chance to hallucinate the one thing that must be exact. `run.py` emits a few KB of JSON and the model's only job is: score the ledger, apply the gate, pick ≤3, write artifacts, ask. One context, a few thousand tokens. A 15-agent report generator would also be self-refuting given the skill's own thesis.

Two things earn more:

- **`workflows/install-routine.md`** — procedural, not multi-agent. A plist that loads but never fires reads as "installed", and a half-done install is worse than none. Refuses to record a prediction until a real fire lands in the log.
- **`workflows/remediate.md`** — genuinely parallel independent work across ~92 settings files with per-file verification. **User-invoked only.** The weekly run never fires it.
- **`/chiron why N`** — opt-in root-cause fan-out, 3-5 agents each scoped to one candidate cause over a transcript slice. Charging that weekly and unprompted is exactly the trap the skill diagnoses.

### Phasing

**Phase 1 — ship this week (all data exists, all queries verified).**
`blocked-hours-by-cause` · `permission-surface` · `worktree-mortality` · `root-census` + `scheduler-inventory` (one line) · `supervision-capacity` · `decision-provenance` · the ledger · the renderer with the voice lint and the 3-finding cap.

That is the four known gaps plus the reframe, and it produces three real actions on run 1. Deliberately excluded from Phase 1: the self-continuation Stop hook. Ship the *finding* immediately; ship the *artifact* only after the policy patch has landed.

**Phase 2 — week 2.**
`abandoned-work` (cheapest action in the whole set — resumes shipped functionality that has literally never been used) · `context-thrash` · `shared-state-collision` · `verification-gate` historical · `runaway-cost` · `tool-loop`. Scaffold `collect_pr.py` and install it as the second routine.

**Phase 3 — week 4+, gated on data.**
Enable Shewhart limits once ~6 runs exist; before that, distribution metrics report a raw value with an explicit "no baseline yet" tag rather than a suppressed one. Turn on week-over-week from Prom/Loki after 2026-08-11. Light up cost-per-worktree the first time a worktree session runs. Light up `blocked_on_user` automatically if the span appears.

### Non-negotiable implementation invariants

| Rule | Evidence |
|---|---|
| Wrap every `claude_code_*` PromQL in `last_over_time(...[Nd])` | Instant query returns **0 series**; `last_over_time([7d])` returns **7**. A naive skill reports "$0, all clear" and is confidently wrong |
| Cost never from PromQL | `resets[2d]` = **238**; one session reads $1.10 in Prom vs $21.60 in Loki (19.6×) |
| `max_over_time` before declaring a gauge dead | `hive_conversations_blocked`: 0 instant, 2 over 2d |
| Never `rate()`/`increase()` on `hive_*` | All-time projections of activity.jsonl, recomputed each scrape — verified equal to the file |
| Concurrency from the gauge, never event pairing | 124 opens vs 179 closes; reconstruction gives 5 against a true 9 |
| DuckDB: `json_extract_string(data,'$.tool_name')`, never the column | The column is empty for all 88,486 PreToolUse rows — queries return zero rows **silently** |
| DuckDB: `committed` is a reserved word | Parser error; alias as `did_commit` |
| `cp` the DuckDB before reading | Still being appended to today |
| activity.jsonl key is `event`, ts is ISO8601 with offset | Wrong key returns 8,700 rows of `None`; epoch comparison TypeErrors |
| Glob both `~/.claude` and `~/.claude-work`, include `subagents/` | 1,791 files, 1,653 of them subagent |
| `xargs -P1` for grep to shared stdout | Measured 756 lost matches at `-P8` over 300 files |
| Loki paged ≤3h with dedupe | 5,000-entry cap silently truncates |
| **Do not** dedupe Loki by `request_id` | 734 events, 734 distinct ids, zero dupes. The mirroring problem is real for *transcripts*, not for Loki — apply it only there |
| Detect base branch per repo | 27 origin/main, 2 origin/master, 1 no remote. Hardcoding main yields an empty prune list |

---

## What we should ALSO instrument

Ranked by (checks unlocked) ÷ (effort).

**1. Re-enable the DuckDB `PreToolUse`/`PostToolUse` logger.** *Effort: one hook entry.* `~/.claude/settings.json` already registers both events, so the logger was narrowed rather than removed. Restoring it returns **four** checks to full fidelity from day one instead of week six: current-era verification-gate, rework rate, time-to-first-commit, and parallel collision. This is by a wide margin the cheapest high-value change available, and it also closes the 5.5-month tool-level gap going forward.

**2. `hive_conversation_blocked_seconds{id, project}`.** *Effort: one gauge.* `common/registry.rs` already knows the status transition. Stamp `blocked_since` when a conversation enters a blocked state, clear on exit, export the delta. This converts the headline metric from a 30-day retrospective join keyed on `tmux_session` into a **live, per-agent, alertable** number — and it is the prerequisite for ever routing a blocked queue automatically. Unlocks `time-to-unblock`, and makes `blocked-hours-by-cause` real-time rather than archaeological.

**3. `OTEL_LOG_TOOL_DETAILS=1`.** *Effort: one env var, local-only stack so privacy cost is near zero.* Unlocks `agent.name`, `skill.name`, `plugin.name`, `mcp_server.name`, `mcp_tool.name` labels on the cost and token series — currently absent. This is what makes "what does the athena 15-agent review cost per run?" and "which of the 7 named subagents earns its keep?" answerable. Also un-masks real workflow names (otherwise replaced with the literal `custom`).

**4. The `gh` PR collector.** *Effort: ~40 lines + a cloud routine.* `gh pr list --state merged --json number,mergedAt,reviews,additions,deletions` → `~/.hive/cache/pr-review.jsonl`, joined to the existing `pr-link` transcript records by `prNumber` + `prRepository`. This is the **only** surface that crosses the tool boundary. Everything else the skill measures is upstream of merge: it can prove work started without a human but not that the work was good. That is precisely the blind spot DORA warns about, and it is the one gap that changes what the skill is able to claim.

**5. Traces / Tempo — worth enabling, not worth building on yet.** `CLAUDE_CODE_ENABLE_TELEMETRY=1` + `CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1` + `OTEL_TRACES_EXPORTER=otlp`. The span hierarchy is `claude_code.interaction` → `claude_code.llm_request` / `claude_code.hook` / `claude_code.tool` → `claude_code.tool.blocked_on_user`, and that leaf carries `duration_ms`, `decision`, `source`. Ranking tools by summed `blocked_on_user` produces a directly actionable allowlist/sandbox/hook backlog — the per-tool attribution the DuckDB join fundamentally cannot give (it is keyed on tmux session, not tool call). Spans also carry `agent_id` / `parent_agent_id`, which would turn spawn-depth from a 1,546-file walk into a trace query, plus `workflow.run_id` / `workflow.name`.

**Assessment: enable it now, design nothing around it for 4-6 weeks.** It is prospective only — it changes nothing retroactively — and a permanently empty panel reads as broken. The skill should **re-probe for the span on every run** and light the check up automatically when data appears. Note also that Tempo is not currently in the stack, so this is a real infra addition (another container, another retention policy) rather than an env var; and OTEL vars are **not** propagated to subprocesses, so any nested `claude -p` launched from a Bash tool call stays telemetry-dark unless the wrapper re-exports them — which matters directly if the skill starts prescribing fan-out.

**Not worth instrumenting:** `api_error` (zero events — genuine absence), `effort` variation (single value), `claude_code_commit_count_total` (broken, one series ever). List these as "will populate if it happens" so a future run picks them up without a redesign.

---

## Risks and anti-goals

**This must not become a dashboard.** Grafana already has six panels of exactly this data with no alerting, no thresholds, and no recommendations. Rebuilding any of them adds zero. The differentiation is entirely in the interpretation layer.

**This must not become a scorecard.** A `FAIL 5 / WARN 4 / PASS 5` headline, or a "Step 2 of 5" gauge, is a grade rendered with the authority of a measurement — on a self-directed personal project, weekly. By run 3 the FAILs the user hasn't fixed are still FAILs, and a persistent unmoving failure count is the guilt configuration. This is why the gate table lives behind `--gates` and the main screen shows three findings plus "CHECKED AND QUIET (n)".

**The self-measurement hazard is real and specific to this user.** hive, athena and the seven named subagents are things built for their own sake — precisely Etkin's category. Six experiments show measurement raises output, lowers enjoyment, and when withdrawn leaves participants doing *less* than never-measured controls. Mitigations, all load-bearing: capability framing rather than activity volume (the moderator that neutralised the effect); episodic invocation, never ambient; no streaks, no daily targets, no personal bests; graceful retirement so a closed gap doesn't become a permanent open loop. I cannot prove the net is positive. The honest position is that this might make the work feel more like work, and the user should stop running it if it does.

**Goodhart, in the specific form that applies here.** The dangerous mechanism for a solo self-measurer is not adversarial gaming — it is **causal Goodhart**: intervening on a proxy that correlates with the goal but doesn't cause it. Every prescription therefore prints its causal assumption so it can be rejected ("assumes human wait is a binding constraint, not a life schedule"). **Extremal Goodhart** applies too: the Step 2→3 move is by definition into the tail of the observed distribution, so relationships fitted at 9 concurrent agents must not be extrapolated to 100 — which is exactly why the output states A_required rather than projecting throughput.

**Every adoption metric needs a paired counter-metric.** If the skill nudges toward longer autonomous runs, it must simultaneously report a quality counterweight (rework, revert share, abandoned-mid-tool rate). A single gameable target is the thing DORA explicitly says not to ship.

**The highest-consequence hazard in the whole design: the self-continuation Stop hook.** A hook that keeps agents working, on top of 4,649 allow rules, 2 deny, `defaultMode` unset in 92/92, `Bash(rm:*)` in 13 files and `Bash(git push:*)` in 46, is a loop that can push to remotes and delete files unattended, with nobody watching. The ordering constraint — policy patch lands first — **must be enforced in the state file that the hook installer reads**, not in prose the user might skip. A user who applies the continuation hook and skips the policy patch has been made materially worse off by this tool. This is the one thing here that can cause harm rather than merely waste time.

**The prune list is the one irreversible action the skill can suggest.** Merged-into-base is unambiguous. "No commit in 30 days" cannot distinguish a parked long-lived branch from an abandoned one. Hence the three-conjunctive-condition gate and the REVIEW bucket. One bad `hive wt delete` costs more trust than ten good findings earn.

**Do not re-derive what a built-in already computes.** One visible disagreement with `/usage` and every other number in the report inherits the doubt.

**Do not manufacture a finding when there isn't one.** The mature tools in this space drift into achievement badges, personality insights and "a cute buddy" — the tell that they ran out of real insight. Silence is a valid run.

---

## Open questions

1. **Does the self-continuation hook ship at all?** It is the single highest-leverage A-lever and the single most dangerous artifact. Options: (a) ship it gated on the policy patch as designed; (b) ship the *finding* only and let the user write the hook; (c) ship a report-only version that logs what it *would* have continued for two weeks before enabling. My recommendation is (c) — it produces the same evidence with none of the blast radius, and it feeds the ledger honestly.

2. **What is the base rate of "human absent because asleep"?** 420 hours over 30 days is 14 h/day of nominal blocked time. Much of that is a person living a life, not a workflow defect. hive has pmset-derived sleep intervals; subtracting them is planned but the residual (awake, at the machine, in a *different* window) is not separable. Should the skill report raw blocked hours, sleep-subtracted hours, or only the p50/p90 latency and let the total go? **This materially changes how alarming the headline reads.**

3. **Which projects are commit-producing and which are research?** Eve-online spent $82.97 with zero commits, but its output is memory markdown. Without a per-project tag, any cost-per-commit ratio is misleading. Should the skill ask once and store the tag in `projects.toml`, or infer it, or refuse the ratio entirely?

4. **Weekly, or event-triggered?** Swarmia's model is nudging on an agreement slipping rather than on a schedule. The evidence on cadence is genuinely absent — Brehaut states outright that "few studies inform the optimal intervals." Weekly is inferred from statistical-process-control reasoning about n=1 noise, not from a study. An alternative: run on-demand only, plus fire when a level assertion crosses (first `bypassPermissions` grant, a worktree passing 60 days, blocked >60 min).

5. **Does the user want a routine installed on their machine by a skill?** `install-routine.md` writes a launchd plist and bootstraps it. That is the design's whole differentiator and also the most invasive thing it does. Dry-run-and-print is the safe alternative and measurably weaker — a prediction that is never applied can never be scored.

6. **Should the ladder framing appear at all?** I found no primary source for the 5-step model. The skill's thesis (A-lever, not N-lever) stands entirely on its own and is derivable from the user's own numbers. Keeping "Step 2 → Step 3" in the header borrows authority that doesn't exist; dropping it means partially declining the frame the brief asked for. **I lean toward dropping it** and leading with the queueing reframe instead.

7. **Is `~/.claude/daemon` + `~/.claude/jobs` a usable execution substrate?** Both exist on this machine and are unused. If they're a supported scheduling surface, the first routine belongs there rather than in launchd. Unknown — needs a look before Phase 1 ships.