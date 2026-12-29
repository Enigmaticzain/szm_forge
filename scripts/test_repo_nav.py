import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().with_name("repo_nav.py")


class RepoNavigationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        for path in ("new ui/src/A.ts", "new ui/src/B.ts", "new ui/src/dist/generated.ts",
                     "codes/vendor.ts", "archive/old.ts", "new ui/tests/A.test.ts"):
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("Needle.*\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def run_nav(self, *args, cwd=None):
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd or self.root,
                              text=True, capture_output=True)

    def test_list_and_scoped_literal_search(self):
        self.assertIn("ui", json.loads(self.run_nav("--list").stdout)["areas"])
        result = self.run_nav("--area", "ui", "--query", "needle.*")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["revision"], self.git("rev-parse", "HEAD"))
        self.assertEqual(data["matches"], ["new ui/src/A.ts", "new ui/src/B.ts", "new ui/tests/A.test.ts"])
        self.assertFalse(data["truncated"])

    def test_limit_and_no_match(self):
        data = json.loads(self.run_nav("--area", "ui", "--query", "needle", "--limit", "1").stdout)
        self.assertEqual(len(data["matches"]), 1)
        self.assertTrue(data["truncated"])
        self.assertEqual(json.loads(self.run_nav("--area", "ui", "--query", "absent").stdout)["matches"], [])

    def test_missing_paths_and_bad_revision(self):
        data = json.loads(self.run_nav("--area", "cad", "--query", "needle").stdout)
        self.assertEqual(data["entry_points"], [])
        self.assertTrue(data["missing_paths"])
        self.assertEqual(data["matches"], [])
        self.assertNotEqual(self.run_nav("--area", "ui", "--ref", "nonexistent").returncode, 0)

    def test_pinned_revision_ignores_working_tree_and_subdirectory(self):
        sha = self.git("rev-parse", "HEAD")
        (self.root / "new ui/src/A.ts").write_text("replaced", encoding="utf-8")
        result = self.run_nav("--area", "ui", "--ref", sha, "--query", "needle", cwd=self.root / "new ui")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("new ui/src/A.ts", json.loads(result.stdout)["matches"])


if __name__ == "__main__":
    unittest.main()
