---
name: gemini
description: Run a prompt on a Gemini model with the Antigravity CLI - large codebase analysis, second opinions, writing, or listening to audio and watching video, with a choice of model and effort
argument-hint: "[model] [effort] <prompt>"
---

# Gemini via the Antigravity CLI

Use Google's Antigravity CLI (`agy`) to hand a prompt to a Gemini model: a large-codebase question, a second opinion, a piece of writing, or an audio or video file that Claude cannot hear or watch. It replaces the retired Gemini CLI, which Google no longer supports for personal accounts.

`agy` runs an agent that reads the workspace with its own tools, so it can cover whole directories without loading them into Claude's context.

## Command Shape

```bash
agy --mode plan --model <model-id> -p "<prompt>

Answer directly in your reply. Do not create a plan, an artifact or any file." </dev/null
```

- **Flags go before `-p`.** `-p` takes the next argument as its prompt, so `agy -p --mode plan "..."` fails.
- **`--mode plan`** keeps the run read-only. Always use it.
- **End every prompt with the "Answer directly" line.** Without it, plan mode often writes an `implementation_plan.md` and asks for approval instead of answering, above all for writing tasks.
- **`</dev/null`** stops the CLI from waiting on stdin when run from the Bash tool.
- **`--model`** sets the model and the effort together. The next section says how to choose it.

The examples further down leave out `--model` and the "Answer directly" line to stay short. Add both.

## Choosing the Model and Effort

The user can name a model, and an effort after it, at the start of the arguments or anywhere in plain words:

```
/gemini carbon high rewrite this paragraph
/gemini neon @src/ overview
/gemini audit @src/api/ for missing auth checks, use Carbon
```

**1. List the current models.** Do not rely on model names from memory or from this file:

```bash
agy models </dev/null
```

The effort is the last part of the ID: `gemini-4-carbon-high` is Carbon at high effort.

**2. Pick the model.**
- **The user named one:** use it. Match a short name to the newest listed model of that family (`carbon` means the highest-numbered `gemini-*-carbon-*`). A full ID is used as it is, even if it is not in the list.
- **The word is about the subject, not a request for a model:** it is part of the prompt, as in "explain carbon emissions". So is a first word that is neither a model ID nor a listed family.
- **The user named none:** pick by task:

| Task | Model | Effort |
|---|---|---|
| Writing, hard reasoning | newest Carbon | `high` |
| Everyday code and codebase analysis | newest Neon | `medium` |
| Audio and video | newest Neon | `medium` |
| Quick and simple | newest Neon | `low` |

If a family in this table is no longer listed, choose the closest one from the list. The list can also hold non-Gemini models; use those only when the user names one.

**3. Set the effort.** An effort the user gives always wins. If they give a full ID and a different effort, use the ID with that effort. If they give none and the ID does not include one, use the table's effort for the task, also when they named the model. If the model has no ID with that effort, use the closest one listed and say so.

**4. Tell the user which model ID ran.** If the CLI rejects the model, show the error and the list. Do not switch to another model without saying so.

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

## Audio and Video

Gemini hears audio and watches video directly, sound included. Claude can do neither. Reference the file with `@`:

```bash
agy --mode plan --model <model-id> -p "@recording.mp3 <question, for example: what is said, by whom, and what other sounds are there?>

Answer directly in your reply. Do not create a plan, an artifact or any file. Do not run shell commands or transcription programs; if you cannot perceive the media directly, say so." </dev/null
```

- **Keep the last sentence.** It stops Gemini from passing off a guess as something it heard or saw.
- **Ask for timestamps**, so that a claim can be checked. To check a video frame, extract it with `ffmpeg -ss <time> -i clip.mp4 -frames:v 1 frame.png` and open it with the Read tool.
- **Time:** about 30 seconds for a short clip and 3 minutes for a 10-minute video. Set the Bash timeout to match.
- **YouTube:** Gemini cannot open the link and answers from memory instead. Download the video first, in low resolution, then reference the file:

```bash
uvx yt-dlp@latest -f "b[height<=360]/bv*[height<=360]+ba" -o "clip.%(ext)s" "<url>"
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
- An audio or video file must be heard or watched: a voice note, a recorded call, a screen recording, a generated sound
- A piece of writing should be drafted or rewritten by Gemini
- User explicitly requests using Gemini

## Execution Instructions

1. Choose the model and effort (see above)
2. Construct the `agy --mode plan --model <model-id> -p` command from the user's prompt, without the model and effort words, with `@` references for any files/directories in scope
3. Run it with the Bash tool; allow a generous timeout (a small question takes ~30s, a high-effort or whole-codebase one several minutes)
4. Return the response and name the model used
5. For analysis, summarize key findings if the output is very long and add actionable insights. For writing, return drafts in full

## Important Notes

- Paths in `@` references are relative to the current working directory
- Runs are read-only: keep `--mode plan`, never pass `--dangerously-skip-permissions`
- The prompt, and any file `agy` reads, is sent to Google
- Be specific in prompts for accurate results
- For machine-readable output add `--output-format json`

## Requirements

- Antigravity CLI installed: `brew install --cask antigravity-cli` (binary is `agy`)
- Logged in: run `agy` once in an interactive terminal and complete the Google sign-in
- Verify: `agy --version` and `agy models`
