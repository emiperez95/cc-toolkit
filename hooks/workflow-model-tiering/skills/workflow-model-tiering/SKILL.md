---
name: workflow-model-tiering
description: Picks a model and an effort level for every agent() call in a Claude Code Workflow script and for every Agent-tool call, so subagents do not all run on the session's most expensive model. Use when writing, reviewing or debugging the cost of a Workflow script, before launching subagents with the Agent tool, or when the user asks which model a subagent should run on. The plugin's hook rejects a workflow agent or an Agent-tool call that has no explicit model or effort.
---

# Workflow model tiering

**Every `agent()` call and every Agent-tool call names its model and its effort. Pick the smallest that reliably does the stage.**

A Workflow script fans work out to subagents. An `agent()` call with no `model:` inherits the session model, so a ten-agent workflow started from an Opus session runs ten Opus agents, including the ones that only list files or fill in a schema. Nothing in the script shows that this happened. Writing the tier on every call turns it into a decision someone made.

The Agent tool has the same gap. A subagent launched with no `model` runs on the session model, so thirteen research subagents started from a Fable session are thirteen Fable agents. The same rubric applies: set `model` and `effort` on the call.

## The rubric

Four pairs cover almost every stage. Model and effort are one choice, so the rubric names both.

| Model · effort | Use it for |
|---|---|
| `haiku` · `low` | Mechanical steps: rename, format, move files, save a report |
| `sonnet` · `high` | Gather, tool calls, reading documents, running commands, web research and scouting subagents |
| `fable` · `low` | Review, judge, verify, synthesize, write code |
| `fable` · `high` | The hardest stage only |

Three rules decide the hard cases:

- **A model name is not a quality level.** A big model at low effort can score below a smaller one at high effort: on the benchmark data behind this table, Opus at low sits below Sonnet at high. That is why a stage with a model and no effort is not a finished decision.
- **Never cheapen the skeptic.** A Sonnet gather stage feeding a Fable verifier is safe, because the verifier catches the mistakes. A Fable gather stage feeding a cheap verifier ships wrong facts, because the verifier agrees with whatever it is shown.
- **One model everywhere is not a choice.** If every stage is on Fable, the script costs the same as one with no tiers at all. Ask of each stage whether it is reasoning-bound or whether it is gather, tool or mechanical work.

The pairs come from Artificial Analysis benchmark data of 12 Nov 2026 (score, cost and time per task for every Claude model at every effort). Each pair is on the curve of best score for its cost in the kind of work listed. Other pairs are allowed; these are the defaults. Revisit the table when new models ship.

A stage whose difficulty varies per item can pick per item. That is better tiering than a literal, not a way around it:

```js
agent(prompt, { label: `edit ${batch.id}`, model: batch.risky ? 'sonnet' : 'haiku', effort: batch.risky ? 'high' : 'low' })
```

## Example

A research workflow with three stages:

```js
const facts = await agent(gatherPrompt, { label: 'gather', model: 'sonnet', effort: 'high', schema: FACTS })
const verdicts = await agent(refutePrompt(facts), { label: 'verify', model: 'fable', effort: 'low', schema: VERDICTS })
await agent(savePrompt(verdicts), { label: 'save-report', model: 'haiku', effort: 'low' })
```

The gather stage is tool work, so it runs on Sonnet at high effort. The verify stage is where wrong facts get caught, so it gets Fable. Saving the report is mechanical.

Prompts that should bring this skill in:

- "Write a workflow that audits every package in this monorepo."
- "Why did that workflow cost so much? Which stages could be cheaper?"
- "Which model should the verify stage run on?"

## The hook

This plugin registers a `PreToolUse` hook on the Workflow tool and the Agent tool. Installing the plugin is the whole setup: there is nothing to add to `settings.json`. For a workflow, the hook reads the script that is about to launch, finds every `agent(...)` call and checks its options.

| Check | Decision | When |
|---|---|---|
| A | deny | a call has no `model:`, or a value that is not a known tier |
| A2 | deny | a call has no `effort:` |
| B | deny | the workflow has 6 or more agents and all of them are on Fable, or all on Opus |
| C | ask | a stage labelled verify, judge, critic, refute, skeptic or adversarial does not run on Fable |

A denial goes back to the model that wrote the script, with the rubric attached. The model fixes the script and launches again, so in practice a denial costs one retry and no human attention. Check C asks the user instead of denying, because a label cannot show whether "verify" means an adversarial refutation (needs Fable) or a smoke test (Sonnet is right).

### Agent-tool calls

The hook holds a plain Agent-tool call to the same rules, read from the call's own parameters:

| Check | Decision | When |
|---|---|---|
| A | deny | `model` is missing or is not `haiku`, `sonnet`, `opus` or `fable` |
| A2 | deny | `effort` is missing or is not `low`, `medium`, `high`, `xhigh` or `max` |
| C | ask | the `description` says verify, judge, critic, refute, skeptic or adversarial and the model is not Fable |

Check B does not apply, because it is a single call. A fork (`subagent_type: "fork"`) is exempt from every check: it always runs on the parent's model and ignores `model`.

The Agent tool's own description tells the model to set `effort` only when the user or their instructions ask for it. Installing this hook is that request, and the denial says so.

Adding this line to `CLAUDE.md` saves that first denied launch:

```markdown
- **Workflow scripts and Agent-tool calls:** every `agent()` call and every Agent-tool call (except a fork) sets explicit `model:` + `effort:` as a pair, the smallest that does the stage: haiku + low mechanical, sonnet + high gather/tools/documents, fable + low review/judge/verify/synthesize/code, fable + high hardest stage only.
```

### Settings

Set these as environment variables, for example in the `env` block of `settings.json`:

| Variable | Effect |
|---|---|
| `WORKFLOW_TIERING_VERIFY_CHECK=off` | Turns check C off, for workflows and Agent-tool calls. Use it if your workflows run Sonnet verifiers on purpose and the prompt has become noise |
| `WORKFLOW_TIERING_SAME_MODEL_MIN=N` | Changes the size at which check B applies. The default is 6 |

### Dry run

To see what a script chose without launching it:

```console
$ python3 "${CLAUDE_PLUGIN_ROOT}/hooks/workflow-model-tiering.py" --report path/to/workflow.js
  L412   gather            sonnet    high
  L466   `review:${key}`   fable     low
  L503   `verify:${key}`   fable     low
  L548   synthesize        fable     low
  L570   save-report       haiku     low

  5 agents: fable x3, sonnet x1, haiku x1
```

It exits 1 and marks the line if a call would be denied.

### What it does not catch

- A model given as a bare variable (`model: tier`) passes. The hook checks that a choice was written down, and it cannot evaluate the variable.
- A saved workflow started by name has no script in the tool call, so it is not inspected. Run `--report` on its file instead.
- The hook reads the script as text. An `agent()` call built in an unusual way, such as through a wrapper function with another name, is not seen.
- An Agent-tool call is judged by its `description` only. The hook does not read the prompt, so a verifier described as "check the docs" is not asked about.
- If the hook cannot read its input it allows the call. It is a guard against forgetting, not a security control.

The hook writes no files and makes no network calls.
