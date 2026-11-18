---
name: gemini
description: Gemini (via Antigravity CLI) for Large Codebase Analysis
---

# Gemini for Large Codebase Analysis

Use Google's Antigravity CLI (`agy`) to hand a large-codebase question to a Gemini model. It replaces the retired Gemini CLI, which Google no longer supports for personal accounts.

`agy` runs an agent that reads the workspace with its own tools, so it can cover whole directories without loading them into Claude's context.

## Command Shape

```bash
agy --mode plan --model gemini-4-argon-medium -p "<prompt>" </dev/null
```

- **Flags go before `-p`.** `-p` takes the next argument as its prompt, so `agy -p --mode plan "..."` fails.
- **`--mode plan`** keeps the run read-only. Always use it for analysis.
- **`</dev/null`** stops the CLI from waiting on stdin when run from the Bash tool.
- **`--model`** is optional. Run `agy models` to see what is available; pick a higher tier (for example `gemini-4-argon-high`) for harder questions.

## Pointing It at Files

Reference files and directories with `@`, relative to the current working directory:

**Single file:**
```bash
agy --mode plan -p "@src/main.py Explain this file's purpose and structure" </dev/null
```

**Multiple files:**
```bash
agy --mode plan -p "@package.json @src/index.js Analyze the dependencies used in the code" </dev/null
```

**Directories:**
```bash
agy --mode plan -p "@src/ @tests/ Analyze test coverage for the source code" </dev/null
```

**Whole project:**
```bash
agy --mode plan -p "Give me an overview of this entire project" </dev/null
```

**A directory outside the current one:**
```bash
agy --mode plan --add-dir ../shared-lib -p "How does this project use shared-lib?" </dev/null
```

## Common Use Cases

**Feature verification:**
```bash
agy --mode plan -p "@src/ @lib/ Has dark mode been implemented? Show relevant files and functions" </dev/null
```

**Pattern detection:**
```bash
agy --mode plan -p "@src/ Are there React hooks handling WebSocket connections? List with file paths" </dev/null
```

**Error handling audit:**
```bash
agy --mode plan -p "@src/ @api/ Is proper error handling implemented for all API endpoints?" </dev/null
```

**Security review:**
```bash
agy --mode plan -p "@src/ @api/ Are SQL injection protections implemented? Show input sanitization" </dev/null
```

**Architecture analysis:**
```bash
agy --mode plan -p "@src/ @lib/ Explain the overall architecture and key design patterns" </dev/null
```

## When to Use This Skill

Invoke this skill when:
- Analyzing entire codebases or large directories
- Understanding project-wide patterns or architecture
- Current context window is insufficient for the task
- Verifying if features, patterns, or security measures are implemented
- A second opinion from a non-Claude model is wanted
- User explicitly requests using Gemini for analysis

## Execution Instructions

1. Construct the `agy --mode plan -p` command with `@` references for the files/directories in scope
2. Run it with the Bash tool; allow a generous timeout (a small question takes ~30s, a whole-codebase one several minutes)
3. Capture and return the analysis
4. Summarize key findings if output is very long
5. Provide actionable insights based on the response

## Important Notes

- Paths in `@` references are relative to the current working directory
- This is read-only analysis: keep `--mode plan`, never pass `--dangerously-skip-permissions`
- Be specific in prompts for accurate results
- For machine-readable output add `--output-format json`

## Requirements

- Antigravity CLI installed: `brew install --cask antigravity-cli` (binary is `agy`)
- Logged in: run `agy` once in an interactive terminal and complete the Google sign-in
- Verify: `agy --version` and `agy models`
