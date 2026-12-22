#!/usr/bin/env python3
"""PreToolUse hook for Claude Code's Workflow and Agent tools.

Makes the authoring step pick a model and an effort level for every agent()
call instead of silently inheriting the session model. A denial is fed back to
the model that wrote the script, so the rubric below is the teaching channel:
the model reads it, fixes the script and tries again.

Workflow checks:
  A   deny  an agent() call has no explicit model:
  A2  deny  an agent() call has no explicit effort:
  B   deny  rubber-stamping: every agent in a large workflow is on the same
            top model (all fable or all opus)
  C   ask   a verify/judge/critic stage does not run on a top model (opus or
            fable). Not a denial: a regex cannot tell an adversarial
            refutation stage (needs a top model) from a smoke test labelled
            "verify" (sonnet is right), so a human decides.

Agent-tool calls get the same checks on the call's own input: A (model),
A2 (effort) and C (the description names a verify/judge stage and the model
is not opus or fable). B does not apply to a single call. A fork
(subagent_type "fork") is allowed without checks: it always runs on the
parent's model and ignores `model`.

The plugin registers this hook through hooks/hooks.json; nothing to wire up.

Settings, as environment variables (put them in the "env" block of
settings.json):
  WORKFLOW_TIERING_VERIFY_CHECK=off   turn check C off
  WORKFLOW_TIERING_SAME_MODEL_MIN=N     smallest workflow check B applies to
                                      (default 6)

The same settings exist as flags (--no-verify-check, --same-model-min N) for
running the script by hand.

Dry run, outside the hook:
  workflow-model-tiering.py --report path/to/script.js

Standard library only. The hook fails open: if it cannot read or understand
its input, it allows the call rather than blocking a workflow.
"""
import argparse
import collections
import json
import os
import re
import sys

TIERS = ("opus", "sonnet", "haiku", "fable")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
# Stages where cheapening the model quietly destroys the point of the pattern.
SKEPTIC = re.compile(r"verif|judge|critic|refute|skeptic|adversar", re.I)
# The models strong enough for a skeptic stage. Putting every stage of a large
# workflow on one of them is the expensive default.
TOP_MODELS = ("fable", "opus")
# A one-model script only counts as rubber-stamping once it is big enough that
# the uniformity is a real choice, not a small script that needs that model.
SAME_MODEL_MIN_AGENTS = 6
FANOUT_ADVISORY_AT = 12

RUBRIC = """
Pick one of three model + effort pairs for each stage, the smallest that does it:

  sonnet + low    fast, well-defined work: gather, tool calls, reading
                  documents, running commands, scouting, mechanical steps,
                  small edits from a concrete plan
  opus   + high   anything that needs judgment: review, verify, judge,
                  synthesize, non-trivial code
  opus   + max    one long, autonomous, multi-agent job. Not for a fan-out
                  leg or a refactor

Model and effort are one choice, so name both.

Rule of thumb: a sonnet gather feeding an opus skeptic is safe. An opus gather
feeding a cheap skeptic ships wrong facts.

(Pairs chosen from Artificial Analysis benchmark data of 21 Dec 2026. Revisit
them when new models ship.)
""".strip()


def decide(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


def allow_silently():
    """No output and exit 0: the normal permission flow carries on."""
    sys.exit(0)


def call_sites(src):
    """Yield (line_no, full_call_text) for each agent(...) call.

    Balances parens from the opening one so multi-line opts objects are
    captured whole. Quote-aware so a ')' inside a prompt string is ignored.
    """
    for m in re.finditer(r"\bagent\s*\(", src):
        i = m.end() - 1
        depth, quote, esc = 0, None, False
        while i < len(src):
            c = src[i]
            if esc:
                esc = False
            elif quote:
                if c == "\\":
                    esc = True
                elif c == quote:
                    quote = None
            elif c in "'\"`":
                quote = c
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    yield src.count("\n", 0, m.start()) + 1, src[m.start():i + 1]
                    break
            i += 1


def strip_strings(s):
    """Blank out string/template literal bodies, preserving length and newlines.

    Prompts routinely contain braces, parens and the literal text "model:", so
    every structural scan below runs on the stripped copy.
    """
    out, quote, esc = [], None, False
    for c in s:
        if esc:
            esc = False
            out.append("\n" if c == "\n" else " ")
        elif quote:
            if c == "\\":
                esc = True
                out.append(" ")
            elif c == quote:
                quote = None
                out.append(c)
            else:
                out.append("\n" if c == "\n" else " ")
        elif c in "'\"`":
            quote = c
            out.append(c)
        else:
            out.append(c)
    return "".join(out)


def opts_span(call):
    """Return (start, end) of the opts object: the last top-level {...} argument."""
    bare = strip_strings(call)
    depth, best, start = 0, None, None
    for i, c in enumerate(bare):
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
        elif c == "{":
            if depth == 1 and start is None:
                start = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 1 and start is not None:
                best, start = (start, i + 1), None
    return best


def value_end(bare, start):
    """Index where the value starting at `start` ends: the next ',' or '}' at
    the value's own nesting level, scanned over the string-stripped copy."""
    depth = 0
    for i in range(start, len(bare)):
        c = bare[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return i
            depth -= 1
        elif c == "," and depth == 0:
            return i
    return len(bare)


def opt(call, key):
    """Read an opts value from a depth-1 key, ignoring strings and nested
    objects such as an inline schema:{...}.

    A plain quoted literal comes back as its text. Any other model expression
    -- e.g. `model: batch.risky ? 'sonnet' : 'haiku'` -- comes back as
    "expr(haiku|sonnet)": the tier literals it mentions, sorted. The key
    being present at all is what proves a choice was made; a conditional
    that picks per item is better tiering than a literal, not a gap.
    """
    span = opts_span(call)
    if not span:
        return None
    bare = strip_strings(call)[span[0]:span[1]]
    raw = call[span[0]:span[1]]
    depth = 0
    for m in re.finditer(r"[{}]|\b%s\s*:\s*" % re.escape(key), bare):
        tok = m.group(0)
        if tok == "{":
            depth += 1
        elif tok == "}":
            depth -= 1
        elif depth == 1:
            end = value_end(bare, m.end())
            value = raw[m.end():end].strip()
            lit = re.fullmatch(r"['\"`]([^'\"`$]*)['\"`]", value)
            if lit:
                return lit.group(1)
            if key != "model":
                # Labels, phases and efforts: return the expression as
                # written (e.g. `edit ${batch.id}`), trimmed.
                return value[:40]
            found = sorted(set(re.findall(r"['\"`](%s)['\"`]" % "|".join(TIERS), value)))
            return "expr(%s)" % "|".join(found)
    return None


def tiers_of(model):
    """The set of tiers a model value can resolve to; empty if unknown."""
    if model in TIERS:
        return {model}
    if model and model.startswith("expr("):
        return {t for t in model[5:-1].split("|") if t}
    return set()


def efforts_of(effort):
    """The set of effort levels a value can resolve to; empty if unknown.

    Accepts a plain literal ('low') or an expression whose branches are
    literals (`batch.risky ? 'medium' : 'low'`).
    """
    if effort in EFFORTS:
        return {effort}
    if not effort:
        return set()
    return set(re.findall(r"['\"`](%s)['\"`]" % "|".join(EFFORTS), effort))


def name_of(call):
    return opt(call, "label") or opt(call, "phase") or "(unlabeled)"


def describe(line, call):
    return "  L%-5d %s" % (line, name_of(call))


def report(path):
    """Dry run: print the model and effort each stage chose.

    Applies checks A and A2 only. The heuristic checks that judge a stage by
    its label are left out, so the report shows what the author decided.
    """
    with open(os.path.expanduser(path)) as f:
        src = f.read()
    calls = list(call_sites(src))
    if not calls:
        print("  no agent() calls found")
        return 0
    width = max(len(name_of(c)) for _, c in calls)
    missing = 0
    counts = collections.Counter()
    for line, call in calls:
        model, effort = opt(call, "model"), opt(call, "effort")
        flag = ""
        if model is None:
            model, flag, missing = "INHERITED", "  <-- no explicit model:", missing + 1
        elif not tiers_of(model):
            flag = "  <-- unknown tier"
        if not efforts_of(effort):
            flag += "  <-- no explicit effort:"
            missing += 1
        counts[model] += 1
        print("  L%-5d %-*s  %-9s %-7s%s" % (
            line, width, name_of(call), model, effort or "-", flag))
    print("\n  %d agents: %s" % (
        len(calls), ", ".join("%s x%d" % (m, n) for m, n in counts.most_common())))
    if missing:
        print("  FAIL: the hook would deny this script (%d gap(s))" % missing)
    return 1 if missing else 0


def read_source(payload):
    """The workflow script the tool call is about to run, or None."""
    ti = payload.get("tool_input") or {}
    if ti.get("script"):
        return ti["script"]
    if ti.get("scriptPath"):
        try:
            with open(os.path.expanduser(ti["scriptPath"])) as f:
                return f.read()
        except OSError:
            return None
    # A saved workflow invoked by name has no source to inspect here.
    return None


def check_agent_call(payload, verify_check):
    """Checks A, A2 and C for one Agent-tool call. Always exits."""
    ti = payload.get("tool_input")
    if not isinstance(ti, dict):
        allow_silently()
    # A fork always inherits the parent's model, so there is nothing to choose.
    if ti.get("subagent_type") == "fork":
        allow_silently()

    model, effort = ti.get("model"), ti.get("effort")
    gaps = []
    if model not in TIERS:
        gaps.append("no `model`" if model in (None, "") else
                    "a `model` (%r) that is not one of %s" % (model, ", ".join(TIERS)))
    if effort not in EFFORTS:
        gaps.append("no `effort`" if effort in (None, "") else
                    "an `effort` (%r) that is not one of %s" % (effort, ", ".join(EFFORTS)))
    description = ti.get("description")
    if not isinstance(description, str):
        description = ""
    if gaps:
        decide("deny", (
            "This Agent call%s has %s.\n\n"
            "The user requires every Agent-tool call to set both `model` and "
            "`effort` explicitly, so a subagent never inherits the session "
            "model by default. The user configured this hook: it is the "
            "instruction the Agent tool's description asks for before you set "
            "`effort`. Add both parameters to the call and launch it again. "
            "Only a fork (subagent_type \"fork\") is exempt.\n\n%s"
            % (' ("%s")' % description[:60] if description else "",
               " and ".join(gaps), RUBRIC)))

    if verify_check and model not in TOP_MODELS and SKEPTIC.search(description):
        decide("ask", (
            "This Agent call looks like verification but does not run on opus or fable:"
            "\n\n  %s  -> %s\n\n"
            "If it adversarially refutes claims, run it on opus + high -- a cheap "
            "skeptic rubber-stamps the work it checks and removes the whole value "
            "of the pattern. If it is a smoke test (does the page load, did the "
            "deploy land), sonnet + low is correct and you can approve."
            % (description[:60], model)))

    allow_silently()


def env_int(name, default):
    try:
        return int(os.environ[name])
    except (KeyError, ValueError):
        return default


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--report", metavar="SCRIPT",
                        help="print the tier of each agent() call and exit")
    parser.add_argument("--no-verify-check", action="store_true",
                        help="do not ask about verify/judge stages off opus/fable")
    parser.add_argument("--same-model-min", type=int,
                        default=env_int("WORKFLOW_TIERING_SAME_MODEL_MIN", SAME_MODEL_MIN_AGENTS),
                        metavar="N", help="smallest workflow the same-model "
                        "check applies to (default %(default)s)")
    # Unknown options are ignored: argparse would exit 2, which a hook treats
    # as a blocking error, and a typo must not block every workflow.
    args, _ = parser.parse_known_args()

    verify_check = not args.no_verify_check and os.environ.get(
        "WORKFLOW_TIERING_VERIFY_CHECK", "on").lower() not in ("off", "0", "false", "no")

    if args.report:
        sys.exit(report(args.report))

    try:
        payload = json.load(sys.stdin)
    except Exception:
        allow_silently()
    if not isinstance(payload, dict):
        allow_silently()

    if payload.get("tool_name") == "Agent":
        check_agent_call(payload, verify_check)

    src = read_source(payload)
    if not src:
        allow_silently()
    calls = list(call_sites(src))
    if not calls:
        allow_silently()

    untiered, no_effort, cheap_skeptics = [], [], []
    top_counts = collections.Counter()
    for line, call in calls:
        model = opt(call, "model")
        tiers = tiers_of(model)
        effort = opt(call, "effort")
        # A literal that is not a known tier (e.g. a typo) is as good as absent.
        if model is None or (not tiers and not model.startswith("expr(")):
            untiered.append(describe(line, call))
            continue
        if not efforts_of(effort):
            no_effort.append(describe(line, call))
        if len(tiers) == 1 and tiers <= set(TOP_MODELS):
            top_counts[next(iter(tiers))] += 1
        label = "%s %s" % (opt(call, "label") or "", opt(call, "phase") or "")
        if SKEPTIC.search(label) and tiers and not tiers <= set(TOP_MODELS):
            cheap_skeptics.append("%s  -> %s" % (describe(line, call), model))

    advisory = ""
    if len(calls) > FANOUT_ADVISORY_AT:
        advisory = ("\n\nNote: %d agent() call sites. Fan-out multiplies whatever "
                    "tier you choose -- worth a sanity check that every leg earns "
                    "its place." % len(calls))

    if untiered:
        decide("deny", "%d of %d agent() calls have no explicit model:.\n\n%s\n\n%s%s" % (
            len(untiered), len(calls), "\n".join(untiered[:20]), RUBRIC, advisory))

    if no_effort:
        decide("deny", "%d of %d agent() calls have no explicit effort:.\n\n%s\n\n%s" % (
            len(no_effort), len(calls), "\n".join(no_effort[:20]), RUBRIC))

    stamped = [m for m, n in top_counts.items() if n == len(calls)]
    if len(calls) >= args.same_model_min and stamped:
        decide("deny", (
            "All %d agent() calls are set to %s. That is the same bill as "
            "inheriting it, so the tiering decision has not actually been made.\n\n"
            "Which of these stages are genuinely reasoning-bound (review, judge, "
            "verify, synthesize, write code), and which are gather, tool or "
            "mechanical work? Move the latter to sonnet + low.\n\n%s%s"
            % (len(calls), stamped[0], RUBRIC, advisory)))

    if cheap_skeptics and verify_check:
        decide("ask", (
            "These stages look like verification but do not run on opus or fable:\n\n%s\n\n"
            "If they adversarially refute claims, run them on opus + high -- a cheap "
            "skeptic rubber-stamps the gather stage and removes the whole value of "
            "the pattern. If they are smoke tests (does the page load, did the "
            "deploy land), sonnet + low is correct and you can approve."
            % "\n".join(cheap_skeptics)))

    allow_silently()


if __name__ == "__main__":
    main()
