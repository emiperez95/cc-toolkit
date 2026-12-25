---
name: codex
description: Run a prompt on an OpenAI model with the Codex CLI - coding, review, analysis or writing, with a choice of model and effort
argument-hint: "[model] [effort] <prompt>"
---

# OpenAI Codex CLI Integration

Use the Codex CLI to run a prompt on an OpenAI model. It suits coding tasks, reviews, analysis and writing. Supports local execution and cloud mode with parallel experimentation.

## Basic Usage

**Local execution (immediate, in your repo):**
```bash
codex exec -m <model> -c model_reasoning_effort=<effort> "Your prompt here" </dev/null
```

- **`</dev/null`** stops the CLI from waiting on stdin when run from the Bash tool.
- **Outside a Git repository**, add `--skip-git-repo-check`.
- The shorter examples below leave out the model flags. Add them as described in the next section.

## Choosing the Model and Effort

The user can name a model, and an effort after it, at the start of the arguments or anywhere in plain words:

```
/codex astra high review this approach
/codex sol explain src/cache.ts
/codex rewrite this paragraph, use Astra
```

**1. List the current models.** Do not rely on model names from memory or from this file:

```bash
codex debug models </dev/null 2>/dev/null | jq -r '.models[] | select(.visibility=="list") | "\(.slug)\t\([.supported_reasoning_levels[].effort] | join(","))\t\(.description)"'
```

If this prints nothing, run `codex debug models` alone to see the error.

**2. Pick the model.**
- **The user named one:** use it. Match a short name to the newest listed model of that family (`astra` means the highest-numbered `gpt-*-astra`). A full ID is used as it is, even if it is not in the list.
- **The word is about the subject, not a request for a model:** it is part of the prompt, as in "explain how Astra telescopes work". So is a first word that is neither a model ID nor a listed family.
- **The user named none:** pick by task:

| Task | Model | Effort |
|---|---|---|
| Writing, hard reasoning, review | newest Astra | `high` |
| Everyday code and analysis | newest Sol | `medium` |
| Quick and simple | newest Luna | `low` |

If a family in this table is no longer listed, choose from the descriptions in the list.

**3. Set the effort.** An effort the user gives always wins. If they give none, use the table's effort for the task, also when they named the model. Always pass it, because most models default to `low`. If the model does not support that effort, use the closest one it lists and say so.

**4. Tell the user which model and effort ran.** If the CLI rejects the model, show the error and the list. Do not switch to another model without saying so.

**Allowing file edits (default sandbox is read-only):**
```bash
codex exec --sandbox workspace-write "Fix all TypeScript errors in src/"
```

## Common Use Cases

### Code Review

```bash
codex exec "Review this diff for bugs and security issues: $(git diff HEAD~1)"
```

### Implementation Tasks

```bash
codex exec "Add input validation to all API endpoints in src/api/"
```

### Refactoring

```bash
codex exec "Refactor the caching layer to use Redis instead of in-memory"
```

### Bug Fixing

```bash
codex exec --sandbox workspace-write "Fix all TypeScript errors in src/"
```

## Image/Design Input

Codex supports image input for UI/design tasks. In interactive mode:
- **Paste**: Ctrl+V to paste screenshot from clipboard
- **Drag**: Drag image file into terminal

```bash
# Start interactive mode for image tasks
codex
# Then paste/drag your image and type your prompt
```

## Cloud Execution (Parallel Experimentation)

For heavy tasks or comparing multiple approaches:

```bash
# Generate 3 different solutions in parallel cloud sandboxes
codex cloud exec --env ENV_ID --attempts 3 "Optimize database queries in src/db/"

# Browse cloud tasks interactively
codex cloud
```

**Note**: Cloud mode requires environment setup. Run `codex cloud` and press Ctrl+O to configure.

## When to Use This Command

Invoke this command when:
- Running **parallel experiments** with best-of-N (cloud mode)
- Working with **UI mockups or screenshots** for design-to-code
- Delegating a task to run **asynchronously in the cloud**
- Wanting an **OpenAI model** for a coding task, a second opinion or a piece of writing
- Need tasks to run in **isolated sandboxes**

## Execution Instructions

1. Determine the appropriate mode:
   - `codex exec` for immediate local execution
   - `codex cloud exec` for parallel/async cloud execution
2. Choose the model and effort (see above)
3. Construct the command with the user's prompt, without the model and effort words
4. Use the Bash tool to execute the command, with a generous timeout at high effort
5. Return Codex's response and name the model and effort used
6. Summarize key outputs if the response is long, except for writing: return drafts in full

## Output Handling

```bash
# Pipe output to file
codex exec "Generate release notes" | tee release-notes.md

# JSON output for scripting
codex exec --json "Analyze dependencies"
```

## Important Notes

- Codex runs inside your Git repository by default
- The prompt, and any file Codex reads, is sent to OpenAI
- `codex exec` is read-only by default; add `--sandbox workspace-write` to let it edit files in the workspace
- Cloud mode runs in isolated sandboxes - safe for risky experiments
- Image paste works in interactive mode, not in `exec`
- Results from cloud tasks persist for later review

## Requirements

- Codex CLI installed: `npm install -g @openai/codex`
- Authentication: `codex login` or set `CODEX_API_KEY`
- Verify installation: `codex --version`
