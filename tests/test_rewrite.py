"""Rewriter tests. They do not import Hermes."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import model  # noqa: E402
import rewrite  # noqa: E402


def _fence(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"```text\n(.*)\n```\s*$", text, re.DOTALL)
    if match is None:
        raise AssertionError("no fenced prompt in %s" % path)
    return match.group(1) + "\n"


def _decision_maker():
    return model.validate_preset(model.load_template("decision-maker"))


class SampleTests(unittest.TestCase):
    def test_after_is_the_rewriter_output(self):
        before = _fence(ROOT / "examples" / "before.md")
        after = _fence(ROOT / "examples" / "after.md")
        produced = rewrite.apply_text(before, _decision_maker(), append_policy=True, touched=[])
        self.assertEqual(produced, after)

    def test_decision_maker_edits_are_surgical(self):
        before = _fence(ROOT / "examples" / "before.md")
        after = rewrite.apply_text(before, _decision_maker(), append_policy=True, touched=[])
        self.assertNotIn("you MUST load it", after)
        self.assertNotIn("confirm scope before executing", after)
        self.assertIn("Do not add a confirmation gate.", after)
        self.assertIn("Do not open a verification loop nobody asked for.", after)
        self.assertIn("Do a prerequisite only when it changes the action you are about to take.", after)
        self.assertIn("Decide with the information you have", after)
        self.assertIn("You are the decision-maker for the user's high-level goals.", after)
        self.assertIn("<!-- hermes-system-prompt -->", after)
        self.assertIn("# Finishing the job", after)
        self.assertIn("# Tool-use enforcement", after)
        self.assertIn("# Parallel tool calls", after)
        self.assertIn("<mandatory_tool_use>", after)
        self.assertIn("<act_dont_ask>", after)
        self.assertIn("<literal_preservation>", after)
        self.assertIn("<external_state_verification>", after)
        self.assertIn("hermes-agent:", after)
        self.assertIn("github:", after)
        self.assertIn("User home directory: /home/me", after)
        self.assertIn("Current working directory: /home/me", after)
        self.assertIn("[OUT-OF-BAND USER MESSAGE", after)

    def test_second_pass_is_identical(self):
        before = _fence(ROOT / "examples" / "before.md")
        preset = _decision_maker()
        once = rewrite.apply_text(before, preset, append_policy=True, touched=[])
        twice = rewrite.apply_text(once, preset, append_policy=True, touched=[])
        self.assertEqual(once, twice)

    def test_strip_drops_named_blocks_and_appends_nothing(self):
        before = _fence(ROOT / "examples" / "before.md")
        preset = model.validate_preset(model.load_template("strip"))
        after = rewrite.apply_text(before, preset, append_policy=True, touched=[])
        self.assertNotIn("# Finishing the job", after)
        self.assertNotIn("# Tool-use enforcement", after)
        self.assertNotIn("# Execution discipline", after)
        self.assertNotIn("For help with Hermes Agent itself", after)
        self.assertIn("# Parallel tool calls", after)
        self.assertIn("you MUST load it", after)
        self.assertNotIn("<!-- hermes-system-prompt -->", after)
        self.assertIn("hermes-agent:", after)


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.preset = _decision_maker()
        self.system = "# Finishing the job\nDo not fabricate.\n\n# Execution discipline\n<verification>\n- Safety: confirm scope before executing.\n</verification>\n"

    def test_chat_messages_and_text_parts(self):
        request = {
            "messages": [
                {
                    "role": "system",
                    "content": [
                        {"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}},
                    ],
                },
                {"role": "user", "content": "hello"},
            ]
        }
        updated, _stats = rewrite.apply_request(request, self.preset)
        part = updated["messages"][0]["content"][0]
        self.assertEqual(part["cache_control"], {"type": "ephemeral"})
        self.assertIn("decision-maker", part["text"])
        self.assertEqual(updated["messages"][1]["content"], "hello")
        self.assertEqual(request["messages"][0]["content"][0]["text"], self.system)

    def test_user_text_that_quotes_a_heading_is_not_rewritten(self):
        quoted = "# Finishing the job\nconfirm scope before executing\n## Skills\nyou MUST load it\n"
        request = {
            "messages": [
                {"role": "system", "content": "You are Hermes."},
                {"role": "user", "content": quoted},
                {"role": "assistant", "content": quoted},
            ]
        }
        updated, _stats = rewrite.apply_request(request, self.preset)
        self.assertEqual(updated["messages"][1]["content"], quoted)
        self.assertEqual(updated["messages"][2]["content"], quoted)
        self.assertNotIn("<!-- hermes-system-prompt -->", updated["messages"][1]["content"])

    def test_anthropic_system_string_and_blocks(self):
        string_request = {"system": self.system, "messages": [{"role": "user", "content": "go"}]}
        updated, _stats = rewrite.apply_request(string_request, self.preset)
        self.assertIn("Do not add a confirmation gate.", updated["system"])
        blocks = {"system": [{"type": "text", "text": self.system}], "messages": []}
        updated_blocks, _stats = rewrite.apply_request(blocks, self.preset)
        self.assertIn("decision-maker", updated_blocks["system"][0]["text"])

    def test_responses_instructions_and_developer_input(self):
        request = {
            "instructions": self.system,
            "input": [
                {"role": "developer", "content": [{"type": "input_text", "text": self.system}]},
                {"role": "user", "content": [{"type": "input_text", "text": "# Execution discipline\nleave me"}]},
            ],
        }
        updated, _stats = rewrite.apply_request(request, self.preset)
        self.assertNotIn("<!-- hermes-system-prompt -->", updated["instructions"])
        self.assertIn("Do not add a confirmation gate.", updated["instructions"])
        developer = updated["input"][0]["content"][0]["text"]
        self.assertIn("<!-- hermes-system-prompt -->", developer)
        self.assertEqual(updated["input"][1]["content"][0]["text"], "# Execution discipline\nleave me")
        again, _stats = rewrite.apply_request(updated, self.preset)
        self.assertIsNone(again)

    def test_exact_edit_and_drop_heading(self):
        preset = {
            "template": "",
            "policy": "",
            "sections": {},
            "edits": [
                {"find": "ALPHA", "replace": "BETA"},
                {"drop_heading": "# Extra"},
            ],
        }
        text = "Keep ALPHA.\n\n# Extra\nGone.\n\n# Stay\nHere.\n"
        produced = rewrite.apply_text(text, preset, append_policy=False, touched=[])
        self.assertIn("BETA", produced)
        self.assertNotIn("# Extra", produced)
        self.assertIn("# Stay", produced)


if __name__ == "__main__":
    unittest.main()
