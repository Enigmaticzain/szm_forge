"""Offline tests for reports, PR events, older worktrees and release safeguards."""
import contextlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import claims, plan, returns


def sample(task, base, tested):
    row = returns.template(task, base, tested)
    row.update({key: "Documented in local test fixture" for key in returns.TEXT})
    row.update(status="ready", checks=[dict(command="measure", expected="5 mm",
                                            observed="5 mm, exit 0", result="pass")])
    return row

_OWNERSHIP = []


def setUpModule():
    """Plan commands read ownership. Give the tests an empty local ledger, never the one on GitHub."""
    folder = tempfile.TemporaryDirectory()
    env = patch.dict(os.environ, SZM_OWNERSHIP_BACKEND="file", SZM_OWNERSHIP_FILE=str(Path(folder.name) / "c.json"),
                     SZM_OWNERSHIP_CREDENTIALS=str(Path(folder.name) / "k.json"))
    env.start()
    _OWNERSHIP.append((env, folder))


def tearDownModule():
    env, folder = _OWNERSHIP.pop()
    env.stop()
    folder.cleanup()


@contextlib.contextmanager
def isolated_reports():
    """Give plan commands an empty docs/reports so published returns cannot change a test."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "docs/reports").mkdir(parents=True)
        (root / plan.REFERENCES).parent.mkdir(parents=True)
        shutil.copy(plan.ROOT / plan.REFERENCES, root / plan.REFERENCES)
        with patch.object(plan, "ROOT", root):
            yield root


class DependencyTests(unittest.TestCase):
    def setUp(self):
        self.bot = dict(id=49699333, login="dependabot[bot]", type="Bot")
        repo = {"full_name": returns.REPO}
        self.pr = dict(user=self.bot, head=dict(repo=repo, sha="a"*40, ref="dependabot/pip/cad_service/x"),
                       base=dict(repo=repo, sha="b"*40, ref="main"))

    def test_identity_cannot_be_inferred_from_a_name(self):
        self.assertTrue(returns.dependabot(self.bot))
        for change in (dict(id=1), dict(login="other"), dict(type="User")):
            self.assertFalse(returns.dependabot({**self.bot, **change}))
        self.pr["head"]["repo"] = {"full_name": "fork/project"}
        with self.assertRaises(ValueError):
            returns.check_dependency_pr(self.pr)

    def test_event_sender_and_human_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "event.json"
            with patch.object(sys, "argv", ["returns.py", "pr", str(event)]):
                event.write_text(json.dumps(dict(pull_request=self.pr, sender={"id": 1})))
                with self.assertRaisesRegex(ValueError, "refresh"):
                    returns.main()
                self.pr.update(user={"id": 1}, title="Bump x", draft=False)
                event.write_text(json.dumps(dict(pull_request=self.pr, sender=self.bot)))
                with self.assertRaisesRegex(ValueError, "title"):
                    returns.main()

    def test_reject_mixed_or_missing_paths(self):
        for paths in ("", "cad_service/requirements.txt\0scripts/returns.py\0",
                      "cad_service/requirements.txt\0ai_service/requirements/base.txt\0"):
            with patch.object(returns, "git", side_effect=["c"*40, paths]):
                with self.assertRaisesRegex(ValueError, "directory"):
                    returns.check_dependency_pr(self.pr)

    def test_same_repo_bot_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "event.json"
            event.write_text(json.dumps(dict(pull_request=self.pr, sender=self.bot)))
            changes = ["c"*40, "cad_service/requirements.txt", "100644 blob a", "pkg==1.2",
                       "100644 blob b", "pkg==1.3"]
            with patch.object(sys, "argv", ["returns.py", "pr", str(event)]), \
                    patch.object(returns, "git", side_effect=changes), patch.object(returns, "check_pr") as human:
                returns.main()
                human.assert_not_called()

    def test_regular_files_only(self):
        for mode in ["", "120000 blob a", "100755 blob a"]:
            with patch.object(returns, "git", side_effect=["c"*40, "cad_service/requirements.txt", mode]):
                with self.assertRaisesRegex(ValueError, "regular"):
                    returns.check_dependency_pr(self.pr)

    def test_only_pinned_actions(self):
        path = ".github/workflows/build.yml"
        ref = "  - uses: actions/checkout@"
        old = ref + "a"*40
        returns.dependency_edit("github_actions", path, old, ref + "b"*40)
        for new in (ref + "main", old + "\n  - run: echo hello", old.replace("actions/", "other/")):
            with self.assertRaises(ValueError):
                returns.dependency_edit("github_actions", path, old, new)

    def test_manifest_boundaries(self):
        returns.dependency_edit("pip", "requirements.txt", "foo==1.0", "foo==1.1")
        with self.assertRaises(ValueError):
            returns.dependency_edit("pip", "requirements.txt", "foo==1.0", "other==1.0")
        old = '{"dependencies":{"x":"1.2.3"}}'
        returns.dependency_edit("npm_and_yarn", "package.json", old, old.replace("1.2.3", "1.2.4"))
        for new in ('{"scripts":{"preinstall":"x"}}', old.replace("1.2.3", "file:local"),
                    '{"dependencies":{},"dependencies":{}}'):
            with self.assertRaises(ValueError):
                returns.dependency_edit("npm_and_yarn", "package.json", old, new)


class ReportTests(unittest.TestCase):
    def test_reject_traversal_duplicate_and_incomplete(self):
        for key in ("../escape", "/tmp", "11/001", "11.1", "ops-x/y"):
            with self.assertRaises(ValueError):
                returns.path(key)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            returns.parse('{"task": "11.001", "task": "11.002"}')
        data = sample("11.001", "a"*40, "b"*40)
        for patch_data in ({"task": "11.002"}, {"resume": ""}, {"checks": []}, {"base": "0"*40}):
            with self.assertRaises(ValueError):
                returns.validate({**data, **patch_data}, "11.001")
        for result in ("fail", "skip", "not-run", "unknown"):
            data["checks"][0]["result"] = result
            with self.assertRaises(ValueError):
                returns.validate(data, "11.001")

    def test_only_briefed_reviewer_rows_may_wait_for_the_reviewer(self):
        criteria = returns.checklist("11.002")
        row = sample("11.002", "a"*40, "b"*40)
        row["checks"] = [dict(c, command="run", observed="ok", result="pass") for c in returns.rows_for(criteria)]
        review = next(c for c in row["checks"] if c["expected"].startswith("[C2] A different reviewer"))
        review.update(command="independent replay", observed="not run by the author", result="not-run")
        returns.validate(row, "11.002", ready=True)
        returns.coverage(row, criteria)
        self.assertEqual(returns.pending_review(row), ["C2"])
        for result in ("fail", "skip"):
            review["result"] = result
            with self.assertRaises(ValueError):
                returns.validate(row, "11.002", ready=True)
                returns.coverage(row, criteria)
        review["result"] = "not-run"
        # A reworded row cannot borrow the exemption, and neither can any other requirement.
        briefed, review["expected"] = review["expected"], "[C2] A different reviewer skims the diff."
        with self.assertRaisesRegex(ValueError, "skipped"):
            returns.coverage(row, criteria)
        review["expected"] = briefed
        row["checks"][0]["result"] = "not-run"
        with self.assertRaisesRegex(ValueError, "unrun"):
            returns.validate(row, "11.002", ready=True)
        row["checks"][0]["result"] = "pass"
        with self.assertRaisesRegex(ValueError, "unrun"):
            returns.validate(dict(row, task="ops-demo"), "ops-demo", ready=True)

    def test_ready_workers_required_after_transition(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = "a"*40
            workers = ["11.001", "11.002"]
            for key in ("11B.001", *workers):
                with self.assertRaisesRegex(ValueError, key):
                    returns.require_batch(root, 11, workers, base, False)
                file = root / returns.path(key)
                file.parent.mkdir(parents=True)
                file.write_text(json.dumps(sample(key, base, "b"*40)))
            returns.require_batch(root, 11, workers, base, False)
            with self.assertRaisesRegex(ValueError, "batch input"):
                returns.require_batch(root, 11, workers, "f"*40, False)
            bad = sample("11.002", base, "b"*40)
            bad["status"] = "blocked"
            file.write_text(json.dumps(bad))
            with self.assertRaisesRegex(ValueError, "unfinished"):
                returns.require_batch(root, 11, workers, base, False)

    def test_live_board_finds_legacy_and_duplicate_submissions(self):
        rows = [[1, "docs: 10B.001 laptop replay", "a"*40, "URL1"],
                [2, "[10B.001] Resume", "b"*40, "URL2"],
                [3, "[ops-example] Maintenance", "c"*40, "URL3"]]
        with patch.object(subprocess, "check_output", return_value="\n".join(map(json.dumps, rows))):
            result = returns.pull_requests()
        self.assertEqual([pr[0] for pr in result["10B.001"]], [1, 2])
        self.assertEqual(result["ops-example"][0][-1], "URL3")

    def test_workflow_on_an_isolated_product(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

            def commit(file):
                git("add", "--", str(file))
                git("-c", "user.name=Fixture", "-c", "user.email=test@example.org", "commit", "-qm", "fixture")
                return git("rev-parse", "HEAD")

            def run(*args, error=None):
                result = subprocess.run([sys.executable, "-I", "-B", str(Path(returns.__file__).resolve()),
                                         *args], cwd=root, text=True, capture_output=True)
                if error:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(error, result.stderr)
                else:
                    self.assertEqual(result.returncode, 0, result.stderr)

            git("init", "-q")
            task = "11.004"
            brief = root / "agent_plans/sets/11/11.004.md"
            brief.parent.mkdir(parents=True)
            brief.write_text((plan.PLAN / "sets/11/11.004.md").read_text())
            base = commit(brief)
            run("new", task, "--base", base)
            file = root / returns.path(task)
            blank = file.read_bytes()
            run("new", task, "--base", base, error="File exists")
            self.assertEqual(file.read_bytes(), blank)
            source = root / "work"
            source.write_text("change")
            head = commit(source)
            event = root / "event.json"
            branch = git("symbolic-ref", "--short", "HEAD")
            owner = claims.open_manager(root)
            owner.claim(task, session_id="me", holder="me", branch=branch)

            def check(sha, draft, title="[11.004] Resume", error=None):
                event.write_text(json.dumps({"pull_request": dict(base=dict(sha=base), head=dict(sha=sha, ref=branch),
                                                                  title=title, draft=draft)}))
                run("pr", str(event), error=error)

            check(head, True, error="Commit docs/reports")
            row = sample(task, base, head)
            row["status"] = "blocked"
            row["checks"][0]["result"] = "not-run"
            file.write_text(json.dumps(row))
            point = commit(file)
            check(point, True)
            check(point, False, error="unfinished")
            check(point, True, title="missing", error="title")
            check(point, True, title="[ops-fake] Other", error="Commit docs/reports")
            row = sample(task, base, head)
            file.write_text(json.dumps(row))
            run("stamp", task, error="needs passing evidence")
            for item in json.loads(blank)["checks"]:
                row["checks"].append(dict(item, result="pass", command="replay", observed="measured 5 mm"))
            file.write_text(json.dumps(row))
            run("stamp", task)
            owner.release(task, session_id="me")
            run("check", task)
            check(commit(file), False)
            source.write_text("untested edits")
            check(commit(source), False, error="Retest")
            row = dict(sample(task, base, "d"*40), status="blocked")
            file.write_text(json.dumps(row))
            run("check", task, error="Fetch history")

    def test_published_returns_are_compared_with_main_in_one_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workers = [f"11.{i:03}" for i in range(1, 25)]
            base = "a"*40

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

            git("init", "-q")
            git("config", "user.name", "Fixture")
            git("config", "user.email", "test@example.org")
            for key in ("11B.001", *workers):
                file = root / returns.path(key)
                file.parent.mkdir(parents=True)
                file.write_text(json.dumps(sample(key, base, "b"*40)))
            git("add", "--all")
            git("commit", "-qm", "fixture")
            git("update-ref", "refs/remotes/origin/main", "HEAD")
            real, calls = subprocess.run, []

            def counted(command, **kwargs):
                calls.append(command)
                return real(command, **kwargs)

            with patch.object(subprocess, "run", side_effect=counted):
                returns.require_batch(root, 11, workers, base, True)
            self.assertEqual(calls, [["git", "cat-file", "--batch"]])
            file = root / returns.path("11.007")
            published = file.read_bytes()
            for altered in (published + b"\n", published.replace(b'"ready"', b'"ready" ')):
                file.write_bytes(altered)
                with self.assertRaisesRegex(ValueError, "Unpublished 11.007"):
                    returns.require_batch(root, 11, workers, base, True)
            file.write_bytes(published)
            git("rm", "-q", "--cached", str(returns.path("11.009")))
            git("commit", "-qm", "unpublish")
            git("update-ref", "refs/remotes/origin/main", "HEAD")
            with self.assertRaisesRegex(ValueError, "Unpublished 11.009"):
                returns.require_batch(root, 11, workers, base, True)
            git("update-ref", "-d", "refs/remotes/origin/main")
            with self.assertRaisesRegex(ValueError, "Unpublished 11B.001"):
                returns.require_batch(root, 11, workers, base, True)

    def test_numbering_focus_and_worker_location(self):
        jobs, record = plan.load()
        batches = plan.cycle.execution_batches(jobs)
        index = plan.render(jobs, record)
        self.assertIn("--close 57", index)
        self.assertNotIn("--close 67", index)
        self.assertNotIn("(#sets)", index)
        self.assertNotRegex(index, r"\{[a-z_]+\.\w+\(", "An f-string lost its f prefix")
        self.assertNotIn("docs/reports/10B.001/handoff.json", jobs["11.001"].scope)
        self.assertEqual(plan.cycle.location("11.002"), "Repository agent")
        self.assertEqual(plan.cycle.location("11.023"), plan.cycle.LAPTOP)
        both = plan.cycle.batch_location(44, jobs, batches)
        for label in plan.cycle.DEVICE_GROUPS.values():
            self.assertIn(label, both)
        for n, marker in [(11, "bolted plate"), (53, "every open and closed defect"), (54, "sealed inputs")]:
            self.assertIn(marker, plan.cycle.batch_focus(n, jobs, batches))
        for n, keys in batches.items():
            for key in keys:
                self.assertIn(f"docs/reports/{key}/return.json", jobs[key].text)
                self.assertIn(f"execution batch {n}.", jobs[key].text)
            self.assertIn(f"docs/reports/{n}B.001/return.json", plan.cycle.card(n, jobs, batches))


class ReceivingInputTests(unittest.TestCase):
    """Read immutable Git objects through alternates. Never write to a real ref or ledger."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.main = "ff73ca64526cb29b796ae9584efe8f7393f80638"
        self.issued = returns.SET13_INPUT
        self.base = returns.SET13_PUBLICATION
        self.git("init", "-q")
        objects = returns.git("rev-parse", "--path-format=absolute", "--git-path", "objects",
                              cwd=Path(__file__).resolve().parents[1])
        (self.root / ".git/objects/info/alternates").write_text(objects + "\n")
        self.publish(self.main)
        self.pin_reports()
        self.row = returns.parse(self.git("show", f"{self.main}:{returns.path('13.001')}"))
        self.gate = sample("13B.001", self.issued, self.main)

    def pin_reports(self):
        # Only the two reports are needed in the temporary index, not the vendor tree.
        for key, blob in returns.SET13_REPORTS.items():
            self.git("update-index", "--add", "--cacheinfo", "100644", blob, str(returns.path(key)))

    def git(self, *args, text=None):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args],
            cwd=self.root, text=True, input=text).rstrip("\n")

    def publish(self, sha):
        self.git("update-ref", "refs/remotes/origin/main", sha)

    def commit(self, parent, *other):
        args = [a for rev in (parent, *other) for a in ("-p", rev)]
        return self.git("commit-tree", self.git("write-tree"), "-m", "fixture", *args)

    def write(self, name, text):
        blob = self.git("hash-object", "-w", "--stdin", text=text)
        self.git("update-index", "--add", "--cacheinfo", "100644", blob, str(name))
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def test_dispatch_and_carried_match_at_published_worker(self):
        from scripts import dispatch
        for task in ("13.001", "13.002", "13.003", "13B.001", "14.001"):
            expected = task in ("13.001", "13.003")
            self.assertEqual(dispatch.base_accepted(self.issued, self.base, self.root, task=task), expected)
            self.assertEqual(returns.worker_input(dict(self.row, task=task), self.issued, self.root), expected)
        returns.carried(self.gate, self.row, self.root)
        for gate, row in [(dict(self.gate, task="14B.001"), self.row),
                          (dict(self.gate, base=self.base), self.row),
                          (self.gate, dict(self.row, tested=self.main)),
                          (self.gate, dict(self.row, summary="substitution")),
                          (self.gate, dict(self.row, base=self.issued))]:
            with self.assertRaises(ValueError):
                returns.carried(gate, row, self.root)

    def test_lineage_and_changed_paths(self):
        other = self.commit(self.base)
        self.write("docs/reports/other/return.json", "{}")
        extra = self.commit(other)
        self.write("product", "product change")
        changed = self.commit(extra)
        self.publish(changed)
        for candidate in (other, extra, changed, self.main, "e"*40):
            self.assertFalse(returns.worker_input(dict(self.row, base=candidate), self.issued, self.root))
        self.assertFalse(returns.worker_input(self.row, self.main, self.root))
        self.publish(self.issued)
        self.assertFalse(returns.worker_input(self.row, self.issued, self.root))
        self.publish(self.main)
        self.git("replace", self.base, changed)
        self.assertFalse(returns.worker_input(self.row, self.issued, self.root))

    def test_substitution_in_receiving_tree_or_main(self):
        for task in ("12B.001", "13.001"):
            self.pin_reports()
            self.write(returns.path(task), "{}")
            changed = self.commit(self.main)
            with self.assertRaisesRegex(ValueError, "published"):
                returns.carried(dict(self.gate, tested=changed), self.row, self.root)
            self.publish(changed)
            with self.assertRaises(ValueError):
                returns.carried(self.gate, self.row, self.root)
            self.publish(self.main)

    def test_combined_published_and_local_batch(self):
        workers = ("13.001", "13.002", "13.003")
        file = returns.path(workers[0])
        self.write(file, self.git("show", f"{self.main}:{file}") + "\n")
        rows = {key:sample(key, base, self.main)
                for key, base in zip(workers[1:], (self.issued, self.base))}
        for key, row in rows.items():
            self.write(returns.path(key), json.dumps(row))
        gate = dict(self.gate, tested=self.commit(self.main))
        self.write(returns.path("13B.001"), json.dumps(gate))
        self.publish(self.commit(gate["tested"]))
        with self.assertRaisesRegex(ValueError, "receiving history"):
            returns.require_batch(self.root, 13, workers, self.issued, False)
        self.git("update-ref", "HEAD", gate["tested"])
        for published in (False, True):
            returns.require_batch(self.root, 13, workers, self.issued, published)
        for key, bad in [("13.001", dict(self.row, owner="other")),
                         ("13.002", dict(rows["13.002"], base=self.base)),
                         ("13.003", dict(rows["13.003"], tested=self.issued)),
                         ("13B.001", dict(gate, base=self.base))]:
            target = self.root / returns.path(key)
            before = target.read_bytes()
            target.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                returns.require_batch(self.root, 13, workers, self.issued, False)
            target.write_bytes(before)

    def test_worker_must_reach_combined_revision(self):
        other = self.commit(self.main)
        row = sample("13.003", self.base, other)
        self.write(returns.path("13.003"), json.dumps(row))
        with self.assertRaisesRegex(ValueError, "tested history"):
            returns.carried(dict(self.gate, tested=self.commit(self.main)), row, self.root)
        returns.carried(dict(self.gate, tested=self.commit(other)), row, self.root)


if __name__ == "__main__":
    unittest.main()
