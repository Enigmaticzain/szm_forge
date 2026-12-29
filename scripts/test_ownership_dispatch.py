"""Ownership inside the real dispatch path: next, set, launch, resume, report, integrate and complete."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from scripts import claims, dispatch, finish, plan, returns
from scripts.test_ownership import Remote, clean_env, git
from scripts.test_returns import isolated_reports, sample

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {10: dispatch.SOURCE}
# Runs the real plan.py command line. Only the checkout comparison with main, the product history and
# the open PR list are replaced, because a PR branch and an isolated test cannot provide them.
DRIVER = """
import shutil, sys, tempfile
from pathlib import Path
from unittest.mock import patch
from scripts import claims, dispatch, plan, returns
# Isolate docs/reports (empty temp tree) exactly like isolated_reports():
# the race under test is over claims, not over whether main has since
# published batch-11 returns (which would make 11.004 "not issued now").
_root = Path(tempfile.mkdtemp())
(_root / "docs/reports").mkdir(parents=True)
_ref = _root / plan.REFERENCES
_ref.parent.mkdir(parents=True, exist_ok=True)
shutil.copy(plan.ROOT / plan.REFERENCES, _ref)
with patch.object(plan, "ROOT", _root), patch.object(plan, "verify_checkout"), patch.object(returns, "pull_requests", return_value={}), \
        patch.object(plan, "working_products", return_value={10: dispatch.SOURCE}):
    try:
        plan.main()
    except claims.ClaimError as exc:
        print(exc, file=sys.stderr)
        sys.exit(exc.exit_code)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        sys.exit(2)
"""


class NextWorkTests(unittest.TestCase):
    """The rule itself, without a store."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def publish(self, key, **changes):
        file = self.root / returns.path(key)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(dict(sample(key, dispatch.SOURCE, "a" * 40), **changes)))

    def step(self, keys, held, **kw):
        return dispatch.next_work(self.root, {11: keys}, SOURCES, claims=held, **kw)

    def test_active_worker_beside_published_work_keeps_the_batch_open(self):
        self.publish("11.001")
        label, issued, rows = self.step(["11.001", "11.002"], {"11.002"})
        self.assertEqual((label, issued), ("11", []))
        self.assertEqual({k: r["state"] for k, r in rows.items()}, {"11.001": "published", "11.002": "claimed"})
        self.assertEqual(self.step(["11.001", "11.002"], set())[:2], ("11", ["11.002"]))
        self.publish("11.002")
        # A published return no longer depends on its claim being closed.
        self.assertEqual(self.step(["11.001", "11.002"], {"11.002"})[:2], ("11B", ["11B.001"]))

    def test_blocked_and_ready_reports_do_not_hide_an_active_worker(self):
        self.publish("11.001", status="blocked")
        self.publish("11.002")
        keys = ["11.001", "11.002", "11.003"]
        self.assertEqual(self.step(keys, {"11.003"})[:2], ("11", ["11.001"]))
        self.assertEqual(self.step(keys, {"11.001", "11.003"})[:2], ("11", []))
        with patch.object(returns, "pull_requests", return_value={"11.003": [(7, "b" * 40, "url")]}), \
                patch.object(dispatch, "remote_status", return_value="ready"):
            label, issued, rows = self.step(keys, {"11.003"}, live=True)
            self.assertEqual((label, issued), ("11", ["11.001"]))
            self.assertEqual((rows["11.003"]["state"], rows["11.003"]["reported"]), ("claimed", "ready"))
            self.assertEqual(self.step(keys, set(), live=True)[0], "11B")

    def test_claimed_integration_is_not_issued_twice(self):
        self.publish("11.001")
        for live in (False, True):
            with patch.object(returns, "pull_requests", return_value={}):
                label, issued, rows = self.step(["11.001"], {"11B.001"}, live=live)
            self.assertEqual((label, issued, rows["11B.001"]["state"]), ("11B", [], "claimed"))
        last = dispatch.next_work(self.root, {11: ["11.001"]}, {11: "f" * 40}, claims={"11B.001"})
        self.assertEqual(last[:2], ("11B", []))


class PlanCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.remote = Remote(tmp.name)
        self.folder = Path(tmp.name)
        env = patch.dict(os.environ, clean_env(SZM_OWNERSHIP_REMOTE=str(self.remote.bare),
                                               SZM_OWNERSHIP_CREDENTIALS=str(self.folder / "me.json")), clear=True)
        env.start()
        self.addCleanup(env.stop)

    def other(self, name="other", **kw):
        """An agent on another machine."""
        kw.setdefault("clock_grace", claims.CLOCK_GRACE)
        return claims.ClaimManager(claims.GitStore(str(self.remote.bare)),
                                   keyring=claims.FileKeyring(self.folder / f"{name}.json"), **kw)

    def plan(self, *args, prs=None, status="working"):
        out = io.StringIO()
        with patch.object(plan, "verify_checkout"), patch.object(plan, "working_products", return_value=SOURCES), \
                patch.object(returns, "pull_requests", return_value=prs or {}), \
                patch.object(dispatch, "remote_status", return_value=status), \
                patch("sys.argv", ["plan.py", *args]), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(io.StringIO()):
            plan.main()
        return out.getvalue()


class PlanDispatchTests(PlanCase):
    def test_normal_commands_do_not_issue_claimed_work(self):
        self.other().claim("11.001", session_id="far", holder="agent-far", branch="arena/far")
        with isolated_reports():
            for args in (["--next"], ["--next", "--live"], ["--set", "11"]):
                text = self.plan(*args)
                self.assertNotIn("Work only on SZM Forge 11.001 ", text)
                self.assertEqual(text.count("Work only on SZM Forge 11."), 23, args)
                self.assertEqual(text.count("11.001 is claimed by agent-far, session far"), 1, args)
            for args in (["--prompt", "11.001"], ["--resume", "11.001", "--live"]):
                with self.assertRaisesRegex(ValueError, "claimed by agent-far.*claims.py transfer"):
                    self.plan(*args)

    def test_whole_batch_claimed_reports_owners_and_exports_no_prompt(self):
        for i, key in enumerate(plan.set_keys(11, plan.read_jobs())):
            self.other().claim(key, session_id=f"s{i}", holder=f"agent-{i}", branch=f"b{i}")
        with isolated_reports():
            text = self.plan("--next", "--live", "--bundle", str(self.folder / "packet"))
        self.assertIn("Do not start their work or the integration", text)
        self.assertNotIn("Work only on", text)
        self.assertEqual(sorted(p.name for p in (self.folder / "packet").iterdir()), ["README.md", "status.json"])
        packet = "".join(p.read_text() for p in (self.folder / "packet").iterdir())
        self.assertIn("agent-3", packet)
        self.assertNotRegex(packet, "verifier|sha256:|token")

    def test_dispatch_stops_when_ownership_cannot_be_read(self):
        with patch.dict(os.environ, SZM_OWNERSHIP_REMOTE=str(self.folder / "gone.git")), isolated_reports():
            for args in (["--next"], ["--next", "--live"], ["--set", "11"], ["--resume", "11.001"],
                         ["--prompt", "11.001"], ["--launch", "11.001", "--holder", "a", "--branch", "b"]):
                with self.subTest(args=args), self.assertRaises(claims.StoreError):
                    self.plan(*args)
            # The informational board still works, but says that it is not safe to assign from.
            out = io.StringIO()
            with patch.object(plan, "verify_checkout"), patch.object(plan, "working_products", return_value=SOURCES), \
                    contextlib.redirect_stdout(out):
                returns.board(None, False)
            self.assertIn("OWNERSHIP UNKNOWN. Do not assign", out.getvalue())

    def test_launch_reserves_the_brief_scope_then_resume_heartbeat_and_release(self):
        with isolated_reports():
            text = self.plan("--launch", "11.001", "--holder", "me", "--branch", "arena/me")
            self.assertIn("Reserved 11.001 as session", text)
            self.assertIn("Work only on SZM Forge 11.001 ", text)
            record = self.other().get("11.001")
            self.assertEqual((record["holder"], record["base_sha"]), ("me", dispatch.SOURCE))
            self.assertIn("docs/reports/11.001", record["files"])
            for token in json.loads((self.folder / "me.json").read_text()).values():
                self.assertNotIn(token, text)
            # The owner may repeat the launch or resume. Another session may not.
            again = self.plan("--launch", "11.001", "--holder", "me", "--branch", "arena/me")
            self.assertIn(record["session_id"], again)
            self.assertIn("This machine holds 11.001", self.plan("--resume", "11.001"))
            with patch.dict(os.environ, SZM_OWNERSHIP_CREDENTIALS=str(self.folder / "b.json")):
                with self.assertRaises(claims.ClaimConflict):
                    self.plan("--launch", "11.001", "--holder", "b", "--branch", "arena/b")

    def test_whole_batch_can_launch_although_the_plan_shares_some_paths(self):
        jobs = plan.read_jobs()
        with isolated_reports():
            for batch in (11, 12):
                keys = plan.set_keys(batch, jobs)
                with patch.dict(os.environ, SZM_OWNERSHIP_BACKEND="file",
                                SZM_OWNERSHIP_FILE=str(self.folder / f"batch{batch}.json")):
                    manager = claims.open_manager(ROOT)
                    for key in keys:
                        files, exclusive = plan.claim_terms(key, jobs)
                        self.assertEqual(exclusive, (f"{batch}B.001",))
                        manager.claim(key, holder=key, branch=key, files=[*files, f"docs/reports/{key}"],
                                      exclusive_with=exclusive)
                    self.assertEqual(len(manager.active_assignments()), len(keys))
                    files, exclusive = plan.claim_terms(f"{batch}B.001", jobs)
                    self.assertEqual(set(exclusive), set(keys))
                    with self.assertRaises(claims.ClaimConflict):
                        manager.claim(f"{batch}B.001", holder="i", branch="i", files=files, exclusive_with=exclusive)

    def test_launch_refuses_published_later_and_finished_work(self):
        with isolated_reports() as root:
            file = root / returns.path("11.002")
            file.parent.mkdir()
            file.write_text(json.dumps(sample("11.002", dispatch.SOURCE, "a" * 40)))
            for key, prs, status in (("11.002", {}, ""), ("12.001", {}, ""), ("11B.001", {}, ""),
                                     ("11.003", {"11.003": [(5, "c" * 40, "url")]}, "ready")):
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, "not issued now|Unknown"):
                    self.plan("--launch", key, "--holder", "me", "--branch", "b", prs=prs, status=status)
        self.assertEqual(self.other().store.all(), {})

    def test_recovery_of_an_abandoned_claim_continues_the_same_pr(self):
        clock = time.time() - 10_000
        self.other(clock=lambda: clock).claim("11.001", session_id="gone", holder="agent-gone", branch="arena/gone")
        prs = {"11.001": [returns.PullRequest(77, "d" * 40, "url", "arena/gone", returns.REPO,
                                               "main", True, "[11.001] Resume")]}
        with isolated_reports():
            self.assertIn("Work only on SZM Forge 11.001 ", self.plan("--next", "--live", prs=prs))
            text = self.plan("--launch", "11.001", "--holder", "me", "--branch", "arena/gone", prs=prs)
        self.assertIn("pull/77", text)
        self.assertEqual(self.other().get("11.001")["branch"], "arena/gone")
        self.assertEqual(self.other().get("11.001")["pr_number"], 77)
        with self.assertRaisesRegex(claims.ClaimError, "stale owner"):
            self.other().heartbeat("11.001", session_id="gone")

    def test_ambiguous_or_unidentified_pr_never_reserves_work(self):
        def pr(n, source=returns.REPO):
            return returns.PullRequest(n, "c" * 40, "url", "arena/a", source, "main", True, "[11.001] Task")

        with isolated_reports():
            for pulls, reason in (([pr(1), pr(2)], "Reconcile"), ([pr(1, "other/fork")], "fork"),
                                  ([returns.PullRequest(1, "c" * 40, "url")], "identity")):
                with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                    self.plan("--launch", "11.001", "--holder", "me", "--branch", "arena/a",
                              prs={"11.001": pulls})
        self.assertEqual(self.other().store.all(), {})

    def test_preserve_prior_branch_and_recheck_for_changes(self):
        pr = returns.PullRequest(77, "a" * 40, "url", "arena/original", returns.REPO,
                                 "main", True, "[11.001] Resume")
        empty = {"prs": []}
        with patch.object(returns, "pull_requests", return_value={}) as discover:
            with self.assertRaisesRegex(ValueError, "temporary task branch"):
                plan.check_launch_branch("11.001", "main", empty, None)
            with self.assertRaisesRegex(ValueError, "current claim"):
                plan.check_launch_branch("11.001", "arena/new", empty, {"branch": pr.branch})
            submitted = dict(empty, submission={"branch": pr.branch})
            with self.assertRaisesRegex(ValueError, "recorded"):
                plan.check_launch_branch("11.001", "arena/new", submitted, None)
            plan.check_launch_branch("11.001", pr.branch, submitted, None)
            discover.return_value = {"11.001": [pr]}
            with self.assertRaisesRegex(ValueError, "already has a PR"):
                plan.check_launch_branch("11.002", pr.branch, empty, None)
            with self.assertRaisesRegex(ValueError, "changed during dispatch"):
                plan.check_launch_branch("11.001", pr.branch, empty, None)

    def test_launch_rechecks_github_even_after_a_local_preview(self):
        manager = self.other()
        jobs, record = plan.load()

        class Args:
            launch, holder, branch, session_id = "11.001", "me", "arena/new", None

        with isolated_reports(), patch.object(returns, "pull_requests", side_effect=OSError("offline")):
            with self.assertRaisesRegex(claims.StoreUnavailable, "open PRs"):
                plan.launch(Args, jobs, record, SOURCES, manager, {})
        self.assertEqual(manager.store.all(), {})

    def test_two_processes_launching_one_assignment_have_one_winner(self):
        procs = [subprocess.Popen(
            [sys.executable, "-B", "-c", DRIVER, "--launch", "11.004", "--holder", f"agent-{i}", "--branch", f"b{i}"],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            env=dict(os.environ, SZM_OWNERSHIP_CREDENTIALS=str(self.folder / f"p{i}.json"))) for i in range(8)]
        results = [(*p.communicate(timeout=120), p.returncode) for p in procs]
        codes = [code for _, _, code in results]
        self.assertEqual((codes.count(0), codes.count(3)), (1, 7), results)
        self.assertEqual(sum("Work only on SZM Forge 11.004 " in out for out, _, _ in results), 1)


class ReportAndFinishTests(PlanCase):
    TASK = "11.001"

    def worktree(self):
        """A product branch with a filled return."""
        repo = self.folder / "work"
        git("init", "-q", str(repo))

        def commit(name):
            git("add", "-A", cwd=repo)
            git("-c", "user.name=T", "-c", "user.email=t@example.org", "commit", "--allow-empty", "-qm", name, cwd=repo)
            return git("rev-parse", "HEAD", cwd=repo)
        base = commit("base")
        file = repo / returns.path(self.TASK)
        file.parent.mkdir(parents=True)
        file.write_text(json.dumps(sample(self.TASK, base, commit("work")) | {"status": "blocked"}))
        return repo, file

    def stamp(self, repo):
        return subprocess.run([sys.executable, "-I", "-B", str(ROOT / "scripts/returns.py"), "stamp", self.TASK],
                              cwd=repo, capture_output=True, text=True)

    def test_only_the_live_owner_can_stamp_a_result(self):
        repo, file = self.worktree()
        self.assertEqual(self.stamp(repo).returncode, 0)
        mine = claims.open_manager(ROOT)
        mine.claim(self.TASK, session_id="me", holder="me", branch="b")
        self.assertEqual(self.stamp(repo).returncode, 0)
        before = file.read_bytes()
        offer = self.other().prepare(self.TASK, session_id="new")
        mine.transfer(self.TASK, session_id="me", to_session_id="new", to_holder="agent-new",
                      to_verifier=offer["verifier"])
        result = self.stamp(repo)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("held by agent-new", result.stderr)
        self.assertEqual(file.read_bytes(), before)
        with patch.dict(os.environ, SZM_OWNERSHIP_REMOTE=str(self.folder / "gone.git")):
            self.assertIn("missing or not accessible", self.stamp(repo).stderr)

    def test_expired_owner_must_claim_again_before_reporting(self):
        repo, _ = self.worktree()
        manager = claims.open_manager(ROOT)
        manager.clock = lambda: time.time() - 10_000
        manager.claim(self.TASK, session_id="me", holder="me", branch="b")
        self.assertIn("expired or was closed", self.stamp(repo).stderr)

    def test_integration_waits_for_workers_and_respects_the_owner(self):
        far = self.other()
        finish.ownership_clear(self.TASK)
        far.claim("11.002", session_id="w", holder="agent-w", branch="b")
        with self.assertRaisesRegex(ValueError, "Active workers must finish.*agent-w"):
            finish.ownership_clear("11B.001", ["11.001", "11.002"])
        far.release("11.002", session_id="w")
        finish.ownership_clear("11B.001", ["11.001", "11.002"])
        far.claim(self.TASK, session_id="x", holder="agent-x", branch="b")
        with self.assertRaisesRegex(ValueError, "Only that owner may integrate"):
            finish.ownership_clear(self.TASK)
        far.release(self.TASK, session_id="x")
        claims.open_manager(ROOT).claim(self.TASK, session_id="me", holder="me", branch="b")
        finish.ownership_clear(self.TASK)

    def finish_main(self, state):
        out = io.StringIO()
        with patch.object(finish, "follow", return_value=(state, "message")), \
                patch.object(finish, "inspect", return_value=({}, {"title": f"[{self.TASK}] Work"}, self.TASK, "me")), \
                patch("sys.argv", ["finish.py", "9"]), contextlib.redirect_stdout(out):
            cwd = os.getcwd()
            try:
                code = finish.main()
            finally:
                os.chdir(cwd)
        return code, out.getvalue()

    def test_verified_completion_closes_the_claim_and_nothing_else_does(self):
        far = self.other()
        far.claim(self.TASK, session_id="w", holder="agent-w", branch="b")
        far.claim("11.002", session_id="w2", holder="agent-w", branch="b2")
        for state in ("REVIEW", "ELIGIBLE", "VERIFY_MAIN", "REPAIR"):
            self.assertEqual(self.finish_main(state)[0], 2)
            self.assertIn(self.TASK, far.store.all())
        code, text = self.finish_main("DONE")
        self.assertEqual(code, 0)
        self.assertIn("Closed the ownership claim on 11.001", text)
        self.assertIn("Check live PR heads and bases", text)
        self.assertEqual(sorted(far.store.all()), ["11.002"])

    def test_completion_is_still_done_when_the_ledger_is_read_only(self):
        self.other().claim(self.TASK, session_id="w", holder="agent-w", branch="b")
        hook = self.remote.bare / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        code, text = self.finish_main("DONE")
        self.assertEqual(code, 0)
        self.assertIn("claim is still open", text)

    def test_reconcile_command_needs_a_published_return(self):
        repo, file = self.worktree()
        self.other().claim(self.TASK, session_id="w", holder="agent-w", branch="b")
        git("update-ref", "refs/remotes/origin/main", "HEAD", cwd=repo)

        def reconcile():
            return subprocess.run([sys.executable, "-B", str(ROOT / "scripts/claims.py"), "reconcile", "--published",
                                   self.TASK], cwd=repo, capture_output=True, text=True)
        self.assertEqual(reconcile().returncode, 4)
        self.assertIn(self.TASK, self.other().store.all())
        file.write_text(json.dumps(json.loads(file.read_text()) | {"status": "ready"}))
        git("add", "-A", cwd=repo)
        git("-c", "user.name=T", "-c", "user.email=t@example.org", "commit", "-qm", "ready", cwd=repo)
        git("update-ref", "refs/remotes/origin/main", "HEAD", cwd=repo)
        result = reconcile()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.other().store.all(), {})


if __name__ == "__main__":
    unittest.main()
