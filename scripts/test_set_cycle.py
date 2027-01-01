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

from scripts import plan, returns, set_cycle as cycle
from scripts.test_returns import isolated_reports, sample as sample_return, setUpModule, tearDownModule  # noqa: F401


class CycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs, cls.record = plan.load()
        cls.batches = cycle.execution_batches(cls.jobs)

    def issue(self, *args):
        out = StringIO()
        with patch.object(plan, "verify_checkout"), patch("sys.argv", ["plan.py", *args]), redirect_stdout(out):
            plan.main()
        return out.getvalue()

    def test_execution_batches_preserve_dependencies_and_disclose_scope_overlaps(self):
        batches = self.batches
        self.assertEqual(len(batches[11]), cycle.MAX_PARALLEL)
        self.assertEqual(len(batches), 48)
        task_batch = {
            key: number
            for number, keys in batches.items()
            for key in keys
        }
        for number, keys in batches.items():
            self.assertLessEqual(len(keys), cycle.MAX_PARALLEL)
            for key in keys:
                job = self.jobs[key]
                for dependency in job.inputs:
                    if dependency in task_batch:
                        self.assertLess(task_batch[dependency], number, (key, dependency))
            card = cycle.card(number, self.jobs, batches)
            conflicts = batches.scope_conflicts.get(number, ())
            if conflicts:
                self.assertIn("Parallel scope overlaps to reconcile", card)
                for left, right, left_path, right_path in conflicts:
                    self.assertIn(left, card)
                    self.assertIn(right, card)
                    self.assertIn(left_path, card)
                    self.assertIn(right_path, card)
                    left_prompt = plan.prompt(left, self.jobs, self.record, "a"*40)
                    right_prompt = plan.prompt(right, self.jobs, self.record, "a"*40)
                    self.assertIn("overlapping write scopes", left_prompt)
                    self.assertIn("overlapping write scopes", right_prompt)
        for offset, source_group in enumerate(cycle.TERMINAL_GROUPS, 1):
            number = max(batches) - len(cycle.TERMINAL_GROUPS) + offset
            self.assertEqual({self.jobs[key].group for key in batches[number]}, {source_group})

    def sample(self, n, prior, head):
        row = cycle.template(n, self.jobs, self.batches)
        link = "https://example.org/proof"
        row.update(base=prior, product=head, integrator="builder", reviewer="independent",
                   checks_passed=True, checks_url=link, review_url=link)
        for job in row["jobs"].values():
            job.update(source=head, observed="fixture measured 10 mm", passed=True, evidence=link)
        if "package" in row:
            row["package"].update(sha256="c"*64, url=link, replay_url=link,
                                  built_from=prior if n == max(self.batches) else head)
        for key in ("owner_decision_url",):
            if key in row:
                row[key] = link
        for key in row.get("device_tests", {}):
            row["device_tests"][key] = link
        return row

    def test_live_instructions_stop_at_each_requested_stage(self):
        for n in range(14, 58):
            key = f"{n}B.001"
            gate = plan.prompt(key, self.jobs, self.record, "a"*40)
            self.assertIn("--closeout HEAD", gate)
            self.assertIn("Formal qualification is separate", gate)
            self.assertNotIn("After all worker returns run", gate)
            self.assertNotIn("Report `DONE`", gate)
            for worker in self.batches[n]:
                brief = plan.prompt(worker, self.jobs, self.record, "a"*40)
                self.assertIn("Never independently merge a worker", brief)
                self.assertNotIn("--integrate REVIEWED_HEAD", brief)

    def test_order_and_all_physical_links(self):
        self.assertEqual(len(self.batches), 48)
        self.assertLessEqual(cycle.LOCAL, set(self.jobs))
        cycle.sync(plan.PLAN, self.jobs, self.batches, False)
        for n in self.batches:
            key = f"{n}B.001"
            path = plan.PLAN / cycle.card_path(n)
            text = path.read_text()
            self.assertTrue(text.startswith(f"# {key} ·"))
            matrix = text.partition("## Parallel scope overlaps to reconcile")[0]
            self.assertEqual(re.findall(r"^\| \[([0-9.]+)\]", matrix, re.M), self.batches[n])
            for link in re.findall(r"\]\(([^)#]+)", text):
                self.assertTrue((path.parent / link).exists(), (key, link))
            for task in self.batches[n]:
                self.assertIn(cycle.acceptance(self.jobs[task]), text)
            if cycle.batch_has_package(n, self.jobs, self.batches):
                self.assertIn(cycle.LAPTOP, text)
                self.assertIn("smoke_downloaded_release.sh", text)
            if cycle.batch_devices(n, self.jobs, self.batches):
                for device in cycle.batch_devices(n, self.jobs, self.batches).values():
                    self.assertIn(device, text)
        self.assertIn("final execution batch", cycle.card(max(self.batches), self.jobs, self.batches))

    def test_published_return_is_reported_instead_of_reissued(self):
        with isolated_reports() as root, \
                patch.object(plan, "working_products", return_value={10: plan.flow.SOURCE}):
            file = root / returns.path("11.002")
            file.parent.mkdir()
            file.write_text(json.dumps(sample_return("11.002", plan.flow.SOURCE, "a"*40)))
            text = self.issue("--set", "11")
        self.assertEqual(text.count("working commit " + plan.flow.SOURCE), 23)
        self.assertIn("11.002 · Published return on main", text)

    def test_dispatch_is_separate_from_review(self):
        # A ready return already in this checkout is a submission, so plan.py
        # issues the verification note instead of a fresh prompt and the worker
        # drops out of the count. Mirror that guard exactly, including its
        # validation, so an invalid ready return fails here instead of being
        # counted as published (ports the reviewed 11.010/11.011/11.016/11.020
        # proposals from batch 11).
        def ready(key):
            path = plan.ROOT / plan.returns.path(key)
            return path.is_file() and plan.returns.validate(
                plan.returns.parse(path.read_bytes()), key)["status"] == "ready"

        published = sum(1 for key in self.batches[11] if ready(key))
        with patch.object(plan, "working_products", return_value={10: plan.flow.SOURCE}), \
                patch.object(plan, "handoffs", side_effect=AssertionError("dispatch waited for review")):
            text = self.issue("--set", "11")
            self.assertEqual(text.count("working commit " + plan.flow.SOURCE), 24 - published)
            self.assertEqual(text.count("Published return on main"), published)
            self.assertNotIn("PREVIEW ONLY", text)
            self.assertNotIn("Do not begin until", text)
            nxt = self.issue("--next")
            self.assertEqual(nxt.count("working commit " + plan.flow.SOURCE), 24 - published)
            self.assertEqual(self.issue("--set", "10B"), self.issue("--prompt", "10B.001"))
            packet = json.loads(self.issue("--context", "10B.001"))
            self.assertEqual(len(packet["inputs"]), 24)
            self.assertEqual(packet["product_sha"], cycle.START)
            packet = json.loads(self.issue("--context", "11.001"))
            self.assertEqual(packet["product_sha"], plan.flow.SOURCE)
            self.assertEqual(packet["package_source_sha"], plan.flow.ARCHIVE)
            # A worker whose return is already in this tree resumes with the
            # verification note instead, so assert the resume prompt on a
            # worker that is still pending (13 of 24 in the combined batch-11 tree).
            pending = [key for key in self.batches[11] if not ready(key)]
            if pending:
                self.assertIn("Start now", self.issue("--resume", pending[0]))
            # Once 11B.001 is published ready in this tree the set prompt is
            # the verification note; before publication it issues SOURCE.
            b001_path = plan.ROOT / plan.returns.path("11B.001")
            b001_ready = b001_path.is_file() and plan.returns.validate(
                plan.returns.parse(b001_path.read_bytes()), "11B.001")["status"] == "ready"
            if b001_ready:
                self.assertIn("Published return on main", self.issue("--set", "11B"))
            else:
                self.assertIn(plan.flow.SOURCE, self.issue("--set", "11B"))
            # Batch 12 shows PREVIEW ONLY until its workers are issued; once
            # ready returns exist in-tree each worker prompts as published.
            ready_12 = [key for key in self.batches[12] if ready(key)]
            if ready_12:
                self.assertIn("Published return on main", self.issue("--set", "12"))
            else:
                self.assertIn("PREVIEW ONLY", self.issue("--set", "12"))
            if ready("11.002"):
                self.assertIn("Published return on main",
                              self.issue("--prompt", "11.002", "--base", "e"*40))
            else:
                self.assertIn("working commit " + "e"*40, self.issue("--prompt", "11.002", "--base", "e"*40))
        final = {max(self.batches): "f"*40}
        with isolated_reports(), patch.object(plan, "working_products", return_value=final):
            with self.assertRaisesRegex(ValueError, "verified cleanup"):
                self.issue("--next")
            with patch.object(plan, "confirm_previous"):
                for incomplete in ({}, {max(self.batches): "a"*40}):
                    with patch.object(plan, "handoffs", return_value=incomplete):
                        self.assertIn("Stop for outstanding qualification", self.issue("--next", "--live"))
                with patch.object(plan, "handoffs", return_value=final):
                    self.assertIn("End of plan", self.issue("--next", "--live"))
        for bad in ("0", "010B", "9B", "11b", "68B", "11B.001", "11.001"):
            with self.assertRaises(ValueError):
                self.issue("--set", bad)
        for bad in ("10B.002", "67B", "10B.01"):
            with self.assertRaises(ValueError):
                self.issue("--context", bad)

    def test_empty_templates_and_bad_proofs_are_refused(self):
        head = "b"*40
        for n in self.batches:
            data = cycle.template(n, self.jobs, self.batches)
            with self.assertRaises(ValueError):
                cycle.validate(n, data, self.jobs, self.batches, cycle.START, lambda *_: True)
        for change in (lambda x: x.update(reviewer=" Builder "),
                       lambda x: x.update(product="main"),
                       lambda x: x.update(checks_passed=1),
                       lambda x: x.update(base="a"*40),
                       lambda x: x.update(review_url="file:///tmp/fake"),
                       lambda x: x["jobs"].pop(self.batches[10][-1]),
                       lambda x: x["jobs"][self.batches[10][1]].update(passed=False),
                       lambda x: x["jobs"][self.batches[10][1]].update(observed=" "),
                       lambda x: x["package"].update(sha256="bad"),
                       lambda x: x["package"].update(built_from=cycle.START)):
            data = self.sample(10, cycle.START, head)
            change(data)
            with self.assertRaises(ValueError):
                cycle.validate(10, data, self.jobs, self.batches, cycle.START, lambda *_: True)
        with self.assertRaises(ValueError):
            cycle.validate(10, self.sample(10, cycle.START, head), self.jobs, self.batches,
                           cycle.START, lambda *_: False)

    def test_continuity_to_last_set_and_frozen_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            previous = cycle.START
            for n in self.batches:
                path = root / cycle.report_path(n)
                path.parent.mkdir(parents=True)
                head = f"{n:040x}"
                data = self.sample(n, previous, head)
                path.write_text(json.dumps(data))
                previous = head
            read = lambda: cycle.history(root, self.jobs, plan.unique, lambda *_: True)
            self.assertIsNone(cycle.route(read(), self.batches))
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
                with self.assertRaisesRegex(ValueError, "Missing docs/reports/10B.001/return.json"):
                    plan.handoffs(self.jobs)
                from scripts.test_returns import sample
                checkpoint = path.with_name("return.json")
                checkpoint.write_text(json.dumps(sample("10B.001", base, product)))
                git("add", str(checkpoint))
                self.assertEqual(plan.handoffs(self.jobs), {10: product})
                git("add", cycle.report_path(10))
                git("update-ref", "refs/remotes/origin/main", commit("receipt"))
                self.assertEqual(plan.handoffs(self.jobs, True), {10: product})
                path.write_text("{}")
                with self.assertRaisesRegex(ValueError, "Unpublished"):
                    plan.handoffs(self.jobs, True)


if __name__ == "__main__":
    unittest.main()
