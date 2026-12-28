"""Exercise working dispatch without accepting any real evidence or launching agents."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import dispatch, plan, returns
from scripts.test_returns import isolated_reports, sample


class DispatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs, cls.record = plan.load()
        cls.batches = plan.cycle.execution_batches(cls.jobs)

    def test_missing_or_unrelated_pin_is_not_silently_substituted(self):
        for ok in ([False], [True, False]):
            with self.assertRaisesRegex(ValueError, "history"):
                dispatch.anchor(lambda *_: ok.pop(0))

    def test_all_workers_run_then_review_blockers(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            sources = {10: dispatch.SOURCE}
            batch = self.batches[11]
            for key in batch:
                stage, tasks, _ = dispatch.next_work(root, self.batches, sources)
                self.assertEqual(stage, "11")
                self.assertIn(key, tasks)
                file = root / returns.path(key)
                file.parent.mkdir(parents=True)
                data = sample(key, dispatch.SOURCE, "a"*40)
                if key == "11.001":
                    data["status"] = "blocked"
                file.write_text(json.dumps(data))
            stage, tasks, matrix = dispatch.next_work(root, self.batches, sources)
            self.assertEqual((stage, tasks), ("11B", ["11B.001"]))
            self.assertEqual(matrix["11.001"]["state"], "blocked")
            self.assertNotIn("11B.001", self.record["accepted"])
            self.assertEqual(dispatch.working(root, self.batches, lambda *_: True), sources)

    def test_base_ahead_only_by_reports_is_not_wrong_base(self):
        # 13.003 regression: issued==tested commit, worker branched from the
        # B merge commit on main whose only diff is the B return file.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def git(*args):
                subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

            git("init", "-q")
            git("config", "user.email", "t@example.com")
            git("config", "user.name", "t")
            (root / "code.txt").write_text("v1\n")
            git("add", ".")
            git("commit", "-qm", "issued")
            issued = subprocess.check_output(
                ["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
            report = root / "docs/reports/12B.001"
            report.mkdir(parents=True)
            (report / "return.json").write_text("{}\n")
            git("add", ".")
            git("commit", "-qm", "report-only integration commit")
            merged = subprocess.check_output(
                ["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
            git("update-ref", "refs/remotes/origin/main", merged)
            self.assertTrue(dispatch.base_accepted(issued, merged, root))
            # A code change after the issued commit is not a report-only base.
            (root / "code.txt").write_text("v2\n")
            git("add", ".")
            git("commit", "-qm", "code change")
            code_base = subprocess.check_output(
                ["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
            git("update-ref", "refs/remotes/origin/main", code_base)
            self.assertFalse(dispatch.base_accepted(issued, code_base, root))
            # Unrelated history and missing history fail closed.
            self.assertFalse(dispatch.base_accepted(issued, "f" * 40, root))
            self.assertFalse(dispatch.base_accepted(issued, merged, root / "missing"))
            # Snapshot treats a ready local return on the merge base as published.
            key = "11.001"
            file = root / returns.path(key)
            file.parent.mkdir(parents=True, exist_ok=True)
            data = sample(key, merged, merged)
            file.write_text(json.dumps(data))
            rows = dispatch.snapshot(root, 11, [key], issued)
            self.assertEqual(rows[key]["state"], "published")

    def test_claimed_assignments_are_not_reissued(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            keys = self.batches[11]
            _, tasks, rows = dispatch.next_work(root, self.batches, {10: dispatch.SOURCE},
                                                claims=set(keys))
            self.assertEqual(tasks, [])
            self.assertTrue(all(rows[k]["state"] == "claimed" for k in keys))
            _, tasks, _ = dispatch.next_work(root, self.batches, {10: dispatch.SOURCE},
                                             claims={keys[0]})
            self.assertNotIn(keys[0], tasks)
            self.assertEqual(len(tasks), len(keys) - 1)

    def test_open_pr_matrix_never_approves_a_candidate(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            keys = self.batches[11]
            prs = {k: [(101, "a"*40, "url")] for k in keys}
            with patch.object(returns, "pull_requests", return_value=prs), \
                    patch.object(dispatch, "remote_status", return_value="ready"):
                step, _, rows = dispatch.next_work(root, self.batches, {10: dispatch.SOURCE}, live=True)
                self.assertEqual(step, "11B")
                prs[keys[1]].append((102, "b"*40, "url"))
                step, todo, rows = dispatch.next_work(root, self.batches, {10: dispatch.SOURCE}, live=True)
                self.assertEqual((step, todo), ("11", [keys[1]]))
                self.assertEqual(rows[keys[1]]["state"], "reconcile")
            with patch.object(returns, "pull_requests", side_effect=OSError("offline")):
                self.assertEqual(dispatch.next_work(root, self.batches, {10: dispatch.SOURCE},
                                                    live=True)[1], keys)

    def test_published_integrator_automatically_issues_12_without_formal_receipt(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

            def commit(name):
                git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                    "commit", "--allow-empty", "-qm", name)
                return git("rev-parse", "HEAD")

            def ok(*args):
                return subprocess.run(["git", *args], cwd=root, capture_output=True).returncode == 0

            git("init", "-q")
            package, source = commit("archive"), commit("source")
            git("update-ref", "refs/remotes/origin/main", source)
            with patch.object(dispatch, "SOURCE", source), patch.object(dispatch, "ARCHIVE", package):
                for key in self.batches[11]:
                    file = root / returns.path(key)
                    file.parent.mkdir(parents=True)
                    file.write_text(json.dumps(sample(key, source, source)))
                    git("add", str(file))
                tested = commit("combined")
                file = root / returns.path("11B.001")
                file.parent.mkdir(parents=True)
                data = sample("11B.001", source, tested)
                file.write_text(json.dumps(data))
                git("add", str(file))
                published = commit("ready")
                with self.assertRaisesRegex(ValueError, "tested descendant"):
                    dispatch.working(root, self.batches, ok)
                git("update-ref", "refs/remotes/origin/main", published)
                trail = dispatch.working(root, self.batches, ok)
                self.assertEqual(trail, {10: source, 11: tested})
                self.assertEqual(dispatch.next_work(root, self.batches, trail)[0], "12")
                # No receipt was fabricated or needed to reach Set 12.
                self.assertFalse(list(root.rglob("handoff.json")))
                for key in self.batches[12]:
                    self.assertEqual(plan.context_packet(key, self.jobs, self.record,
                                                        products=trail)["product_sha"], tested)
                evidence = file.with_name("draft.json")
                evidence.write_text("{}")
                git("add", str(evidence))
                later = commit("separate review evidence")
                git("update-ref", "refs/remotes/origin/main", later)
                self.assertEqual(dispatch.working(root, self.batches, ok), trail)
                data["base"] = package
                file.write_text(json.dumps(data))
                with self.assertRaisesRegex(ValueError, "issued base"):
                    dispatch.working(root, self.batches, ok)
                data["base"] = source
                data["status"] = "blocked"
                file.write_text(json.dumps(data))
                self.assertEqual(dispatch.working(root, self.batches, ok), {10: source})

    def test_board_works_when_github_is_unavailable(self):
        import contextlib
        import io
        buf = io.StringIO()
        with isolated_reports(), patch.object(returns, "pull_requests", side_effect=OSError("offline")), \
                patch.object(plan, "verify_checkout"), \
                patch.object(plan, "working_products", return_value={10: dispatch.SOURCE}), \
                contextlib.redirect_stdout(buf):
            returns.board(None, True)
            # Compute the expectation under the SAME isolation the board saw
            # (plan.ROOT patched to the empty temp tree). Reading the real
            # checkout after the context exits made this test depend on how
            # much of batch 11 happened to be published on main that day.
            def ready(key):
                path = plan.ROOT / plan.returns.path(key)
                return path.is_file() and plan.returns.validate(
                    plan.returns.parse(path.read_bytes()), key)["status"] == "ready"
            workers = [f"11.{i:03d}" for i in range(1, 25)]
            expected = "Next: 11B." if all(ready(key) for key in workers) else "Next: 11."
        self.assertIn(expected, buf.getvalue())
        self.assertIn("Local reports only", buf.getvalue())

    def test_bundle_has_one_prompt_per_active_worker_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            items = ["11.001", "11.002"]
            dispatch.export(root, "11", items, {}, dispatch.SOURCE, ["a", "b"])
            self.assertEqual((root / "11.002.md").read_text().strip(), "b")
            self.assertEqual(json.loads((root / "status.json").read_text())["assignments"], items)
            with self.assertRaisesRegex(ValueError, "empty"):
                dispatch.export(root, "11", items, {}, dispatch.SOURCE, ["c", "d"])


if __name__ == "__main__":
    unittest.main()
