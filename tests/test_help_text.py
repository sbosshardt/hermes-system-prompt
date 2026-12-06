"""The Desktop page must show the same sentences the CLI prints."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import help_text  # noqa: E402


class HelpTextTests(unittest.TestCase):
    def test_desktop_page_matches_the_python_reference(self):
        page = (ROOT / "desktop" / "plugin.js").read_text(encoding="utf-8")
        for sentence in (
            *help_text.OPENING,
            help_text.KEEP_LINE,
            help_text.REWRITE_LINE,
            help_text.DROP_LINE,
            help_text.RESET_LINE,
            help_text.REVERT_LINE,
        ):
            self.assertIn(sentence, page)

    def test_command_list_states_what_changes_the_prompt(self):
        text = help_text.command_list()
        self.assertIn("Installing and enabling this plugin does not change the system prompt.", text)
        self.assertIn("preset use <name>", text)
        self.assertIn("revert", text)
        self.assertIn(help_text.RESET_LINE, text)
        self.assertIn(help_text.REVERT_LINE, text)


if __name__ == "__main__":
    unittest.main()
