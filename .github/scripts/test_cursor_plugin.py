"""Keep Cursor on the complete, versioned skill instead of the repository loader."""
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]


class CursorPluginTests(unittest.TestCase):
    def test_cursor_distribution(self):
        manifest = json.loads((ROOT / ".cursor-plugin/plugin.json").read_text())
        claude = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
        self.assertEqual(manifest["version"], claude["version"])
        self.assertTrue((ROOT / manifest["logo"]).is_file())
        self.assertEqual(manifest["commands"], [])
        skill = ROOT / manifest["skills"] / "app-store-review"
        for source in [ROOT / "SKILL.md", *ROOT.glob("scripts/*.py"), *ROOT.glob("references/*.md")]:
            with self.subTest(path=source):
                self.assertEqual((skill / source.relative_to(ROOT)).read_bytes(), source.read_bytes())
