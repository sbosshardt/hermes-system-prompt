"""Preset documents are data. These tests do not import Hermes."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import model  # noqa: E402
import yaml  # noqa: E402


class PresetTests(unittest.TestCase):
    def test_seed_does_not_select_a_preset(self):
        settings = model.empty_settings()
        self.assertTrue(model.seed(settings))
        self.assertEqual(settings["active"], "")
        self.assertIn("decision-maker", settings["presets"])
        self.assertFalse(model.seed(settings))

    def test_use_create_rename_delete(self):
        settings = model.empty_settings()
        model.seed(settings)
        model.use(settings, "decision-maker")
        self.assertEqual(settings["active"], "decision-maker")
        model.create(settings, "my-preset", "strip")
        self.assertEqual(settings["active"], "my-preset")
        self.assertEqual(settings["presets"]["my-preset"]["template"], "strip")
        model.rename(settings, "my-preset", "chief-policy")
        self.assertEqual(settings["active"], "chief-policy")
        self.assertNotIn("my-preset", settings["presets"])
        model.delete(settings, "chief-policy")
        self.assertEqual(settings["active"], "")
        self.assertTrue(settings["seeded"])
        self.assertIn("decision-maker", settings["presets"])

    def test_reset_restores_template_and_keeps_the_selection(self):
        settings = model.empty_settings()
        model.seed(settings)
        model.use(settings, "decision-maker")
        settings["presets"]["decision-maker"]["policy"] = "changed"
        model.reset(settings, "decision-maker")
        self.assertEqual(settings["active"], "decision-maker")
        self.assertIn("decision-maker for the user's high-level goals", settings["presets"]["decision-maker"]["policy"])
        model.create(settings, "blank-one", None)
        settings["active"] = "blank-one"
        with self.assertRaises(model.PresetError):
            model.reset(settings, "blank-one")

    def test_restore_refuses_an_existing_name_and_does_not_select(self):
        settings = model.empty_settings()
        model.seed(settings)
        model.use(settings, "decision-maker")
        model.delete(settings, "decision-maker")
        self.assertEqual(settings["active"], "")
        model.restore(settings, "decision-maker")
        self.assertEqual(settings["active"], "")
        self.assertIn("decision-maker", settings["presets"])
        with self.assertRaises(model.PresetError):
            model.restore(settings, "decision-maker")

    def test_revert_replaces_the_settings_block(self):
        settings = model.empty_settings()
        model.seed(settings)
        model.create(settings, "custom", None)
        settings["diagnostics"] = False
        model.revert(settings)
        self.assertEqual(settings["active"], "")
        self.assertTrue(settings["diagnostics"])
        self.assertTrue(settings["seeded"])
        self.assertEqual(list(settings["presets"]), ["decision-maker"])

    def test_names_are_slugs(self):
        settings = model.empty_settings()
        with self.assertRaises(model.PresetError):
            model.create(settings, "Has Space", None)
        with self.assertRaises(model.PresetError):
            model.create(settings, "-leading", None)

    def test_schema_does_not_author_presets(self):
        manifest = yaml.safe_load((ROOT / "plugin.yaml").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest["config_schema"]), {"active", "diagnostics"})
        self.assertEqual(manifest["license"], "MIT")


if __name__ == "__main__":
    unittest.main()
