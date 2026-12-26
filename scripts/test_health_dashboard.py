import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import health_dashboard as hd


class HealthDashboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.root)], check=True)
        subprocess.run(["git", "-c", "user.email=t@example.org", "-c", "user.name=T",
                        "-C", str(self.root), "add", "-A"], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, rel, content):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def test_broken_link_secret_and_binary_detection(self):
        self._write("docs/guide.md", "[missing](no-such.md) [ok](other.md) [web](https://example.org)\n")
        self._write("docs/other.md", "# other\n")
        self._write("src/app.py", "key = '-----BEGIN RSA PRIVATE KEY-----\nabc'\n")
        self._write("bin/tool.exe", "MZ")
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)
        report = hd.collect(self.root)
        self.assertIn({"file": "docs/guide.md", "target": "no-such.md"}, report["broken_links"])
        self.assertEqual([f["kind"] for f in report["secret_findings"]], ["private-key"])
        self.assertEqual(report["binary_files"], ["bin/tool.exe"])
        self.assertIn("Broken links", hd.render_markdown(report))

    def test_return_counts_and_dependency_conflicts(self):
        self._write("docs/reports/11.001/return.json", json.dumps(
            {"task": "11.001", "status": "ready"}))
        self._write("requirements.txt", "requests==2.31.0\nrequests==2.32.0\n")
        report = hd.collect(self.root)
        self.assertEqual(report["returns"], {"ready": 1})
        self.assertEqual(report["dependencies"][0]["conflicts"],
                         [{"name": "requests", "versions": ["2.31.0", "2.32.0"]}])

    def test_unread_pull_requests_are_not_reported_as_clean(self):
        self.assertIsNone(hd.collect(self.root)["duplicate_prs"])
        with patch.object(hd.returns, "pull_requests", side_effect=OSError("offline")):
            report = hd.collect(self.root, github=True)
        self.assertIsNone(report["duplicate_prs"])
        self.assertIn("- Duplicate PRs: not checked", hd.render_markdown(report))
        with patch.object(hd.returns, "pull_requests", return_value={"11.004": [(1, "a", "u"), (2, "b", "u")]}):
            report = hd.collect(self.root, github=True)
        self.assertEqual(report["duplicate_prs"], [{"task": "11.004", "prs": [1, 2]}])
        self.assertIn("- Duplicate PRs: 1", hd.render_markdown(report))

    def test_suggest_reviewer_never_routes_to_owner(self):
        self.assertEqual(hd.suggest_reviewer("Alice", ["Alice", "bob"]), "bob")
        self.assertIsNone(hd.suggest_reviewer("Alice", ["alice"]))


if __name__ == "__main__":
    unittest.main()
