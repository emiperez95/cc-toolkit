export const meta = {
  name: 'athena-pr-reviewer-workflow',
  description: 'PR review pipeline with full artifact persistence: gather → 7 Opus specialists + 2 external reviewers (Codex, Gemini) → Sonnet batched verifiers → Sonnet synthesis. Each stage writes its output to /tmp/athena-review-${PR}/ for forensics. Prompts + scripts are bundled in this skill at ~/.claude/skills/athena-pr-reviewer-workflow/.',
  whenToUse: 'Invoke when reviewing a PR via workflow-mode athena. args: { prNumber: number (required), repoPath: string (required, absolute path to PR repo checkout), jiraTicket?: string, reviewers?: string[] }. Defaults to all 9 reviewers: the 7 Claude specialists plus the external "codex" and "gemini" reviewers, which are skipped (not failed) when their CLI is unavailable.',
  phases: [
    { title: 'Gather' },
    { title: 'Review' },
    { title: 'Verify' },
    { title: 'Synthesize' },
  ],
}

// -------- args ---------------------------------------------------------------

// Defensive: accept either an object or a JSON-encoded string for args.
let a = args
if (typeof a === 'string') {
  try { a = JSON.parse(a) } catch (e) { /* leave as string; we'll fail below */ }
}
if (!a || typeof a !== 'object') a = {}

const prNumber = a.prNumber
const jiraTicket = a.jiraTicket || ''
const repoPath = a.repoPath || ''
const requestedReviewers = Array.isArray(a.reviewers) ? a.reviewers : null

if (!prNumber) {
  throw new Error(`athena-pr-reviewer-workflow: args.prNumber is required. Received args type=${typeof args}, value=${JSON.stringify(args).slice(0, 200)}`)
}
if (!repoPath) {
  throw new Error('athena-pr-reviewer-workflow: args.repoPath is required (absolute path to the local checkout of the PR repo)')
}

// -------- specialists --------------------------------------------------------

const ALL_SPECIALISTS = [
  { key: 'comment-analyzer',     promptFile: 'comment-analyzer.md' },
  { key: 'test-analyzer',        promptFile: 'test-analyzer.md' },
  { key: 'error-hunter',         promptFile: 'error-hunter.md' },
  { key: 'type-reviewer',        promptFile: 'type-reviewer.md' },
  { key: 'code-reviewer',        promptFile: 'code-reviewer.md' },
  { key: 'simplifier',           promptFile: 'simplifier.md' },
  { key: 'requirements-checker', promptFile: 'requirements-checker.md' },
  // External (non-Claude) reviewers: a thin Sonnet agent shells out to the CLI
  // via scripts/run-external-review.sh, which always leaves a review file behind
  // (a "skipped" one if the CLI is missing, logged out or times out).
  { key: 'codex',  external: true },
  { key: 'gemini', external: true },
]

const SPECIALISTS = requestedReviewers
  ? ALL_SPECIALISTS.filter(s => requestedReviewers.includes(s.key))
  : ALL_SPECIALISTS

if (SPECIALISTS.length === 0) {
  throw new Error(`No matching specialists for requested reviewers: ${JSON.stringify(requestedReviewers)}`)
}

const PROMPTS_DIR = '~/.claude/skills/athena-pr-reviewer-workflow/prompts'
const SCRIPTS_DIR = '~/.claude/skills/athena-pr-reviewer-workflow/scripts'

// -------- schemas ------------------------------------------------------------

const GATHER_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    workDir: { type: 'string' },
    contextChars: { type: 'integer', minimum: 0 },
    diffChars: { type: 'integer', minimum: 0 },
    diffLines: { type: 'integer', minimum: 0 },
    ok: { type: 'boolean' },
    notes: { type: 'string' },
  },
  required: ['workDir', 'ok'],
}

const FINDING_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    file: { type: 'string' },
    line: { type: ['integer', 'null'] },
    severity: { enum: ['Critical', 'High', 'Medium', 'Low'] },
    confidence: { type: 'integer', minimum: 0, maximum: 100 },
    issue: { type: 'string' },
    impact: { type: 'string' },
    fix: { type: 'string' },
  },
  required: ['file', 'severity', 'confidence', 'issue', 'fix'],
}

const REVIEW_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    reviewerKey: { type: 'string' },
    skipped: { type: 'boolean' },
    skipReason: { type: 'string' },
    findings: { type: 'array', items: FINDING_SCHEMA },
    notes: { type: 'string' },
  },
  required: ['reviewerKey', 'findings'],
}

const BATCH_VERDICT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    reviewerKey: { type: 'string' },
    verdicts: {
      type: 'array',
      items: {
        type: 'object',
        additionalProperties: false,
        properties: {
          findingId: { type: 'integer', minimum: 0 },
          verdict: { enum: ['VERIFIED', 'REJECTED', 'PARTIAL'] },
          reason: { type: 'string' },
        },
        required: ['findingId', 'verdict', 'reason'],
      },
    },
  },
  required: ['reviewerKey', 'verdicts'],
}

const SYNTHESIS_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    groups: {
      type: 'array',
      items: {
        type: 'object',
        additionalProperties: false,
        properties: {
          theme: { type: 'string' },
          memberFindingIds: {
            type: 'array',
            items: { type: 'integer', minimum: 0 },
          },
          mergedTitle: { type: 'string' },
        },
        required: ['theme', 'memberFindingIds', 'mergedTitle'],
      },
    },
  },
  required: ['groups'],
}

// -------- phase: gather ------------------------------------------------------

phase('Gather')

const gather = await agent(
  `You are running the context-gathering step of a PR review.

Step 1: Run this single Bash command (the cd is required — gather-context.sh uses gh/git which need to run inside the PR's repo checkout):

  cd ${repoPath} && ${SCRIPTS_DIR}/gather-context.sh ${prNumber}${jiraTicket ? ` ${jiraTicket}` : ''}

The script creates /tmp/athena-review-${prNumber}/ with context.md + diff.patch (plus other support files we don't need here).

Step 2: Verify both files exist, capture sizes, and create the subdirectories downstream agents will write to. Run this single Bash command:

  wc -c /tmp/athena-review-${prNumber}/context.md /tmp/athena-review-${prNumber}/diff.patch && \
  wc -l /tmp/athena-review-${prNumber}/diff.patch && \
  mkdir -p /tmp/athena-review-${prNumber}/reviews /tmp/athena-review-${prNumber}/verdicts

Do NOT read the file contents — downstream reviewers will Read them directly.

Step 3: Return JSON matching the schema:
  - workDir: "/tmp/athena-review-${prNumber}"
  - contextChars: byte count of context.md
  - diffChars: byte count of diff.patch
  - diffLines: line count of diff.patch
  - ok: true
  - notes: one-line summary

If the script fails or either file is missing, set ok=false and put the error in notes.

CRITICAL: Do NOT inline the file contents in your response. Just confirm sizes + that subdirs exist.`,
  { label: 'gather-context', schema: GATHER_SCHEMA, model: 'sonnet', effort: 'low' }
)

if (!gather || !gather.ok) {
  return {
    ok: false,
    error: `Context gathering failed: ${gather?.notes || 'unknown error'}`,
    prNumber,
  }
}

const workDir = gather.workDir
const contextPath = `${workDir}/context.md`
const diffPath = `${workDir}/diff.patch`
const reviewsDir = `${workDir}/reviews`
const verdictsDir = `${workDir}/verdicts`
const synthesisPath = `${workDir}/synthesis.json`
log(`Context files ready at ${workDir} (${gather.contextChars} chars context, ${gather.diffChars} chars diff, ${gather.diffLines} lines). Reviewers will Read from disk and Write findings to ${reviewsDir}/<key>.json.`)

// -------- helpers ------------------------------------------------------------

function reviewerPrompt(spec) {
  const outPath = `${reviewsDir}/${spec.key}.json`
  return `You are the "${spec.key}" Claude specialist in a multi-reviewer PR review pipeline.

Steps:
1. Read your reviewer instructions from this file: ${PROMPTS_DIR}/${spec.promptFile}
2. Read the PR context (in full) from: ${contextPath}
3. Read the annotated diff (in full) from: ${diffPath}
4. Perform the review following your prompt's guidance.
5. Use the Write tool to save your findings JSON to: ${outPath}
   - Content: a JSON document matching the structured-output schema (reviewerKey, findings[], optional skipped/skipReason/notes), pretty-printed with 2-space indentation.
6. Return the SAME JSON as your structured output. Set reviewerKey="${spec.key}".

Rules:
- Only include findings with confidence >= 50 (per your prompt's confidence guide).
- Cite file:line using the diff's line-number annotations.
- For requirements-checker: if acceptance criteria in the context are missing or only vague freeform prose, save { reviewerKey: "${spec.key}", skipped: true, skipReason: "insufficient AC quality", findings: [] } to ${outPath} and return the same.
- The Write to ${outPath} is REQUIRED (artifact persistence). The structured return is also required (workflow consumes it directly).`
}

function externalReviewerPrompt(spec) {
  const outPath = `${reviewsDir}/${spec.key}.json`
  return `You are a thin wrapper around the "${spec.key}" external reviewer CLI. Do NOT review the PR yourself.

Step 1: Run this single Bash command with the Bash tool's timeout set to 600000 ms (the script enforces its own 540s limit and always exits 0):

  ${SCRIPTS_DIR}/run-external-review.sh ${spec.key} ${workDir} ${repoPath}

Step 2: Read ${outPath} (the script always writes it).

Step 3: Return that file's JSON as your structured output, unchanged: same reviewerKey, findings, notes, and skipped/skipReason if present. Do not add, drop, reword or re-rank findings.

If the Bash call itself fails or ${outPath} does not exist afterwards, return { reviewerKey: "${spec.key}", skipped: true, skipReason: "<one line saying what happened>", findings: [] }.`
}

function verifierBatchPrompt(reviewerKey, findingsCount) {
  const inPath = `${reviewsDir}/${reviewerKey}.json`
  const outPath = `${verdictsDir}/${reviewerKey}.json`
  return `You are BATCH-verifying ALL findings from the "${reviewerKey}" reviewer against the actual diff.

Read these in order:
1. Verifier guidance: ${PROMPTS_DIR}/verifier.md
2. Annotated diff (ground truth): ${diffPath}
3. Findings to verify: ${inPath}
   - The file contains: { reviewerKey, findings: [{ file, line, severity, confidence, issue, impact, fix }, ...] }
   - Treat each findings[i] as having findingId = i (0-based array index).
   - There are ${findingsCount} findings; you must return EXACTLY ${findingsCount} verdicts.

After deciding all verdicts, use the Write tool to save the verdicts JSON to: ${outPath}
  - Content: { reviewerKey: "${reviewerKey}", verdicts: [...] }, pretty-printed with 2-space indentation.
Then return the SAME JSON as your structured output.

================================================================================
VERDICT RULES (these OVERRIDE the "default to VERIFIED" guidance in verifier.md)
================================================================================

Your job is to be a HALLUCINATION FILTER. Distinguish three cases:

VERIFIED — The cited code exists in the diff and does what the finding claims (within ±5 line tolerance). Description is accurate.

PARTIAL — The core issue IS real (you can point at code in the diff that supports it), BUT the description has factual inaccuracies: wrong identifier name, wrong line, overstated magnitude, mischaracterized scope, or includes a detail that's outdated/incorrect. The finding is worth raising; downstream will weigh it.

REJECTED — The finding is a HALLUCINATION. You cannot find code in the diff (or within ±5 lines, or in nearby context) that supports the claim. The cited file:line shows code that does NOT do what the finding describes, AND no nearby code does either. The claim describes behavior the diff does not have.

Critical:
- Do NOT use REJECTED for "this finding is true but minor / not worth raising" — that's downstream's call, leave it VERIFIED.
- Do NOT use REJECTED for "the description is overstated" — that's PARTIAL.
- DO use REJECTED when the claim has no grounding in the actual code.
- For requirements-checker findings: apply the Grounding Rule from verifier.md. If a finding has no concrete file:line and no Missing-AC reference, REJECT it.

When you cannot tell whether code supports the claim because the diff is incomplete or the cited location isn't in the diff at all, lean toward PARTIAL with reason "cannot fully verify from diff alone" — not VERIFIED, not REJECTED.

Return JSON: { reviewerKey: "${reviewerKey}", verdicts: [...] } with EXACTLY ${findingsCount} verdicts — one per finding, findingId matching its array index in ${inPath}. Do not skip findings.

In each verdict's "reason" field, be specific: cite the diff line or quote the code that grounds (or fails to ground) the finding.`
}

function synthesisPrompt(verifiedFindings) {
  const list = verifiedFindings.map((f, i) => `[Finding ${i}]
- reviewer: ${f.reviewer}
- file: ${f.file}
- line: ${f.line ?? '?'}
- severity: ${f.severity}
- confidence: ${f.confidence}
- issue: ${f.issue}
- fix: ${f.fix}`).join('\n\n')

  return `You are synthesizing the verified findings from a multi-reviewer PR review pass. Your job is TWO-FOLD:

1. GROUPING — Identify which findings describe the SAME underlying issue, even when different reviewers used different wording or different file:line citations. Cross-reviewer agreement is the strongest quality signal — surface it by putting agreeing findings in the same group.

2. THEMING — Assign each group to a theme that captures the underlying concern (e.g. "Type safety at API boundaries", "Missing tests for data-loss prevention", "Silent error handling on critical paths"). Themes should emerge from the findings; do not invent generic buckets.

Rules:
- Every Finding ID below MUST appear in exactly ONE group's memberFindingIds (do not duplicate, do not drop any).
- A group with one member is fine — solo findings exist and should still be themed.
- Prefer 2-8 themes total. Findings about loosely related concerns can share a theme.
- mergedTitle: a short (~1 sentence) title that captures the group's core issue. For solo groups this can mirror the finding's issue.
- Use the diff (below) to judge whether two findings are about the same code, not just whether their wording overlaps.
- Two findings about the same file:line that describe different issues are NOT the same group.
- Two findings on different files that describe the same logical bug (e.g. "as any cast hides type drift" in three call sites) MAY be one group — judge by whether one fix addresses all of them.

================================================================================
VERIFIED FINDINGS (${verifiedFindings.length} total)
================================================================================
${list}
================================================================================

Read the annotated diff for grounding "same issue?" judgments from: ${diffPath}

After deciding groups, use the Write tool to save the groups JSON to: ${synthesisPath}
  - Content: { groups: [...] }, pretty-printed with 2-space indentation.
Then return the SAME JSON as your structured output.

Return JSON matching the schema. Every finding ID 0..${verifiedFindings.length - 1} must appear in exactly one group's memberFindingIds.`
}

// -------- phases: review + verify (pipelined) --------------------------------

phase('Review')

// Reviewers that did not run (as opposed to ran and found nothing), with why.
const skipReasons = {}

const perReviewer = await pipeline(
  SPECIALISTS,
  spec => spec.external
    ? agent(externalReviewerPrompt(spec), {
        label: `review:${spec.key}`,
        phase: 'Review',
        schema: REVIEW_SCHEMA,
        model: 'sonnet',
        effort: 'low',
      })
    : agent(reviewerPrompt(spec), {
        label: `review:${spec.key}`,
        phase: 'Review',
        schema: REVIEW_SCHEMA,
        model: 'opus',
        effort: 'high',
      }),
  async (review, spec) => {
    if (!review) skipReasons[spec.key] = 'reviewer agent returned nothing'
    else if (review.skipped) skipReasons[spec.key] = review.skipReason || 'skipped'
    if (!review || review.skipped || !review.findings?.length) return []
    const batch = await agent(verifierBatchPrompt(spec.key, review.findings.length), {
      label: `verify-batch:${spec.key}`,
      phase: 'Verify',
      schema: BATCH_VERDICT_SCHEMA,
      model: 'sonnet',
      effort: 'medium',
    })
    if (!batch || !Array.isArray(batch.verdicts)) {
      // Verifier failed — default all to VERIFIED so we don't silently drop findings.
      log(`verify-batch:${spec.key} returned no verdicts; defaulting all to VERIFIED`)
      return review.findings.map(f => ({
        ...f,
        reviewer: spec.key,
        verdict: { verdict: 'VERIFIED', reason: 'verifier returned no verdicts (default-VERIFIED)' },
      }))
    }
    // Zip verdicts back to findings by findingId. Missing → default VERIFIED.
    const verdictById = new Map(batch.verdicts.map(v => [v.findingId, v]))
    let missing = 0
    const out = review.findings.map((f, i) => {
      const v = verdictById.get(i)
      if (!v) {
        missing++
        return { ...f, reviewer: spec.key, verdict: { verdict: 'VERIFIED', reason: 'no verdict returned for this finding (default-VERIFIED)' } }
      }
      return { ...f, reviewer: spec.key, verdict: { verdict: v.verdict, reason: v.reason } }
    })
    if (missing > 0) log(`verify-batch:${spec.key} missed ${missing}/${review.findings.length} verdicts; defaulted those to VERIFIED`)
    return out
  }
)

// pipeline returns per-item arrays; flatten and drop null/failed items
const all = perReviewer
  .filter(Boolean)
  .flat()
  .filter(Boolean)

// -------- phase: synthesize --------------------------------------------------

phase('Synthesize')

const verified = all.filter(f => f.verdict?.verdict === 'VERIFIED')
const partial  = all.filter(f => f.verdict?.verdict === 'PARTIAL')
const rejected = all.filter(f => f.verdict?.verdict === 'REJECTED')

const SEV_RANK = { Low: 0, Medium: 1, High: 2, Critical: 3 }
const SEV_FROM_RANK = ['Low', 'Medium', 'High', 'Critical']

// Synthesis pass: one Sonnet call to group verified findings across reviewers and
// assign emergent themes. Replaces the string-prefix dedup (which never matched).
let synthesisResult = null
if (verified.length > 0) {
  synthesisResult = await agent(synthesisPrompt(verified), {
    label: 'synthesize',
    phase: 'Synthesize',
    schema: SYNTHESIS_SCHEMA,
    model: 'sonnet',
    effort: 'medium',
  })
}

const groups = []
const claimedIds = new Set()

if (synthesisResult && Array.isArray(synthesisResult.groups)) {
  for (const g of synthesisResult.groups) {
    const memberIds = (g.memberFindingIds || []).filter(id => id >= 0 && id < verified.length && !claimedIds.has(id))
    if (memberIds.length === 0) continue
    memberIds.forEach(id => claimedIds.add(id))
    const members = memberIds.map(id => verified[id])
    const reviewers = Array.from(new Set(members.map(m => m.reviewer)))
    const maxConfidence = Math.max(...members.map(m => m.confidence))
    const maxSevRank = Math.max(...members.map(m => SEV_RANK[m.severity] ?? 0))
    let severity = SEV_FROM_RANK[maxSevRank]
    if (reviewers.length >= 2 && SEV_RANK[severity] < 3) {
      severity = SEV_FROM_RANK[SEV_RANK[severity] + 1]
    }
    const primary = members.reduce((best, m) => (m.confidence > best.confidence ? m : best), members[0])
    groups.push({
      theme: g.theme || 'Other',
      title: g.mergedTitle || primary.issue,
      severity,
      confidence: maxConfidence,
      reviewers,
      reviewersCount: reviewers.length,
      file: primary.file,
      line: primary.line,
      issue: primary.issue,
      impact: primary.impact || '',
      fix: primary.fix,
      memberCount: members.length,
    })
  }
}

// Any verified finding the synthesizer dropped or that we couldn't reconcile gets
// its own solo group under "Other" — guards against silent loss.
let orphanCount = 0
for (let i = 0; i < verified.length; i++) {
  if (claimedIds.has(i)) continue
  const f = verified[i]
  orphanCount++
  groups.push({
    theme: 'Other',
    title: f.issue,
    severity: f.severity,
    confidence: f.confidence,
    reviewers: [f.reviewer],
    reviewersCount: 1,
    file: f.file,
    line: f.line,
    issue: f.issue,
    impact: f.impact || '',
    fix: f.fix,
    memberCount: 1,
  })
}
if (orphanCount > 0) log(`synthesis: ${orphanCount} verified findings were not placed in any group; added as solo "Other" groups`)

// Confidence filter: drop <80 unless flagged by 2+ reviewers
const filteredGroups = groups.filter(g => g.confidence >= 80 || g.reviewersCount >= 2)

// Sort: severity desc, confidence desc, file asc
filteredGroups.sort((a, b) => {
  const s = SEV_RANK[b.severity] - SEV_RANK[a.severity]
  if (s !== 0) return s
  const c = b.confidence - a.confidence
  if (c !== 0) return c
  return (a.file || '').localeCompare(b.file || '')
})

const skippedReviewers = perReviewer
  .map((_, i) => SPECIALISTS[i])
  .filter((_, i) => {
    const raw = perReviewer[i]
    return Array.isArray(raw) && raw.length === 0
  })
  .map(s => s.key)

// Group counts for visibility
const themeCounts = {}
const multiReviewerCount = filteredGroups.filter(g => g.reviewersCount >= 2).length
for (const g of filteredGroups) themeCounts[g.theme] = (themeCounts[g.theme] || 0) + 1

const reportPath = `${workDir}/report.json`
const finalReport = {
  ok: true,
  prNumber,
  jiraTicket: jiraTicket || null,
  workDir,
  reportPath,
  reviewersRun: SPECIALISTS.map(s => s.key),
  reviewersWithNoFindings: skippedReviewers,
  reviewersSkipped: Object.entries(skipReasons).map(([key, reason]) => ({ key, reason })),
  totals: {
    rawFindings: all.length,
    verified: verified.length,
    partial: partial.length,
    rejected: rejected.length,
    groupsAfterSynthesis: groups.length,
    multiReviewerGroups: multiReviewerCount,
    finalAfterConfidenceFilter: filteredGroups.length,
  },
  themeCounts,
  findings: filteredGroups,
  partialFindings: partial.map(p => ({
    file: p.file,
    line: p.line,
    severity: p.severity,
    confidence: p.confidence,
    issue: p.issue,
    fix: p.fix,
    reviewer: p.reviewer,
    verdictReason: p.verdict?.reason,
  })),
  artifactPaths: {
    contextPath,
    diffPath,
    reviewsDir,
    verdictsDir,
    synthesisPath,
  },
  // Rejected findings are hallucinations filtered out by the verifier — intentionally
  // not surfaced to the main thread. totals.rejected is the pipeline-health signal.
}

// Persist the assembled final report to disk so external consumers (forensics,
// archival, replay) have one canonical artifact alongside the per-stage files.
await agent(
  `Use the Write tool to save the JSON below to: ${reportPath}

The content must be the exact JSON document (pretty-printed with 2-space indent). Do not add commentary, do not modify any field.

After Writing, return { saved: true, path: "${reportPath}" }.

JSON to save:
${JSON.stringify(finalReport, null, 2)}`,
  {
    label: 'save-report',
    phase: 'Synthesize',
    model: 'haiku',
    effort: 'low',
    schema: {
      type: 'object',
      additionalProperties: false,
      properties: {
        saved: { type: 'boolean' },
        path: { type: 'string' },
      },
      required: ['saved', 'path'],
    },
  }
)

return finalReport
