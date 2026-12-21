"""Keep Cursor on the complete, versioned skill instead of the repository loader."""
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]


class CursorPluginTests(unittest.TestCase):
    def test_cursor_distribution(self):
        manifest = json.loads((ROOT / ".cursor-plugin/plugin.json").read_text())
        claude = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
        # Cursor can release connector changes independently of the local distribution.
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+$")
        self.assertGreaterEqual(
            tuple(map(int, manifest["version"].split("."))),
            tuple(map(int, claude["version"].split("."))),
        )
        self.assertTrue((ROOT / manifest["logo"]).is_file())
        self.assertEqual(manifest["commands"], [])
        skill = ROOT / manifest["skills"] / "app-store-review"
        for source in [ROOT / "SKILL.md", *ROOT.glob("scripts/*.py"), *ROOT.glob("references/*.md")]:
            with self.subTest(path=source):
                self.assertEqual((skill / source.relative_to(ROOT)).read_bytes(), source.read_bytes())

    def test_remote_tools_match_hosted_endpoint(self):
        manifest = json.loads((ROOT / ".cursor-plugin/plugin.json").read_text())
        config = json.loads((ROOT / manifest["mcpServers"]).read_text())
        hosted = json.loads((ROOT / "mcp/plugin/mcp.json").read_text())
        url = hosted["mcpServers"]["review-companion"]["url"]
        self.assertTrue(url.startswith("https://"))
        self.assertEqual(config, {"mcpServers": {"app-review-companion": {"url": url}}})
