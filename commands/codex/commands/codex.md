---
name: codex
description: Run a prompt on an OpenAI model with the Codex CLI - coding, review, analysis, writing, image generation and editing, or music and sound effects, with a choice of model and effort
argument-hint: "[model] [effort] <prompt>"
---

# OpenAI Codex CLI Integration

Use the Codex CLI to run a prompt on an OpenAI model. It suits coding tasks, reviews, analysis and writing, and it can generate images, music and sound effects. Supports local execution and cloud mode with parallel experimentation.

## Basic Usage

**Local execution (immediate, in your repo):**
```bash
codex exec --disable apps -m <model> -c model_reasoning_effort=<effort> "Your prompt here" </dev/null
```

- **`--disable apps`** turns off the connectors of the user's ChatGPT account. See the next section.
- **`</dev/null`** stops the CLI from waiting on stdin when run from the Bash tool.
- **Outside a Git repository**, add `--skip-git-repo-check`.
- The shorter examples below leave out `--disable apps` and the model flags. Add both.

## Keep the Connectors Off

`codex exec` loads the apps connected to the user's ChatGPT account. These can include tools that send Gmail, merge GitHub pull requests and delete Drive files. `--sandbox` limits shell commands only: a connector tool still runs in a read-only session, without asking.

- **Always pass `--disable apps`**, to `exec` and to `exec resume`. It matters most when Codex reads text that someone else wrote, such as a pull request or a web page. Image generation, web search and file access still work.
- **When the user asks for one connector**, allow only that one, as "Music and Sound Effects" does. Do not turn all of them on.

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
| Image, music and sound generation | newest Astra | `low` |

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

Attach image files with `-i`, for example a mockup or a screenshot:

```bash
codex exec "Build this page as a React component" -i mockup.png </dev/null
```

- **Put the prompt before `-i`.** `-i` takes several values, so in `codex exec -i mockup.png "prompt"` it takes the prompt as a file name and Codex reports that no prompt was given.
- For several images, repeat it: `-i a.png -i b.png`. The prompt can call them image 1 and image 2.
- In interactive mode (`codex`), paste a screenshot with Ctrl+V or drag a file into the terminal.

## Image Generation

Codex has a built-in image tool. It works with the ChatGPT login and needs no `OPENAI_API_KEY`. A run takes about 30-45 seconds.

### Create an image

```bash
codex exec --disable apps --sandbox workspace-write -m <model> -c model_reasoning_effort=low "Use your built-in image generation tool to create <description>. Save it as <name>.png in the current directory. Do not draw it with code." </dev/null
```

- **`--sandbox workspace-write`** lets Codex copy the image into the current directory.
- **"Do not draw it with code"** stops Codex from making the picture with SVG or a script.
- **Shape:** say it in the prompt, as in "a wide 16:9 landscape banner". The default is square, about 1254x1254. The tool picks the exact pixel size, so resize afterwards if the size matters.
- **Transparency:** ask for "a genuinely transparent background". The PNG then has a real alpha channel.
- **Reference images:** attach them with `-i` and say what each one is for, as in "image 1 is the character, image 2 is the object".

### Keep iterating on an image

Codex prints `session id: <SESSION_ID>` at the start of a run, on stderr, so do not send stderr to `/dev/null`. Resume that session to change the image it made:

```bash
codex exec resume <SESSION_ID> --disable apps -c 'sandbox_mode="workspace-write"' -m <model> -c model_reasoning_effort=low "Edit the image you just made: <change>. Keep everything else identical. Save it as <name>-v2.png; do not overwrite earlier files." </dev/null
```

- **`resume` has no `--sandbox` flag.** Set the sandbox with `-c 'sandbox_mode="workspace-write"'`.
- **`-i` works here too**, to bring a new image into the edit.
- **`resume --last`** picks the newest session started in the current directory. Use the ID when more than one session may be running there.
- **Lost the ID?** It is the folder name under `~/.codex/generated_images/`, which also keeps the original of every image.

To change an image that did not come from a Codex session, start a new one and attach the file:

```bash
codex exec --disable apps --sandbox workspace-write -m <model> -c model_reasoning_effort=low "Edit the attached image with your built-in image generation tool: <change>. Keep everything else identical. Save it as <name>-v2.png; do not overwrite the original. Do not draw it with code." -i <name>.png </dev/null
```

**Every edit redraws the whole image.** Pose and layout hold well, but colors shift a little each time, and the shifts can add up. Save each version under a new name. If the image drifts, go back to an earlier version and ask for all the changes in one edit.

## Music and Sound Effects

Codex can generate instrumental music, sound effects and ambience through the Sound connector of the ChatGPT account. This run allows that connector and no other:

```bash
RUN=$(mktemp)
codex exec --json -c apps._default.enabled=false -c apps.connector_openai_audiogen.enabled=true -m <model> -c model_reasoning_effort=low "Use your sound generation tool to make <description, mood, instruments>, <N> seconds long. Do not synthesize it with code. Do not download the file or print its link; confirm when it is ready." </dev/null >"$RUN"
jq -r 'select(.type=="item.completed" and ((.item.tool // "") | startswith("sound."))) | .item.result.content[]? | select(.mimeType=="audio/wav") | ._meta["openai/downloadUrl"] // empty | "url = \"\(.)\""' "$RUN" | tail -1 | curl -sSf -K - -o <name>.wav && rm "$RUN"
```

- **The second command does the download**, because Codex's sandbox has no network access. The link is signed and expires, so keep it in the pipe: never print it.
- **If no file arrives**, read the last `agent_message` in `$RUN` for the reason.
- One clip can last up to 180 seconds. The result is a stereo WAV.
- The clip also stays in the user's ChatGPT account.
- Claude cannot hear the result. To check it, ask Gemini to describe the file (see the `gemini` command).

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
- **Generating or editing an image**: an illustration, a photo-style picture, a banner, a transparent cutout
- **Generating music or a sound effect**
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
7. After an image run, open the file with the Read tool and check it against the request. Then give the user the full file path and the session ID, so that they can ask for changes. After a sound run, give the full file path

## Output Handling

```bash
# Pipe output to file
codex exec "Generate release notes" | tee release-notes.md

# JSON output for scripting
codex exec --json "Analyze dependencies"
```

## Important Notes

- Codex runs inside your Git repository by default
- The prompt, any file Codex reads and any image you attach are sent to OpenAI
- `codex exec` is read-only by default, but that does not cover connectors (see "Keep the Connectors Off"); add `--sandbox workspace-write` to let it edit files in the workspace
- Cloud mode runs in isolated sandboxes - safe for risky experiments
- Pasting an image works only in interactive mode; with `exec`, attach files with `-i`
- Results from cloud tasks persist for later review

## Requirements

- Codex CLI installed: `npm install -g @openai/codex`
- Authentication: `codex login` or set `CODEX_API_KEY`
- Verify installation: `codex --version`
