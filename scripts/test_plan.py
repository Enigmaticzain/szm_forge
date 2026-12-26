"""Test the single plan offline. All simulated decisions live in memory."""
from argparse import Namespace
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from dataclasses import replace
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import plan
from scripts.test_returns import setUpModule, tearDownModule  # noqa: F401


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
        self.assertEqual(len(self.jobs), 252)
        self.assertEqual(max(j.group for j in self.jobs.values()), 67)
        batches = plan.cycle.execution_batches(self.jobs)
        self.assertEqual(len(batches), 48)
        self.assertEqual(len(batches[11]), 24)
        for key, job in jobs.items():
            self.assertIn(key, job.text.splitlines()[0])
            for link in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", job.text):
                if not link.startswith("https://") and not link.startswith("http://"):
                    self.assertTrue((plan.PLAN / job.path).parent.joinpath(link).exists(), (key, link))

    def test_parallel_repair_batch_and_later_proof(self):
        keys = plan.set_keys(10, self.jobs)
        self.assertEqual(keys, [f"10.{i:03d}" for i in range(1, 25)])
        for key in keys:
            packet = plan.context_packet(key, self.jobs, self.record, "b"*40)
            self.assertEqual(packet["product_sha"], "b"*40)
            self.assertIn("Set 9 handoff", plan.prompt(key, self.jobs, self.record, "b"*40))
        self.assertIn("nvidia/simready-assets", self.jobs["10.015"].text)
        self.assertIn("14.003", self.jobs["62.002"].inputs)
        self.assertIn("62.002", self.jobs["63.001"].inputs)
        self.assertIn("62.002", self.jobs["67.001"].inputs)
        for key in plan.EXTENSIONS:
            self.assertEqual(self.jobs[key].origin, plan.EXTENSIONS[key])
            if self.jobs[key].scope != (f"docs/reports/{key}",):
                self.assertIn("```sh", self.jobs[key].text)

    def test_detached_study_cannot_be_forgotten_at_release(self):
        jobs = dict(self.jobs)
        for key, job in list(jobs.items()):
            if "42.003" in job.inputs:
                jobs[key] = replace(job, inputs=tuple(k for k in job.inputs if k != "42.003"))
        with self.assertRaisesRegex(ValueError, "Release review cannot reach.*42.003"):
            plan.check_jobs(jobs, self.record["baseline"])

    def test_swapping_repair_outcomes_is_rejected(self):
        jobs = dict(self.jobs)
        a, b = jobs["10.003"], jobs["10.004"]
        jobs[a.key] = replace(a, origin=b.origin)
        jobs[b.key] = replace(b, origin=a.origin)
        with self.assertRaisesRegex(ValueError, "lost its assigned outcome"):
            plan.check_jobs(jobs, self.record["baseline"])

    def test_context_packet_uses_authoritative_scope(self):
        p = plan.context_packet("1.001", self.jobs, self.record)
        self.assertEqual(p["scope"], list(self.jobs["1.001"].scope))
        self.assertEqual(p["product_sha"], plan.PRODUCT)
        self.assertEqual(p["brief"], "agent_plans/" + self.jobs["1.001"].path)
        self.assertNotIn("text", p)
        later = plan.context_packet("67.001", self.jobs, self.record, "b"*40)
        self.assertEqual(later["set"], max(plan.cycle.execution_batches(self.jobs)))
        self.assertFalse(later["replay_only"])
        accepted = dict(self.record, accepted={"1.001": self.receipt})
        self.assertTrue(plan.context_packet("1.001", self.jobs, accepted)["replay_only"])

    def test_malformed_and_unknown_ids(self):
        for key in ("P01", "001", "00B", "1", "1.1", "1.01", "1.000", "1.025", "01.001", "68.001"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                plan.prompt(key, self.jobs, self.record)

    def test_every_set_dispatches_separately_without_changing_receipts(self):
        state = self.after_review(plan.PRODUCT)
        before = deepcopy(state)
        dispatched = []
        batches = plan.cycle.execution_batches(self.jobs)
        for group in [*range(1, plan.cycle.FIRST), *batches]:
            batch = plan.set_keys(group, self.jobs)
            self.assertTrue(batch)
            for key in batch:
                packet = plan.context_packet(key, self.jobs, state, "b"*40)
                self.assertEqual(packet["set"], group)
                self.assertEqual(packet["replay_only"], group == 1)
                self.assertIn(f"{key} in execution batch {packet['set']}",
                              plan.prompt(key, self.jobs, state, "b"*40))
            dispatched.extend(batch)
        self.assertEqual(set(dispatched), set(self.jobs))
        self.assertEqual(len(dispatched), len(set(dispatched)))
        self.assertEqual(state, before)
        for bad in (-1, 0, 58, 68):
            with self.assertRaises(ValueError):
                plan.set_keys(bad, self.jobs)

    @patch.object(plan, "verify_checkout")
    @patch.object(plan, "working_products", return_value={10: plan.flow.SOURCE})
    def test_cli_dispatch_one_set_and_custom_base(self, products, verify):
        def run(*args):
            out = StringIO()
            with patch("sys.argv", ["plan.py", *args]), redirect_stdout(out):
                plan.main()
            return out.getvalue()

        base = "b"*40
        text = run("--set", "3", "--base", base)
        self.assertEqual(re.findall(r"^Work only on SZM Forge (\S+)", text, re.M),
                         ["3.001", "3.002", "3.003"])
        self.assertEqual(text.count("working commit " + base), 3)
        route = json.loads(run("--context", "67.001", "--base", base))
        self.assertEqual(route["product_sha"], base)
        self.assertIn("--base " + base, route["next"])
        self.assertIn("working commit " + base, run("--prompt", "67.001", "--base", base))
        self.assertTrue(verify.called)
        for bad in ("main", "b"*39, "0"*40):
            with self.assertRaises(ValueError):
                run("--prompt", "3.001", "--base", bad)
        with self.assertRaises(ValueError):
            run("--check", "--base", base)

    @patch.object(plan, "handoffs", side_effect=AssertionError("handoffs are not a structural check"))
    def test_check_plan_validates_structure_without_requiring_handoffs(self, handoffs):
        out = StringIO()
        with patch("sys.argv", ["plan.py", "--check-plan"]), redirect_stdout(out):
            plan.main()
        self.assertIn("Verified plan structure and generated artifacts for 252 assignments", out.getvalue())
        handoffs.assert_not_called()

    def test_dispatch_does_not_approve_later_work(self):
        state = self.after_review(plan.PRODUCT)
        before = deepcopy(state)
        self.assertIn("67.001 in execution batch 57",
                      plan.prompt("67.001", self.jobs, state, "a"*40))
        with patch.object(plan, "git_ok", return_value=True), self.assertRaises(ValueError):
            plan.record_decision(self.jobs, state, self.acceptance("67.001", "a"*40))
        self.assertEqual(before, state)

    def acceptance(self, key, sha, combined=None):
        return Namespace(accept=key, close=None, sha=sha, evidence="https://example.org/"+key,
                         author="builder", reviewer="independent QA", combined_sha=combined,
                         combined_evidence="https://example.org/combined" if combined else None)

    def after_review(self, base):
        return dict(self.record, accepted={k: self.receipt for k in plan.available(self.jobs, self.record)},
                    closed={"1": dict(sha=base, evidence=self.receipt["evidence"])})

    @patch.object(plan, "git_ok", return_value=True)
    def test_entire_sequence_including_the_last_job(self, _git):
        seen = []
        batches = plan.cycle.execution_batches(self.jobs)
        total = max(batches)
        for index in range(1, total + 1):
            keys = plan.available(self.jobs, self.record)
            self.assertTrue(keys)
            for key in reversed(keys):
                self.assertEqual(plan.task_stage(self.jobs[key], batches), index)
                self.assertIn(f"only on SZM Forge {key} ",
                              plan.prompt(key, self.jobs, self.record, "b"*40))
                if index < total:
                    next_key = batches[index+1][0] if index+1 in batches else next(
                        key for key, job in self.jobs.items() if job.group == index+1
                    )
                    self.assertIn(f"in execution batch {index+1}",
                                  plan.prompt(next_key, self.jobs, self.record, "b"*40))
                sha = f"{len(seen)+1:040x}"
                plan.record_decision(self.jobs, self.record, self.acceptance(key, sha))
                seen.append(key)
                self.assertIn("replay only", plan.prompt(key, self.jobs, self.record))
            if index in (1, total):
                self.assertEqual(plan.available(self.jobs, self.record), [])
                self.assertNotIn(str(index), self.record["closed"])
                args = Namespace(accept=None, close=str(index), sha=sha, evidence=self.receipt["evidence"])
                plan.record_decision(self.jobs, self.record, args)
            self.assertEqual(plan.current(self.jobs, self.record), (index+1, sha))
        self.assertEqual(set(seen), set(self.jobs))
        self.assertEqual(plan.available(self.jobs, self.record), [])
        self.assertEqual(self.jobs[seen[-1]].origin, "150")

    def test_parallel_jobs_require_the_combined_commit_in_either_order(self):
        # Create a real local graph without remotes, credentials or shared Git state.
        with tempfile.TemporaryDirectory() as root, patch.object(plan, "ROOT", Path(root)):
            def git(*args):
                return subprocess.check_output(["git", "-c", "user.name=QA", "-c",
                                                "user.email=qa@example.org", *args],
                                               cwd=root, text=True).strip()
            git("init", "-q")
            tree = git("write-tree")
            base = git("commit-tree", tree, "-m", "base")
            a = git("commit-tree", tree, "-p", base, "-m", "viewport")
            b = git("commit-tree", tree, "-p", base, "-m", "mass")
            merged = git("commit-tree", tree, "-p", a, "-p", b, "-m", "combined")
            for first, last in (("2.001", "2.002"), ("2.002", "2.001")):
                state = self.after_review(base)
                plan.record_decision(self.jobs, state, self.acceptance(first, a))
                self.assertEqual(plan.available(self.jobs, state), [last])
                self.assertIn(base, plan.prompt("3.001", self.jobs, state))
                self.assertIn("combined handoff", plan.prompt("3.001", self.jobs, state))
                for bad in (self.acceptance(first, a), self.acceptance(last, b),
                            self.acceptance(last, b, a), self.acceptance(last, b, base),
                            self.acceptance(last, b, "a"*40)):
                    with self.assertRaises(ValueError):
                        plan.record_decision(self.jobs, state, bad)
                    self.assertEqual(plan.available(self.jobs, state), [last])
                    self.assertNotIn("2", state["closed"])
                plan.record_decision(self.jobs, state, self.acceptance(last, b, merged))
                self.assertEqual(plan.available(self.jobs, state), ["3.001", "3.002", "3.003"])
                self.assertIn(merged, plan.prompt("3.001", self.jobs, state))
                self.assertEqual(state["closed"]["2"]["final_job"], last)
                self.assertEqual(state["closed"]["2"]["evidence"], "https://example.org/combined")
                self.assertIn(merged, plan.prompt("4.001", self.jobs, state))
            state = self.after_review(base)
            plan.record_decision(self.jobs, state, self.acceptance("2.001", a))
            plan.record_decision(self.jobs, state, self.acceptance("2.002", merged))
            self.assertEqual(plan.current(self.jobs, state), (3, merged))

    @patch.object(plan, "git_ok", return_value=True)
    def test_bad_last_review_is_atomic(self, _git):
        state = self.after_review(plan.PRODUCT)
        with self.assertRaises(ValueError):
            plan.record_decision(self.jobs, state, self.acceptance("2.001", "1"*40, "3"*40))
        plan.record_decision(self.jobs, state, self.acceptance("2.002", "1"*40))
        for key, value in (("combined_evidence", None), ("reviewer", " Builder "),
                           ("combined_sha", None), ("evidence", "missing")):
            args = self.acceptance("2.001", "2"*40, "3"*40)
            setattr(args, key, value)
            with self.assertRaises(ValueError):
                plan.record_decision(self.jobs, state, args)
            self.assertEqual(plan.available(self.jobs, state), ["2.001"])
        with self.assertRaises(ValueError):
            plan.record_decision(self.jobs, state,
                                 Namespace(accept=None, close="2", sha="3"*40, evidence=self.receipt["evidence"]))
        state["accepted"]["2.001"] = self.receipt
        with self.assertRaises(ValueError):
            plan.current(self.jobs, state)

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

    def test_reuse_instructions_fail_closed(self):
        job = self.jobs["2.001"]
        for before, after in (("**Skill**", ""), ("**Integration**", ""), ("**Prove**", ""),
                              ("debug-issue/skill.md", "missing/skill.md"),
                              ("/blob/"+plan.PRODUCT+"/codes/", "/blob/main/codes/"),
                              ("[terms](https:", "[terms](http:")):
            changed = job.text.replace(before, after, 1)
            self.assertNotEqual(changed, job.text)
            with self.subTest(before=before), self.assertRaises(ValueError):
                plan.check_reuse(replace(job, text=changed), plan.source_index())

    def test_report_paths_do_not_create_an_unreviewed_root(self):
        job = self.jobs["4.002"]
        packet = plan.context_packet(job.key, self.jobs, self.record)
        self.assertEqual(packet["report_path"], "docs/reports/4.002/")
        self.assertEqual(tuple(packet["scope"]), job.scope)
        bad = job.text.replace("`docs/reports/4.002/`", "`handoff/4.002/`")
        with self.assertRaises(ValueError):
            plan.check_reuse(replace(job, text=bad), plan.source_index())

    def test_every_job_has_specific_integration_and_proof(self):
        cards = [j for j in self.jobs.values() if j.group > 1]
        for label in ("Integration", "Prove"):
            values = [re.search(rf"^\*\*{label}\*\* (.+)$", j.text, re.M)[1] for j in cards]
            self.assertEqual(len(set(values)), len(cards))
        prompt = plan.prompt("2.001", self.jobs, self.after_review(plan.PRODUCT))
        for value in ("szm-feature-reconstruction", "Raycaster", plan.REFERENCES, "failing control"):
            self.assertIn(value, prompt)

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
