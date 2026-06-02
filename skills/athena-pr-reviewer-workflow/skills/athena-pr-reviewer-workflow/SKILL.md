---
name: athena-pr-reviewer-workflow
description: PR review that runs in a background workflow — keeps reviewer agents out of main-thread context, returns a synthesized themed report. USED when the user explicitly mentions "workflow review", "background review", "workflow-mode review", or asks for athena via workflow (e.g. "review PR X with workflow", "/athena-workflow"). For implicit "review PR X" without a workflow keyword, let the original athena-pr-reviewer skill handle it instead.
allowed-tools:
  - Bash
  - Read
  - Workflow
  - AskUserQuestion
  - TodoWrite
---

# Athena PR Reviewer — Workflow Edition

Background-mode PR review. The heavy lifting (7 parallel Opus specialists + 7 batched Sonnet verifiers + 1 Sonnet synthesis pass) runs inside a Workflow, so main-thread context only sees the curated final report. Reuses prompts/scripts installed by the `athena-pr-reviewer` skill.

## When to invoke

Only when the user explicitly references workflow mode. Examples:
- "workflow review PR 2923"
- "background review CSD-2591"
- "review this branch workflow-mode"
- "/athena-workflow"

If the user says just "review PR X" without a workflow keyword, do NOT invoke this skill — let the original `athena-pr-reviewer` handle it.

## Prerequisite

This skill depends on `athena-pr-reviewer` being installed (it reuses the prompts and scripts at `~/.claude/skills/athena-pr-reviewer/`). If that path doesn't exist, tell the user to install it and stop.

## Progress tracking

Initialize a short todo list:

```
TodoWrite([
  {content: "Resolve PR target", status: "in_progress", activeForm: "Resolving PR target"},
  {content: "Resolve repo path", status: "pending", activeForm: "Resolving repo path"},
  {content: "Launch workflow", status: "pending", activeForm: "Launching workflow"},
  {content: "Wait for completion", status: "pending", activeForm: "Waiting for workflow"},
  {content: "Present report", status: "pending", activeForm: "Presenting report"},
  {content: "Add main-thread opinion", status: "pending", activeForm: "Forming opinion on findings"},
])
```

Update as each step completes.

## 1. Resolve PR target + Jira ticket

Parse the user's message:

- Explicit PR number (`PR 123`, `#123`): use directly.
- Jira ticket (`PROJ-123`): `gh pr list --search "PROJ-123" --json number --jq '.[0].number'`.
- Current branch: `gh pr view --json number --jq '.number'`.
- Otherwise: extract Jira from branch with `git branch --show-current | grep -oE '[A-Z]+-[0-9]+'` and search.

If still no PR, ask the user via AskUserQuestion.

Detect the Jira ticket from the PR (only needed if the workflow can't infer it itself, but passing it is cheap and explicit):

```bash
gh pr view ${PR_NUM} --json title,headRefName --jq '.title + " " + .headRefName' | grep -oE '[A-Z]+-[0-9]+' | head -1
```

## 2. Resolve repo path

The workflow's gather agent runs `gh pr view`, `gh pr diff`, and `git blame` without `--repo`, so it must be invoked from inside the PR's repo checkout.

Detection order:

1. **Current working directory**: if `git remote get-url origin` matches the PR's repo (`gh pr view ${PR_NUM} --json url --jq '.url'` → the `owner/repo` portion), use `pwd`.
2. **Common locations**: search under `~/Projects` for a `.git` whose origin matches the PR's repo:
   ```bash
   find ~/Projects -maxdepth 5 -name .git -type d 2>/dev/null | while read g; do
     d=$(dirname "$g")
     r=$(cd "$d" && git remote get-url origin 2>/dev/null)
     if [[ "$r" == *${OWNER}/${REPO}* ]]; then echo "$d"; break; fi
   done | head -1
   ```
3. If still nothing, ask via AskUserQuestion for the absolute path.

## 3. Launch the workflow

```
Workflow({
  scriptPath: "~/.claude/skills/athena-pr-reviewer-workflow/workflows/review.js",
  args: {
    prNumber: <number>,
    jiraTicket: "<ticket>",
    repoPath: "<absolute path>"
  }
})
```

The tool returns immediately with a `runId` and task ID. Tell the user the workflow is running in background and they can watch progress in `/workflows`. Do NOT poll — wait for the task notification.

## 4. Wait for the task notification

When the notification arrives (a `<task-notification>` block), parse the result.

If `status` is `failed`, surface the error to the user and stop. Common failure: gather agent couldn't run `gh` (auth / wrong directory).

If `status` is `completed`, parse `result` as JSON. Expected shape:

```jsonc
{
  "ok": true,
  "prNumber": 2923,
  "jiraTicket": "CSD-2591",
  "workDir": "/tmp/athena-review-2923",
  "reviewersRun": ["comment-analyzer", ...],
  "reviewersWithNoFindings": [],
  "totals": {
    "rawFindings": 64,
    "verified": 59,
    "partial": 5,
    "rejected": 0,
    "groupsAfterSynthesis": 24,
    "multiReviewerGroups": 6,
    "finalAfterConfidenceFilter": 19
  },
  "themeCounts": {"<theme>": 1, ...},
  "findings": [
    {
      "theme": "...",
      "title": "...",
      "severity": "Critical|High|Medium|Low",
      "confidence": 95,
      "reviewers": ["test-analyzer", "requirements-checker"],
      "reviewersCount": 2,
      "file": "...",
      "line": 42,
      "issue": "...",
      "impact": "...",
      "fix": "...",
      "memberCount": 5
    }
  ],
  "partialFindings": [{"file","line","severity","confidence","issue","fix","reviewer","verdictReason"}]
}
```

Pull the workflow `usage` block from the notification (`<usage><agent_count><subagent_tokens><tool_uses><duration_ms>`) for the stats section.

## 5. Present the report

Group findings by `theme`. Within each theme, sort by severity then confidence (workflow already sorts globally; preserve that order when grouping). Format:

```markdown
# PR Review (workflow): #{prNumber}{jiraTicket ? ` — ${jiraTicket}` : ''}

**Pipeline:** {reviewersRun.length} reviewers → {totals.rawFindings} raw → {totals.verified} verified ({totals.partial} partial, {totals.rejected} rejected by verifier) → {totals.groupsAfterSynthesis} groups → **{totals.finalAfterConfidenceFilter} final** ({totals.multiReviewerGroups} multi-reviewer)

## Findings

### {theme 1}
- [ ] **{severity}** `{file}:{line}` — {title}
  - Reviewers: {reviewers.join(', ')} ({reviewersCount})
  - Issue: {issue}
  - Fix: {fix}

### {theme 2}
...

## Suggestions (partial findings — verifier flagged inaccuracies but core issue is real)

- `{file}:{line}` **{severity}** ({reviewer}, conf {confidence}) — {issue}
  - Verifier note: {verdictReason}
  - Suggested fix: {fix}

## Workflow stats

- Agents: {agent_count}
- Subagent tokens: {subagent_tokens}
- Tool uses: {tool_uses}
- Wall clock: {duration_ms / 1000}s
- Work dir (debug): {workDir}
```

Multi-reviewer groups (`reviewersCount >= 2`) deserve emphasis — they're the strongest quality signal in the pipeline. Surface that fact in the theme heading if applicable: `### {theme} — flagged by N reviewers`.

If `totals.verified === 0`, present a brief "no findings" summary and skip the opinion + address-findings steps.

## 5b. Your opinion (main-thread synthesis)

Before handing control to the user, add your own take. The workflow agents only saw the PR diff + context.md — you have more: the surrounding repo, prior conversation, the user's intent, what's been touched recently, what's reasonable to fix now vs. later. Use that.

After the findings table, write a section like:

```markdown
## My take

{2-4 sentences. Pick the most important angle.}

- **Worth fixing now:** {findings or themes you'd prioritize, and why — reference file:line}
- **Worth deferring or skipping:** {findings that look real but aren't worth the churn here, and why — reference file:line}
- **Partial findings I'd surface:** {any from the Suggestions section that look genuinely useful}
- **What the workflow may have missed:** {anything you notice that the reviewers couldn't see — e.g. how this PR interacts with code outside the diff, prior decisions in this repo, an in-flight refactor}
```

Be specific. "All findings look real" is not opinion — it's a non-answer. If you genuinely have no extra signal beyond the report, say so explicitly ("Nothing to add — the report covers it") and move on.

Read files from the repo when needed to ground your opinion (the workflow's `workDir` artifacts are also available for inspection: `reviews/<key>.json`, `verdicts/<key>.json`, `synthesis.json`).

## 6. Offer to address findings

After the report, ask via AskUserQuestion:

```
How would you like to address the findings?
```

Options:
- **Walk through one by one** (Recommended): present each theme's findings, decide fix/skip per item.
- **I'm done**: keep the report, no fixes.

### 6a. Walk through

Replace todos with one per theme:

```
TodoWrite([
  {content: "Theme 1 ({N} issues)", status: "in_progress", activeForm: "Addressing Theme 1"},
  {content: "Theme 2 ({N} issues)", status: "pending", activeForm: "Addressing Theme 2"},
  ...
])
```

For each theme, walk through its findings one at a time:

1. Present the finding with file:line and current code snippet (Read the file).
2. Explain the issue and your opinion.
3. Propose a fix.
4. Ask: fix or skip?
5. If fix: implement, then commit immediately. Do NOT batch changes.
6. Move to the next finding.

Once a theme's findings are all addressed (fixed or skipped), mark its todo `completed`.

**Do not accumulate uncommitted changes across findings.** Each fix is its own commit (small, isolated, easy to revert).

### 6b. Done

Stop. The report stands as-is.

## Examples

**User:** "workflow review PR 2923"
1. PR 2923, Jira CSD-2591 extracted from title
2. Repo path resolved (cwd or search)
3. Workflow launched, runId returned
4. Wait for notification (typically 3-8 min from scratch, faster on resume)
5. Themed report presented with multi-reviewer emphasis
6. Offer walk-through

**User:** "background review CSD-2591"
1. `gh pr list --search CSD-2591` → PR found
2. Repo lookup → workflow launched
3. Same flow as above

**User:** "review PR 2923" (no workflow keyword)
- Do NOT invoke this skill. Defer to `athena-pr-reviewer`.

## Notes

- The workflow's `args.prNumber` is required; `args.repoPath` is required. `args.jiraTicket` is optional but recommended.
- Resume support: if a workflow needs to be re-run after a script edit, invoke with `{scriptPath, resumeFromRunId: "<id>"}`. Completed agents return cached results instantly.
- The workflow does NOT use external LLMs (Gemini/Codex) in v1. Only the 7 Claude specialists.
