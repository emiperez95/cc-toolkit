# CC Toolkit

Claude Code plugins for workflow automation with Jira, GitHub, Notion, and Google Drive.

## Installation

Install all plugins from the marketplace:
```bash
/plugin marketplace add emiperez95/cc-toolkit
```

Or install individual plugins:
```bash
/plugin marketplace add emiperez95/cc-toolkit:atlas-jira-analyst
/plugin marketplace add emiperez95/cc-toolkit:athena-pr-reviewer-workflow
```

## Available Plugins

### Agents

| Name | Description |
|------|-------------|
| **atlas-jira-analyst** | Fetches Jira issue information including tickets, epics, acceptance criteria, and comments |
| **apollo-jira-scribe** | Creates and updates Jira tickets including status transitions and sprint assignments |
| **clio-docs-oracle** | Reads Google Drive files (Docs, Sheets, PDFs) and converts them to readable formats |
| **heimdall-pr-guardian** | Monitors PR status including comments, CI/CD checks, approvals, and merge blockers |
| **hermes-pr-courier** | Collects PR content including metadata, file changes, and commit history |
| **minerva-notion-oracle** | Searches and retrieves content from Notion workspaces |

### Commands

| Name | Description |
|------|-------------|
| **gemini** | Large codebase analysis, audio and video understanding with Gemini via the Antigravity CLI (`agy`) |
| **codex** | OpenAI Codex CLI with local and cloud execution modes, plus image, music and sound generation |
| **memory-compact** | Compact and reorganize Claude Code auto-memory files |

### Skills

| Name | Description |
|------|-------------|
| **athena-pr-reviewer-workflow** | PR reviewer that runs in a background workflow — 7 Claude specialists + Codex and Gemini external reviewers + verifiers + synthesis, returning a themed verified-findings report |
| **harvest-timesheet** | Automate Harvest timesheet filling from Google Calendar meetings |
| **paper-hunt** | Academic literature research assistant — finds papers, verifies they exist before they enter your bibliography, and searches your own library with local embeddings (no API keys, no external service) |
| **informe-tutor** | Writing tutor for an InCo (FIng, UdelaR) engineering thesis — diagnoses drafts, budgets pages against 12 measured theses, critiques and scaffolds per paragraph, but never writes report prose |

**Informe Tutor Features:**
- Never writes report prose — that authorship line is the skill's design constraint, not a setting
- Page budget measured from 12 verified InCo theses; every figure carries its support level
- The official InCo guide reproduced clause by clause (G1–G13) as the single normative authority
- 29 tutoring techniques, 8 session protocols, 24 mechanical diagnostics, 18 red lines
- Deterministic thesis-PDF profiler, plus a fetcher that re-downloads the corpus from Colibrí
- Errata file recording the verification status of every cited figure, including the ones that were wrong

**Harvest Timesheet Features:**
- Auto-discovers Harvest rows from previous month on first run
- Reads Google Calendar meetings via Chrome DevTools MCP
- Categorizes meetings into Harvest rows with growing memory
- Fills Harvest weekly grid with calculated hours
- Free-form config supports multi-project setups
- Config stored at `~/.claude/harvest-timesheet.local.md`

**Athena Features:**
- 7 specialized Claude reviewers on Opus at high effort (comments, tests, errors, types, general, simplifier, requirements-checker)
- 2 external reviewers for a second-model opinion: Codex (Codex CLI) and Gemini (Antigravity CLI); skipped, not failed, when a CLI is unavailable
- Runs entirely inside a background Workflow — reviewer agents stay out of main-thread context
- Batched verifiers act as a hallucination filter (VERIFIED / PARTIAL / REJECTED)
- Synthesis pass groups findings across reviewers into emergent themes; cross-reviewer agreement boosts severity
- Annotated diff with explicit line numbers for accurate references
- Full artifact persistence under `/tmp/athena-review-<PR>/` for forensics
- Self-contained: bundles its own reviewer prompts and context-gathering scripts

### Hooks

| Name | Description |
|------|-------------|
| **workflow-model-tiering** | Makes every `agent()` call in a Workflow script, and every Agent-tool call (except a fork), name its model and effort. Installing the plugin registers the hook; it also ships a skill with the tiering rubric |

## Requirements

- **GitHub CLI** (`gh`): Required for PR-related agents
- **Atlassian CLI** (`acli`): Required for Jira agents
- **rclone**: Required for Google Drive agent (clio-docs-oracle)
- **Notion MCP**: Required for Notion agent (minerva-notion-oracle)
- **Chrome DevTools MCP**: Required for harvest-timesheet (bundled with plugin)

## License

MIT
