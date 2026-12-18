"""Exercise dispatch and integration without touching real reviews or GitHub."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import plan, set_cycle as cycle


class CycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs, cls.record = plan.load()

    def issue(self, *args):
        out = StringIO()
        with patch.object(plan, "verify_checkout"), patch("sys.argv", ["plan.py", *args]), redirect_stdout(out):
            plan.main()
        return out.getvalue()

    def sample(self, n, prior, head):
        row = cycle.template(n, self.jobs)
        link = "https://example.org/proof"
        row.update(base=prior, product=head, integrator="builder", reviewer="independent",
                   checks_passed=True, checks_url=link, review_url=link)
        for job in row["jobs"].values():
            job.update(source=head, observed="fixture measured 10 mm", passed=True, evidence=link)
        if "package" in row:
            row["package"].update(sha256="c"*64, url=link, replay_url=link,
                                  built_from=prior if n == 67 else head)
        for key in ("device_test_url", "owner_decision_url"):
            if key in row:
                row[key] = link
        return row

    def test_order_and_all_physical_links(self):
        self.assertEqual(len(cycle.IDS), 58)
        self.assertLessEqual(cycle.LOCAL, set(self.jobs))
        cycle.sync(plan.PLAN, self.jobs, False)
        for key, n in cycle.IDS.items():
            path = plan.PLAN / cycle.card_path(n)
            text = path.read_text()
            self.assertTrue(text.startswith(f"# {key} ·"))
            self.assertEqual(re.findall(r"^\| \[([0-9.]+)\]", text, re.M), plan.set_keys(n, self.jobs))
            for link in re.findall(r"\]\(([^)#]+)", text):
                self.assertTrue((path.parent / link).exists(), (key, link))
            for task in plan.set_keys(n, self.jobs):
                self.assertIn(cycle.acceptance(self.jobs[task]), text)
            if n in cycle.PACKAGED:
                self.assertIn(cycle.LAPTOP, text)
                self.assertIn("smoke_downloaded_release.sh", text)
            if n in cycle.DEVICES:
                self.assertIn(cycle.DEVICES[n], text)
        self.assertIn("no Set 68", cycle.card(67, self.jobs))

    def test_dispatch_is_separate_from_review(self):
        with patch.object(plan, "handoffs", return_value={}):
            self.assertEqual(self.issue("--next"), self.issue("--set", "10B"))
            self.assertEqual(self.issue("--set", "10B"), self.issue("--prompt", "10B.001"))
            packet = json.loads(self.issue("--context", "10B.001"))
            self.assertEqual(len(packet["inputs"]), 24)
            self.assertEqual(packet["product_sha"], cycle.START)
            text = self.issue("--set", "11")
            self.assertEqual(text.count("PREVIEW ONLY"), 3)
            self.assertNotIn("working commit 999b7", text)
            self.assertIsNone(json.loads(self.issue("--context", "11.001"))["product_sha"])
            self.assertIn("PREVIEW ONLY", self.issue("--set", "11B"))
        with patch.object(plan, "handoffs", return_value={10: "d"*40}):
            self.assertEqual(self.issue("--next").count("working commit " + "d"*40), 3)
            self.assertIn("working commit " + "e"*40, self.issue("--prompt", "11.002", "--base", "e"*40))
        with patch.object(plan, "handoffs", return_value={67: "f"*40}):
            self.assertIn("End of plan", self.issue("--next"))
        for bad in ("0", "010B", "9B", "11b", "68B", "11B.001", "11.001"):
            with self.assertRaises(ValueError):
                self.issue("--set", bad)
        for bad in ("10B.002", "67B", "10B.01"):
            with self.assertRaises(ValueError):
                self.issue("--context", bad)

    def test_empty_templates_and_bad_proofs_are_refused(self):
        head = "b"*40
        for n in cycle.ORDER:
            data = cycle.template(n, self.jobs)
            with self.assertRaises(ValueError):
                cycle.validate(n, data, self.jobs, cycle.START, lambda *_: True)
        for change in (lambda x: x.update(reviewer=" Builder "),
                       lambda x: x.update(product="main"),
                       lambda x: x.update(checks_passed=1),
                       lambda x: x.update(base="a"*40),
                       lambda x: x.update(review_url="file:///tmp/fake"),
                       lambda x: x["jobs"].pop("10.024"),
                       lambda x: x["jobs"]["10.002"].update(passed=False),
                       lambda x: x["jobs"]["10.002"].update(observed=" "),
                       lambda x: x["package"].update(sha256="bad"),
                       lambda x: x["package"].update(built_from=cycle.START)):
            data = self.sample(10, cycle.START, head)
            change(data)
            with self.assertRaises(ValueError):
                cycle.validate(10, data, self.jobs, cycle.START, lambda *_: True)
        with self.assertRaises(ValueError):
            cycle.validate(10, self.sample(10, cycle.START, head), self.jobs, cycle.START, lambda *_: False)

    def test_continuity_to_last_set_and_frozen_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            previous = cycle.START
            for n in cycle.ORDER:
                path = root / cycle.report_path(n)
                path.parent.mkdir(parents=True)
                head = f"{n:040x}"
                data = self.sample(n, previous, head)
                path.write_text(json.dumps(data))
                previous = head
            read = lambda: cycle.history(root, self.jobs, plan.unique, lambda *_: True)
            self.assertIsNone(cycle.route(read()))
            data["package"]["sha256"] = "d"*64
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "same bytes"):
                read()
            (root / cycle.report_path(12)).unlink()
            with self.assertRaisesRegex(ValueError, "Missing 12B"):
                read()

    def test_unpublished_receipt_cannot_advance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

            def commit(name):
                git("-c", "user.name=Test", "-c", "user.email=local@example.org",
                    "commit", "-qm", name, "--allow-empty")
                return git("rev-parse", "HEAD")

            git("init", "-q")
            base, product = commit("base"), commit("product")
            git("update-ref", "refs/remotes/origin/main", product)
            path = root / cycle.report_path(10)
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(self.sample(10, base, product)))
            with patch.object(plan, "ROOT", root), patch.object(cycle, "START", base):
                with self.assertRaisesRegex(ValueError, "Unpublished"):
                    plan.handoffs(self.jobs, True)
                self.assertEqual(plan.handoffs(self.jobs), {10: product})
                git("add", cycle.report_path(10))
                git("update-ref", "refs/remotes/origin/main", commit("receipt"))
                self.assertEqual(plan.handoffs(self.jobs, True), {10: product})
                path.write_text("{}")
                with self.assertRaisesRegex(ValueError, "Unpublished"):
                    plan.handoffs(self.jobs, True)


if __name__ == "__main__":
    unittest.main()
