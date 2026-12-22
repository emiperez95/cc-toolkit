#!/usr/bin/env python3
"""Decision tests for the workflow-model-tiering hook.

Each test pipes a PreToolUse payload to the script, as Claude Code does, and
checks the decision. Standard library only:

    python3 -B hooks/workflow-model-tiering/tests/test_hook.py
"""
import json
import os
import subprocess
import sys
import unittest

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "..", "hooks", "workflow-model-tiering.py")
GATHER = "agent('p', {label:'gather', model:'sonnet', effort:'low'});"


def run(stdin, env=None):
    """Return (decision, reason). decision is None when the hook is silent."""
    e = {k: v for k, v in os.environ.items() if not k.startswith("WORKFLOW_TIERING_")}
    e.update(env or {})
    p = subprocess.run([sys.executable, "-B", HOOK], input=stdin,
                       capture_output=True, text=True, env=e)
    assert p.returncode == 0, "exit %d: %s" % (p.returncode, p.stderr)
    assert p.stderr == "", p.stderr
    if not p.stdout.strip():
        return None, ""
    out = json.loads(p.stdout)["hookSpecificOutput"]
    return out["permissionDecision"], out["permissionDecisionReason"]


def agent(**tool_input):
    return json.dumps({"tool_name": "Agent", "tool_input": tool_input})


def workflow(script):
    return json.dumps({"tool_name": "Workflow", "tool_input": {"script": script}})


class AgentCalls(unittest.TestCase):
    def test_no_model_no_effort_is_denied_once_for_both(self):
        d, r = run(agent(description="scout pricing", prompt="x"))
        self.assertEqual(d, "deny")
        self.assertIn("no `model` and no `effort`", r)
        self.assertIn("The user requires", r)
        self.assertIn("sonnet + low", r)

    def test_no_effort_is_denied(self):
        d, r = run(agent(description="scout", prompt="x", model="sonnet"))
        self.assertEqual(d, "deny")
        self.assertIn("no `effort`", r)
        self.assertNotIn("no `model`", r)

    def test_unknown_model_is_denied(self):
        d, r = run(agent(description="scout", prompt="x", model="gpt", effort="high"))
        self.assertEqual(d, "deny")
        self.assertIn("'gpt'", r)

    def test_unknown_effort_is_denied(self):
        d, r = run(agent(description="scout", prompt="x", model="sonnet", effort="huge"))
        self.assertEqual(d, "deny")
        self.assertIn("an `effort` ('huge')", r)

    def test_non_string_values_are_denied_not_crashed(self):
        d, _ = run(agent(description=5, prompt="x", model=["a"], effort={"b": 1}))
        self.assertEqual(d, "deny")

    def test_every_tier_and_effort_is_allowed(self):
        for model in ("haiku", "sonnet", "opus", "fable"):
            for effort in ("low", "medium", "high", "xhigh", "max"):
                self.assertEqual(run(agent(description="research", prompt="x",
                                           model=model, effort=effort))[0], None)

    def test_verify_off_a_top_model_asks(self):
        for model in ("sonnet", "haiku"):
            d, r = run(agent(description="Verify claims", prompt="x",
                             model=model, effort="high"))
            self.assertEqual(d, "ask")
            self.assertIn("-> %s" % model, r)

    def test_verify_on_a_top_model_is_allowed(self):
        for model, effort in (("opus", "high"), ("fable", "low")):
            self.assertEqual(run(agent(description="verify claims", prompt="x",
                                       model=model, effort=effort))[0], None)

    def test_verify_check_off_switches(self):
        payload = agent(description="verify claims", prompt="x",
                        model="sonnet", effort="high")
        self.assertEqual(run(payload, {"WORKFLOW_TIERING_VERIFY_CHECK": "off"})[0], None)
        p = subprocess.run([sys.executable, "-B", HOOK, "--no-verify-check"],
                           input=payload, capture_output=True, text=True)
        self.assertEqual((p.returncode, p.stdout), (0, ""))

    def test_missing_model_is_denied_before_the_verify_question(self):
        self.assertEqual(run(agent(description="verify claims", prompt="x"))[0], "deny")

    def test_prompt_text_is_not_judged(self):
        self.assertEqual(run(agent(description="scout", prompt="verify and judge",
                                   model="sonnet", effort="high"))[0], None)

    def test_fork_is_exempt_from_every_check(self):
        self.assertEqual(run(agent(description="side quest", prompt="x",
                                   subagent_type="fork"))[0], None)
        self.assertEqual(run(agent(description="verify claims", prompt="x",
                                   subagent_type="fork", model="bogus"))[0], None)

    def test_only_the_literal_fork_is_exempt(self):
        for st in ("Fork", "forked", "general-purpose", None, 3):
            self.assertEqual(run(agent(description="x", prompt="x",
                                       subagent_type=st))[0], "deny", st)

    def test_tool_input_that_is_not_an_object_is_allowed(self):
        for ti in ('"zzz"', "null", "[]", "3"):
            self.assertEqual(run('{"tool_name":"Agent","tool_input":%s}' % ti)[0], None)

    def test_script_field_on_an_agent_call_is_not_read_as_a_workflow(self):
        self.assertEqual(run(agent(description="x", prompt="x", model="sonnet",
                                   effort="high", script="agent('p', {})"))[0], None)


class WorkflowCalls(unittest.TestCase):
    def test_no_model_is_denied(self):
        d, r = run(workflow("agent('p', {label:'gather'})"))
        self.assertEqual(d, "deny")
        self.assertIn("1 of 1 agent() calls have no explicit model:", r)

    def test_no_effort_is_denied(self):
        d, r = run(workflow("agent('p', {label:'gather', model:'sonnet'})"))
        self.assertEqual(d, "deny")
        self.assertIn("no explicit effort:", r)

    def test_six_agents_on_one_top_model_is_denied(self):
        for model in ("opus", "fable"):
            script = "\n".join("agent('p', {label:'s%d', model:'%s', effort:'high'})" % (i, model)
                               for i in range(6))
            d, r = run(workflow(script))
            self.assertEqual(d, "deny")
            self.assertIn("All 6 agent() calls are set to %s" % model, r)
            self.assertEqual(run(workflow(script), {"WORKFLOW_TIERING_SAME_MODEL_MIN": "7"})[0], None)

    def test_six_agents_on_sonnet_is_allowed(self):
        script = "\n".join("agent('p', {label:'s%d', model:'sonnet', effort:'low'})" % i
                           for i in range(6))
        self.assertEqual(run(workflow(script))[0], None)

    def test_verify_on_sonnet_asks(self):
        script = GATHER + "agent('p', {label:'verify', model:'sonnet', effort:'high'})"
        self.assertEqual(run(workflow(script))[0], "ask")
        self.assertEqual(run(workflow(script), {"WORKFLOW_TIERING_VERIFY_CHECK": "off"})[0], None)

    def test_good_script_is_allowed(self):
        self.assertEqual(run(workflow(
            GATHER + "agent('p', {label:'verify', model:'opus', effort:'high'});"
            "agent('p', {label:'save', model:'sonnet', effort:'low'})"))[0], None)

    def test_verify_that_can_drop_to_sonnet_asks(self):
        verify = "agent('p', {label:'verify', model: x ? 'opus' : '%s', effort:'high'})"
        self.assertEqual(run(workflow(GATHER + verify % "sonnet"))[0], "ask")
        self.assertEqual(run(workflow(GATHER + verify % "fable"))[0], None)

    def test_payload_without_tool_name_is_read_as_a_workflow(self):
        self.assertEqual(run(json.dumps(
            {"tool_input": {"script": "agent('p', {label:'gather'})"}}))[0], "deny")


class BadInput(unittest.TestCase):
    def test_unreadable_input_is_allowed(self):
        for stdin in ("", "not json {{{", "[1,2]", '"x"', "null", "42", "{}",
                      '{"tool_name":"Task","tool_input":{"description":"x"}}'):
            self.assertEqual(run(stdin)[0], None, stdin)


if __name__ == "__main__":
    unittest.main()
