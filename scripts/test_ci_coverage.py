"""Every regression test must run in a workflow that its own changes start."""
from fnmatch import fnmatch
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/developer-tooling.yml"
REGRESSIONS = ("tests/test_dev_server_readiness.py", "tests/test_asset_permissions.py", "tests/test_simready_manifest.py")
SOURCES = ("scripts/claims.py", "scripts/health_dashboard.py", "scripts/resume.sh", "ai_service/assets/permissions.py",
           "src/WebViewer/ReactUIManager.cpp", "src/WebViewer/ReactUIManager.hpp", "tests/dev_server/harness.cpp",
           "tests/fixtures/asset_permissions/approved_owned_model.json", ".github/workflows/developer-tooling.yml",
           ".github/workflows/agent-return.yml")


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.text = WORKFLOW.read_text(encoding="utf-8")

    def test_every_tooling_test_module_runs(self):
        commands = " ".join(re.findall(r"run: (python .*)", self.text)).split()
        elsewhere = " ".join(f.read_text(encoding="utf-8") for f in WORKFLOW.parent.glob("*.yml") if f != WORKFLOW)
        for file in sorted((ROOT / "scripts").glob("test_*.py")):
            name = f"scripts.{file.stem}"
            self.assertTrue(name in commands or f"scripts/{file.name}" in commands or name in elsewhere, name)
        for name in ("claims", "ownership", "ownership_dispatch", "submissions", "health_dashboard", "dispatch", "finish", "returns"):
            self.assertIn(f"scripts.test_{name}", commands)
        for name in REGRESSIONS:
            self.assertIn(name, commands)

    def test_changes_to_code_or_tests_start_the_workflow(self):
        triggers = self.text.split("permissions:")[0]
        push, pull = triggers.split("  pull_request:")
        for event in (push, pull):
            self.assertNotIn("branches", event)
            filters = re.findall(r"- '([^']+)'", event)
            tests = [f"scripts/{p.name}" for p in (ROOT / "scripts").glob("test_*.py")]
            for path in (*SOURCES, *REGRESSIONS, *tests):
                self.assertTrue((ROOT / path).is_file(), path)
                self.assertTrue(any(fnmatch(path, f) for f in filters), path)

    def test_failures_are_not_ignored_and_a_missing_compiler_fails(self):
        self.assertNotIn("continue-on-error", self.text)
        self.assertNotIn("|| true", self.text)
        self.assertLess(self.text.index("g++ --version"), self.text.rindex("tests/test_dev_server_readiness.py"))


if __name__ == "__main__":
    unittest.main()
