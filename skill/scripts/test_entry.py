"""Read-only entry point and resource checks. No authoring or document creation."""
import json
import re
import unittest
from unittest.mock import patch
from pathlib import Path
import compose
import reproduce


class EntryTests(unittest.TestCase):
    def test_project_defaults_when_present(self):
        path = compose.ROOT / "opencode.json"
        entry = compose.ROOT / "AGENTS.md"
        if not path.exists() and not entry.exists():
            self.skipTest("Three-folder distribution")
        self.assertTrue(entry.is_file() and path.is_file())
        links = re.findall(r"\]\(([^)]+)\)", compose.read(entry))
        self.assertEqual(links[0], "skill/SKILL.md")
        for link in links:
            self.assertTrue((compose.ROOT / link).is_file(), link)
        settings = json.loads(compose.read(path))
        agent = settings["agents"][settings["default_agent"]]
        self.assertEqual(agent["model"], compose.AUTHOR_MODEL)
        self.assertEqual(compose.AUTHOR_MODEL, "upstage/solar-mini-4-5#max")
        self.assertEqual(settings["model"], compose.AUTHOR_MODEL.split("#")[0])
        self.assertIn("./skill", settings["skills"])
        self.assertIn("skill/SKILL.md", settings["instructions"])

    def test_entry(self):
        self.assertEqual(reproduce.ROOT, compose.ROOT)
        self.assertTrue(reproduce.PIPELINE.is_file())
        root = compose.ROOT / "skill"
        self.assertEqual(list(root.rglob("SKILL.md")), [root / "SKILL.md"])
        for page in root.rglob("*.md"):
            for link in re.findall(r"\]\(([^)]+)\)", compose.read(page)):
                if not link.startswith(("http", "#")):
                    self.assertTrue((page.parent / link).exists(), (page,link))

    def test_offline_default_and_explicit_write_routing(self):
        with patch.object(reproduce.tempfile,"mkdtemp",return_value="mock-job"), \
             patch.object(reproduce.subprocess,"run") as launch, \
             patch.object(reproduce,"deliver") as deliver, patch("builtins.print"):
            launch.return_value.returncode = 0
            self.assertEqual(reproduce.main([]),0)
            self.assertEqual(launch.call_args.args[0][-2],"check")
            deliver.assert_not_called()
            self.assertEqual(reproduce.main(["--generate"]),0)
            self.assertEqual(launch.call_args.args[0][-2],"write")
            deliver.assert_called_once()
