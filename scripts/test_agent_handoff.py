import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().with_name("agent_handoff.py")

class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
                    "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
                    "SECRET_TEST": "DO_NOT_PRINT_ENV"}
        self.git("init", "-b", "main")
        (self.root / "new ui").mkdir()
        (self.root / "new ui/app config.json").write_text("DO_NOT_PRINT_FILE")
        self.git("add", "new ui/app config.json")
        self.git("commit", "-m", "fixture")
        self.base = self.git("rev-parse", "HEAD").strip()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, env=self.env,
                              text=True, capture_output=True, check=True).stdout

    def invoke(self, *args, cwd=None):
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd or self.root,
                              env=self.env, text=True, capture_output=True)

    def test_clean_no_upstream(self):
        p = self.invoke("--task", "2.001")
        self.assertEqual(p.returncode, 0)
        self.assertIn("Upstream: absent", p.stdout)
        self.assertIn("Base SHA: [unknown]", p.stdout)
        self.assertIn("(clean)", p.stdout)
        self.assertNotIn("DO_NOT_PRINT_", p.stdout + p.stderr)

    def test_explicit_base_and_committed_paths(self):
        (self.root / "new ui/committed file.txt").write_text("secret body")
        self.git("add", "new ui/committed file.txt")
        self.git("commit", "-m", "second")
        p = self.invoke("--task", "2.001", "--base", self.base, "--target", "main")
        self.assertEqual(p.returncode, 0)
        self.assertIn(self.base, p.stdout)
        self.assertIn("new ui/committed file.txt", p.stdout)
        self.assertIn('Target branch: "main"', p.stdout)

    def test_subdir_dirty_nested_and_no_write(self):
        folder = self.root / "new ui/nested dir"
        folder.mkdir()
        (folder / "untracked file").write_text("DO_NOT_PRINT_FILE")
        (self.root / "new ui/app config.json").write_text("changed")
        before = self.git("status", "--porcelain=v1", "-uall")
        p = self.invoke("--task", "2.001", cwd=folder)
        self.assertEqual(p.returncode, 0)
        self.assertIn("new ui/nested dir/untracked file", p.stdout)
        self.assertIn("new ui/app config.json", p.stdout)
        self.assertIn("Dirty worktree", p.stdout)
        self.assertNotIn("../", p.stdout)
        self.assertNotIn("DO_NOT_PRINT_", p.stdout + p.stderr)
        self.assertEqual(before, self.git("status", "--porcelain=v1", "-uall"))

    def test_detached(self):
        self.git("checkout", "--detach", self.base)
        p = self.invoke("--task", "2.001")
        self.assertEqual(p.returncode, 0)
        self.assertIn("DETACHED HEAD", p.stdout)

    def test_blank_invalid_base_and_injection(self):
        self.assertEqual(self.invoke("--task", " ").returncode, 2)
        self.assertEqual(self.invoke("--task", "2.001", "--base", "missing").returncode, 2)
        p = self.invoke("--task", "2.001\nHEAD: fake", "--unresolved", "no browser")
        self.assertEqual(p.returncode, 0)
        self.assertEqual(sum(s.startswith("HEAD:") for s in p.stdout.splitlines()), 1)
        self.assertIn("no browser", p.stdout)

    def test_unborn(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["git", "init", d], check=True, capture_output=True, env=self.env)
            p = self.invoke("--task", "2.001", cwd=d)
            self.assertEqual(p.returncode, 1)
            self.assertIn("unborn HEAD", p.stderr)

if __name__ == "__main__":
    unittest.main()
