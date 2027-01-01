import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import catalog  # noqa: E402

LIBRARY = """title: Retry helper
description: Shared retry policy with budgets.
url: https://example.com/retry
owner: platform
status: approved
data_classification: internal
last_reviewed: {date}
"""


class CatalogTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "repo"
        shutil.copytree(REPO, self.root, ignore=shutil.ignore_patterns(".git", "dist", "__pycache__"))
        self.plugin = self.root / "plugins/sre-drafting"

    def run_tool(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = catalog.main(list(args), self.root)
        return code, out.getvalue()

    def edit(self, path, old, new):
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new))

    def assert_rejected(self, expected):
        code, out = self.run_tool("validate")
        self.assertEqual(code, 1, out)
        self.assertIn(expected, out)

    def test_repo_is_valid_and_current(self):
        self.assertEqual(self.run_tool("validate")[0], 0)
        code, out = self.run_tool("build", "--check")
        self.assertEqual(code, 0, out)

    def test_outdated_marketplace_is_caught(self):
        self.edit(self.plugin / "plugin.json", "0.1.0", "0.2.0")
        self.assertEqual(self.run_tool("build", "--check")[0], 1)
        self.assertEqual(self.run_tool("build")[0], 0)
        self.assertEqual(self.run_tool("build", "--check")[0], 0)

    def test_undeclared_code_is_rejected(self):
        (self.plugin / "mcp.json").write_text("{}")
        self.assert_rejected("runs_code must be true")

    def test_approved_code_needs_security_review(self):
        self.edit(self.plugin / "catalog.yaml", "status: experimental", "status: approved\nlast_reviewed: 2026-01-01")
        self.edit(self.plugin / "catalog.yaml", "runs_code: false", "runs_code: true")
        self.assert_rejected("needs security_review")

    def test_approved_needs_review_date(self):
        self.edit(self.plugin / "catalog.yaml", "status: experimental", "status: approved")
        self.assert_rejected("last_reviewed")

    def test_secret_is_rejected(self):
        (self.plugin / "tests/leak.md").write_text("AKIA" + "A" * 16)
        self.assert_rejected("possible AWS access key")

    def test_skill_name_must_match_folder(self):
        self.edit(self.plugin / "skills/rca-draft/SKILL.md", "name: rca-draft", "name: other")
        self.assert_rejected("name must match")

    def test_broken_yaml_is_reported(self):
        (self.plugin / "catalog.yaml").write_text("title: [")
        self.assert_rejected("cannot be parsed")

    def test_unsafe_library_url_is_rejected(self):
        (self.root / "libraries").mkdir(exist_ok=True)
        text = LIBRARY.format(date="2026-01-01").replace("https://example.com/retry", "javascript:alert(1)")
        (self.root / "libraries/retry.yaml").write_text(text)
        self.assert_rejected("url")

    def test_stale_library_is_reported(self):
        (self.root / "libraries").mkdir(exist_ok=True)
        (self.root / "libraries/retry.yaml").write_text(LIBRARY.format(date="2020-01-01"))
        self.assertEqual(self.run_tool("validate")[0], 0)
        code, out = self.run_tool("stale")
        self.assertEqual(code, 1)
        self.assertIn("library/retry", out)

    def test_deprecated_plugin_leaves_marketplace_only(self):
        def listed():
            return [p["name"] for p in json.loads((self.root / catalog.MARKETPLACE).read_text())["plugins"]]

        before = listed()
        self.assertIn("sre-drafting", before)
        self.edit(self.plugin / "catalog.yaml", "status: experimental", "status: deprecated")
        self.assertEqual(self.run_tool("build")[0], 0)
        self.assertEqual(listed(), [name for name in before if name != "sre-drafting"])
        items = json.loads((self.root / "dist/catalog.json").read_text())["items"]
        self.assertIn("plugin/sre-drafting", [i["id"] for i in items])

    def test_item_text_cannot_break_out_of_the_page(self):
        self.edit(self.plugin / "skills/rca-draft/SKILL.md", "## Collect", "</script><script>bad()</script>")
        self.assertEqual(self.run_tool("build")[0], 0)
        self.assertNotIn("<script>bad()", (self.root / "dist/index.html").read_text())


if __name__ == "__main__":
    unittest.main()
