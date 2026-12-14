"""Test the single plan offline. All simulated decisions live in memory."""
from argparse import Namespace
from dataclasses import replace
import re
import unittest
from unittest.mock import patch

from scripts import plan


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.jobs, data = plan.load()
        self.record = dict(data, accepted={}, closed={})
        self.receipt = dict(sha=plan.PRODUCT, author="builder", reviewer="QA",
                            evidence="https://example.org/review")

    def test_index_and_active_briefs(self):
        jobs, data = plan.load()
        self.assertEqual(plan.render(jobs, data), (plan.PLAN / "README.md").read_text(encoding="utf-8"))
        self.assertEqual(plan.available(self.jobs, self.record), [f"1.{i:03d}" for i in range(1, 25)])
        self.assertEqual(len(self.jobs), 160)
        self.assertEqual(max(j.group for j in self.jobs.values()), 67)
        for key, job in jobs.items():
            self.assertIn(key, job.text.splitlines()[0])
            for link in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", job.text):
                if not link.startswith("https://") and not link.startswith("http://"):
                    self.assertTrue((plan.PLAN / job.path).parent.joinpath(link).exists(), (key, link))

    def test_malformed_obsolete_and_future_ids(self):
        for key in ("P01", "001", "00B", "1", "1.1", "1.01", "1.000", "1.025", "01.001", "2.001", "67.001"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                plan.prompt(key, self.jobs, self.record)

    def test_entire_sequence_including_the_last_job(self):
        seen = []
        for index in range(1, 68):
            keys = plan.available(self.jobs, self.record)
            self.assertTrue(keys)
            for key in reversed(keys):
                self.assertTrue(key.startswith(f"{index}."))
                self.assertIn(f"only on SZM Forge {key} ", plan.prompt(key, self.jobs, self.record))
                self.record["accepted"][key] = self.receipt
                seen.append(key)
                with self.assertRaises(ValueError):
                    plan.prompt(key, self.jobs, self.record)
            self.assertEqual(plan.available(self.jobs, self.record), [])
            with self.assertRaises(ValueError):
                plan.prompt(f"{index+1}.001", self.jobs, self.record)
            self.record["closed"][str(index)] = self.receipt
        self.assertEqual(set(seen), set(self.jobs))
        self.assertEqual(plan.available(self.jobs, self.record), [])
        self.assertEqual(self.jobs[seen[-1]].origin, "150")

    def test_skips_and_premature_records_fail_closed(self):
        for updates in ({"accepted": {"2.001": self.receipt}}, {"closed": {"2": self.receipt}},
                        {"closed": {"1": self.receipt}}):
            with self.assertRaises(ValueError):
                plan.current(self.jobs, dict(self.record, **updates))

    def test_missing_evidence_and_self_review(self):
        for bad in (dict(sha="abcdef"), dict(evidence=""), dict(reviewer=" Builder "), dict(author=" ")):
            self.record["accepted"]["1.001"] = dict(self.receipt, **bad)
            with self.assertRaises(ValueError):
                plan.current(self.jobs, self.record)

    def test_dependencies_and_write_scope(self):
        for updates in (dict(inputs=("2.001",)), dict(inputs=("3.001",)), dict(inputs=("accepted 999",)),
                        dict(scope=("new ui/src",)), dict(scope=("NEW UI/src/offline",)),
                        dict(scope=("new ui/src/offline/new.ts",)), dict(scope=("../outside",))):
            other = dict(self.jobs)
            other["2.002"] = replace(other["2.002"], **updates)
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                plan.check_jobs(other, self.record["baseline"])

    def test_loss_of_origin_or_brief(self):
        for key in ("1.003", "67.001"):
            other = dict(self.jobs)
            other.pop(key)
            with self.assertRaises(ValueError):
                plan.check_jobs(other, self.record["baseline"])

    @patch.object(plan, "git_ok", return_value=True)
    def test_close_requires_all_jobs_and_ancestry(self, check):
        args = Namespace(accept=None, close="1", sha="a"*40, evidence=self.receipt["evidence"])
        keys = plan.available(self.jobs, self.record)
        self.record["accepted"] = {k: self.receipt for k in keys[:-1]}
        with self.assertRaises(ValueError):
            plan.record_decision(self.jobs, self.record, args)
        self.record["accepted"][keys[-1]] = self.receipt
        check.side_effect = [True, False]
        with self.assertRaises(ValueError):
            plan.record_decision(self.jobs, self.record, args)
        check.side_effect = None
        plan.record_decision(self.jobs, self.record, args)
        self.assertEqual(plan.available(self.jobs, self.record), ["2.001", "2.002"])
        self.assertIn(args.sha, plan.prompt("2.002", self.jobs, self.record))

    @patch.object(plan, "git_ok")
    def test_stale_plan_refused(self, check):
        for values in ([False], [True, False]):
            check.side_effect = values
            with self.assertRaises(ValueError):
                plan.verify_checkout()


if __name__ == "__main__":
    unittest.main()
