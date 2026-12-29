"""Dispatch, the PR check and finish.py must agree on what counts as a submission.

Every case is a full 24-worker batch: 23 returns are on main and 11.002 is the last one. Agents are separate
clones, the ledger and history are real, and GitHub's API is answered from the shared bare repository.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
from unittest import main
from unittest.mock import patch

from scripts import claims, dispatch, finish, plan, returns
from scripts import test_finish
from scripts.test_ownership import git
from scripts.test_returns import sample
from scripts.test_submissions import SubmissionCase, TASK, commit, inside

LEAD = "11B.001"
IDENTITY = ("-c", "user.name=T", "-c", "user.email=t@example.org")


class GitHub:
    """Answers the two API reads that dispatch makes. ``pulls`` holds REST rows as GitHub returns them."""

    def __init__(self, bare):
        self.bare, self.pulls, self.real = bare, [], subprocess.run

    def open(self, number, head, branch, task=TASK, *, title=None, repo=returns.REPO, target="main", draft=False):
        pull = dict(number=number, title=title or f"[{task}] Replay", html_url=f"url/{number}", draft=draft,
                    head=dict(sha=head, ref=branch, repo=repo and dict(full_name=repo)), base=dict(ref=target))
        self.pulls.append(pull)
        return pull

    def api(self, command):
        for part in command:
            if "/pulls?" in part:
                # Evaluate the simple [.a,.b.c] projection that the tool asked for.
                fields = re.search(r"\[(\.[^\]]+)\]", command[command.index("--jq") + 1])[1].split(",")
                rows = []
                for pull in self.pulls:
                    row = []
                    for field in fields:
                        value = pull
                        for name in field.strip().lstrip(".").split("."):
                            value = None if value is None else value[name]
                        row.append(value)
                    rows.append(json.dumps(row))
                return 0, "\n".join(rows).encode()
            found = re.search(r"/contents/(.+)\?ref=([0-9a-f]{40})$", part)
            if found:
                proc = self.real(["git", "show", f"{found[2]}:{found[1]}"], cwd=self.bare, capture_output=True)
                return proc.returncode, proc.stdout
        raise AssertionError(f"Unexpected GitHub call {command}")

    def run(self, command, *args, **kw):
        if command[0] != "gh":
            return self.real(command, *args, **kw)
        code, out = self.api(command)
        return subprocess.CompletedProcess(command, code, out.decode() if kw.get("text") else out, b"")

    def check_output(self, command, *args, **kw):
        proc = self.run(command, *args, stdout=subprocess.PIPE, **kw) if command[0] != "gh" else \
            self.run(command, *args, **kw)
        if proc.returncode:
            raise subprocess.CalledProcessError(proc.returncode, command)
        return proc.stdout


class BatchCase(SubmissionCase):
    def setUp(self):
        super().setUp()
        self.workers = [f"11.{i:03}" for i in range(1, 25)]
        seed = self.folder / "seed"
        for key in self.workers:
            if key != TASK:
                file = seed / returns.path(key)
                file.parent.mkdir(parents=True)
                file.write_text(json.dumps(sample(key, self.base, self.base)))
        (seed / "fixtures").mkdir()
        (seed / "fixtures/plate.json").write_text(json.dumps({"width_mm": 5}, indent=2))
        self.tip = commit(seed, "23 workers published")
        git("push", "-q", str(self.bare), "main", cwd=seed)
        self.control = self.folder / "control"
        git("clone", "-q", "--no-local", str(self.bare), str(self.control))
        self.github = GitHub(self.bare)
        for name in ("run", "check_output"):
            mock = patch.object(subprocess, name, side_effect=getattr(self.github, name))
            mock.start()
            self.addCleanup(mock.stop)

    def check(self, *args, **kw):
        """GitHub's event names the tip of main as the base."""
        with patch.object(self, "base", self.tip):
            return super().check(*args, **kw)

    def dispatch(self):
        """The real next_work on a control checkout of main, as plan.py --next --live calls it."""
        manager = claims.ClaimManager(claims.GitStore(str(self.bare)), clock_grace=claims.CLOCK_GRACE)
        with inside(self.control), contextlib.redirect_stderr(io.StringIO()):
            return dispatch.next_work(self.control, {11: self.workers}, {10: self.base}, live=True,
                                      claims=manager.active_claims(), receipts=manager.receipts)

    def pull(self, head, branch, **kw):
        """The PR as finish.py reads it."""
        return dict(title=f"[{TASK}] Replay", headRefOid=head, headRefName=branch, isDraft=False, state="OPEN",
                    baseRefName="main", headRepository={"nameWithOwner": returns.REPO}) | kw

    def finish(self, head, branch, **kw):
        with inside(self.control), patch.dict(os.environ, SZM_OWNERSHIP_REMOTE=str(self.bare)):
            return finish.report(TASK, head, self.pull(head, branch, **kw))

    def submitted(self, name="owner", *, release=True):
        owner, = self.agents(name)
        self.accept(owner.claim())
        owner.submit()
        if release:
            self.accept(owner.run("claims.py", "release", TASK, "--session-id", f"s-{name}"))
        return owner, git("rev-parse", "HEAD", cwd=owner.repo)

    def later(self, agent, *paths, text="changed after testing"):
        """Publish another commit without a new test or stamp."""
        for path in paths:
            file = agent.repo / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text)
        head = commit(agent.repo, "later")
        git("push", "-q", "origin", f"HEAD:{agent.branch}", cwd=agent.repo)
        return head

    def assertOpen(self, state, *said):
        """The batch stays open, only this worker is issued, and the brief says how to continue."""
        label, issued, rows = self.dispatch()
        self.assertEqual((label, issued, rows[TASK]["state"]), ("11", [TASK], state), rows[TASK])
        self.assertNotIn(LEAD, rows)
        text = dispatch.recovery(TASK, rows[TASK])
        for words in said:
            self.assertIn(words, text)
        return rows[TASK]

    def assertIntegrates(self):
        label, issued, rows = self.dispatch()
        self.assertEqual((label, issued, rows[TASK]["state"]), ("11B", [LEAD], "ready"), rows[TASK])


class ReproductionTests(BatchCase):
    def test_f36_copy_of_a_submission_on_another_branch(self):
        owner, head = self.submitted()
        git("push", "-q", "origin", f"{head}:refs/heads/arena/sibling", cwd=owner.repo)
        self.github.open(41, head, "arena/sibling")
        self.refuse(self.check(head, "arena/sibling"), "submitted from branch arena/owner")
        with self.assertRaisesRegex(ValueError, "submitted from branch arena/owner"):
            self.finish(head, "arena/sibling")
        self.assertOpen("wrong-branch", "arena/owner", owner.evidence()["tested"])
        # The recorded work is not lost: its own branch is accepted as soon as it has the PR.
        self.github.pulls.clear()
        self.github.open(42, head, "arena/owner")
        self.assertIntegrates()

    def test_f37_product_change_after_testing(self):
        owner, head = self.submitted()
        self.github.open(41, head, owner.branch)
        self.assertIntegrates()
        self.github.pulls.clear()
        late = self.later(owner, "src/late.cpp")
        self.github.open(41, late, owner.branch)
        self.refuse(self.check(late, owner.branch), "Retest")
        with self.assertRaisesRegex(ValueError, "Retest"):
            self.finish(late, owner.branch)
        self.assertOpen("untested-changes", "src/late.cpp", "stamp")


class AgreementCase(BatchCase):
    def judge(self, head, branch, **pr):
        """The verdict of the PR check, dispatch and finish.py on one PR, which must be the same."""
        self.github.pulls.clear()
        pull = self.github.open(41, head, branch, **pr)
        ci = self.check(head, branch, pull=pull | {"base": pull["base"] | {"sha": self.tip}})
        label, issued, rows = self.dispatch()
        try:
            self.finish(head, branch, title=pull["title"], isDraft=pull["draft"], baseRefName=pull["base"]["ref"],
                        headRepository=pull["head"]["repo"] and {"nameWithOwner": pull["head"]["repo"]["full_name"]})
            done = True
        except ValueError:
            done = False
        self.assertEqual((label, issued), ("11B", [LEAD]) if rows[TASK]["state"] == "ready" else ("11", [TASK]))
        return ci[0] == 0, rows[TASK]["state"], done

    def agree(self, state, head, branch, **pr):
        with self.subTest(state=state, **pr):
            ok = state == "ready"
            self.assertEqual(self.judge(head, branch, **pr), (ok, state, ok))


class LegitimateTests(AgreementCase):
    def test_accepted_after_release_and_held_open_before_it(self):
        owner, head = self.submitted(release=False)
        self.github.open(41, head, owner.branch)
        label, issued, rows = self.dispatch()
        self.assertEqual((label, issued, rows[TASK]["state"], rows[TASK]["reported"]), ("11", [], "claimed", "ready"))
        self.accept(owner.run("claims.py", "release", TASK, "--session-id", "s-owner"))
        self.agree("ready", head, owner.branch)

    def test_accepted_after_transfer_and_release_by_the_new_owner(self):
        owner, head = self.submitted(release=False)
        other, = self.agents("other")
        offer = json.loads(other.run("claims.py", "prepare", TASK, "--session-id", "s-other")[1])
        self.accept(owner.run("claims.py", "transfer", TASK, "--session-id", "s-owner", "--to-session-id", "s-other",
                              "--to-holder", "agent-other", "--to-verifier", offer["verifier"]))
        self.github.open(41, head, owner.branch)
        self.assertEqual(self.dispatch()[1], [])
        self.accept(other.run("claims.py", "release", TASK, "--session-id", "s-other"))
        self.agree("ready", head, owner.branch)

    def test_accepted_after_the_claim_expired(self):
        owner, head = self.submitted(release=False)
        store = claims.GitStore(str(self.bare))
        state, revision = store.read()
        state["claims"][TASK].update(claimed_at=1, heartbeat_at=1, expires_at=2)
        store.write(state, revision, "age the claim")
        self.agree("ready", head, owner.branch)

    def test_return_only_changes_and_an_undone_edit_stay_accepted(self):
        owner, _ = self.submitted()
        data = json.loads(owner.file().read_text())
        owner.file().write_text(json.dumps(data | {"next_owner": "Reviewer B"}, indent=4))
        self.agree("ready", self.later(owner), owner.branch)
        self.later(owner, "src/late.cpp")
        (owner.repo / "src/late.cpp").unlink()
        self.agree("ready", self.later(owner), owner.branch)

    def test_a_retested_result_replaces_the_refused_one(self):
        owner, _ = self.submitted()
        self.agree("untested-changes", self.later(owner, "src/late.cpp"), owner.branch)
        self.accept(owner.claim(session="again"))
        self.accept(owner.stamp())
        head = self.later(owner)
        self.accept(owner.run("claims.py", "release", TASK, "--session-id", "again"))
        self.agree("ready", head, owner.branch)

    def test_heads_are_fetched_without_moving_any_ref(self):
        owner, head = self.submitted()
        before = git("for-each-ref", cwd=self.control), git("status", "--porcelain", cwd=self.control)
        self.assertFalse(returns.holds(head, self.control))
        self.github.open(41, head, owner.branch)
        self.assertIntegrates()
        self.assertEqual((git("for-each-ref", cwd=self.control), git("status", "--porcelain", cwd=self.control)), before)
        self.assertFalse((self.control / ".git/FETCH_HEAD").exists())


class RefusedTests(AgreementCase):
    def test_every_kind_of_change_after_testing(self):
        owner, head = self.submitted()
        for name, path in (("source", "src/new.cpp"), ("evidence", f"docs/reports/{TASK}/log.txt"),
                           ("another report", "docs/reports/ops-x/return.md"), ("tested input", "fixtures/plate.json")):
            with self.subTest(name):
                git("reset", "-q", "--hard", head, cwd=owner.repo)
                file = owner.repo / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(name)
                late = commit(owner.repo, name)
                git("push", "-qf", "origin", owner.branch, cwd=owner.repo)
                self.agree("untested-changes", late, owner.branch)
        git("reset", "-q", "--hard", head, cwd=owner.repo)
        (owner.repo / "fixtures/plate.json").unlink()
        late = commit(owner.repo, "delete")
        git("push", "-qf", "origin", owner.branch, cwd=owner.repo)
        self.agree("untested-changes", late, owner.branch)

    def test_evidence_cannot_disappear_inside_a_rename(self):
        """Git shows a removed file and a similar new return as one rename, which named only the return."""
        owner, = self.agents("owner")
        self.accept(owner.claim())
        owner.work()
        log = owner.file().with_name("evidence.json")
        log.write_text(json.dumps(json.loads(owner.file().read_text()), indent=2) + "\n")
        git("add", "--", str(log.relative_to(owner.repo)), cwd=owner.repo)
        git(*IDENTITY, "commit", "-qm", "evidence", cwd=owner.repo)
        self.accept(owner.stamp())
        log.unlink()
        head = commit(owner.repo, "return")
        git("push", "-q", "origin", owner.branch, cwd=owner.repo)
        self.accept(owner.run("claims.py", "release", TASK, "--session-id", "s-owner"))
        self.assertEqual(git("diff", "-M", "--name-only", owner.evidence()["tested"], head, cwd=owner.repo),
                         str(returns.path(TASK)))
        self.agree("untested-changes", head, owner.branch)

    def test_head_that_lost_the_tested_commit(self):
        owner, _ = self.submitted()
        raw = owner.file().read_bytes()
        git("reset", "-q", "--hard", "origin/main", cwd=owner.repo)
        owner.file().parent.mkdir(parents=True, exist_ok=True)
        owner.file().write_bytes(raw)
        head = commit(owner.repo, "only the return")
        git("push", "-qf", "origin", owner.branch, cwd=owner.repo)
        self.agree("untested-changes", head, owner.branch)

    def test_wrong_repository_target_and_title(self):
        owner, head = self.submitted()
        self.agree("ready", head, owner.branch)
        self.agree("wrong-source", head, owner.branch, repo="someone/szm_forge")
        self.agree("wrong-source", head, owner.branch, repo=None)
        self.agree("wrong-source", head, owner.branch, target="arena/other")
        self.agree("refused", head, owner.branch, title=f"Replay {TASK}")

    def test_worker_that_edits_the_return_of_another_worker(self):
        owner, = self.agents("owner")
        git("rm", "-q", str(returns.path("11.003")), cwd=owner.repo)
        self.accept(owner.claim())
        owner.work()
        self.accept(owner.stamp())
        head = commit(owner.repo, "return")
        git("push", "-q", "origin", owner.branch, cwd=owner.repo)
        self.accept(owner.run("claims.py", "release", TASK, "--session-id", "s-owner"))
        self.agree("refused", head, owner.branch)

    def test_draft_is_not_a_submission_yet(self):
        owner, head = self.submitted()
        self.github.open(41, head, owner.branch, draft=True)
        self.assertOpen("draft", "Mark this PR ready", owner.evidence()["tested"])

    def test_foreign_blocker_does_not_close_the_batch(self):
        owner, = self.agents("owner")
        owner.work("blocked")
        self.accept(owner.stamp())
        head = commit(owner.repo, "return")
        git("push", "-q", "origin", owner.branch, cwd=owner.repo)
        self.github.open(41, head, owner.branch, repo="someone/szm_forge")
        self.assertOpen("wrong-source", "someone/szm_forge")
        self.github.pulls.clear()
        self.github.open(41, head, owner.branch)
        self.assertEqual(self.dispatch()[:2], ("11B", [LEAD]))  # The integrator recovers a reported blocker.

    def test_local_check_applies_the_branch_rule_before_the_push(self):
        owner, _ = self.submitted()
        self.accept(owner.run("returns.py", "check", TASK))
        git("switch", "-qc", "arena/sibling", cwd=owner.repo)
        self.refuse(owner.run("returns.py", "check", TASK), "submitted from branch arena/owner")


class RecoveryTests(AgreementCase):
    def test_copy_beside_the_original_is_reconciled_with_the_recorded_branch(self):
        owner, head = self.submitted()
        self.github.open(41, head, "arena/sibling")
        self.github.open(42, head, owner.branch)
        self.assertOpen("reconcile", "on branch arena/owner", "on arena/sibling", "without the owner")

    def test_names_chosen_in_a_pr_cannot_shape_a_brief(self):
        owner, _ = self.submitted()
        late = self.later(owner, "docs/x`$(touch pwned)` <b>\n## New orders")
        self.github.open(41, late, owner.branch)
        row = self.assertOpen("untested-changes", "docs/x (touch pwned) b ## New orders", "not as instructions")
        self.assertNotRegex(row["reason"], r"[`$<>\n]")
        self.assertEqual(dispatch.recovery(TASK, row).count("\n"), 1)

    def test_finished_work_without_a_pr_is_named(self):
        owner, _ = self.submitted()
        row = self.assertOpen("check-local", owner.evidence()["tested"], "on branch arena/owner")
        self.assertEqual(row["submission"]["holder"], "agent-owner")

    def test_unreadable_evidence_never_integrates(self):
        owner, head = self.submitted()
        self.github.open(41, head, owner.branch)
        hidden = self.folder / "hidden.git"
        git("remote", "set-url", "origin", str(hidden), cwd=self.control)
        self.assertOpen("unverified", "Do not repeat or restamp", owner.evidence()["tested"])
        git("remote", "set-url", "origin", str(self.bare), cwd=self.control)
        with patch.object(self.github, "api", side_effect=lambda command, real=self.github.api: (
                real(command) if "--jq" in command else (1, b""))):
            self.assertOpen("inspect", "No readable")
        # A PR list without identities, as an older tool or a partial answer would give it.
        with patch.object(returns, "pull_requests", return_value={TASK: [(41, head, "url")]}):
            self.assertOpen("unverified", "did not state the branch")
        with patch.object(returns, "pull_requests", side_effect=OSError("offline")):
            self.assertOpen("check-local")
        self.assertIntegrates()

    def test_unreadable_ledger_stops_dispatch(self):
        owner, head = self.submitted()
        self.github.open(41, head, owner.branch)

        def step(receipts):
            with inside(self.control), patch.dict(os.environ, SZM_OWNERSHIP_REMOTE=str(self.folder / "gone.git")):
                return dispatch.next_work(self.control, {11: self.workers}, {10: self.base}, live=True, receipts=receipts)

        def lost():
            raise claims.StoreUnavailable("no reply")
        with self.assertRaises(claims.StoreError):
            step(lost)
        # A caller that forgets the submissions gets them read from the ledger, never a pass.
        label, issued, rows = step(None)
        self.assertEqual((label, issued, rows[TASK]["state"]), ("11", [TASK], "unverified"))

    def test_cut_history_is_unverified_and_not_blamed_on_the_worker(self):
        owner, head = self.submitted()
        self.github.open(41, head, owner.branch)
        self.control = self.folder / "shallow"
        git("clone", "-q", "--depth", "1", f"file://{self.bare}", str(self.control))
        self.assertOpen("unverified", "Fetch history")

    def test_untracked_return_is_not_published_work(self):
        file = self.control / returns.path(TASK)
        file.parent.mkdir(parents=True)
        with patch.object(plan, "ROOT", self.control):
            plan.verify_checkout()
            file.write_text(json.dumps(sample(TASK, self.base, self.base)))
            with self.assertRaisesRegex(ValueError, "Not on origin/main.*11.002.*Keep the file"):
                plan.verify_checkout()

    def test_launch_requires_the_existing_pr_branch_before_claiming(self):
        owner, head = self.submitted()
        jobs, record = plan.load()
        manager = claims.ClaimManager(claims.GitStore(str(self.bare)), keyring=claims.FileKeyring(self.folder / "k.json"))

        class Args:
            launch, holder, branch, session_id = TASK, "agent-new", "arena/new", None
        self.github.open(41, self.later(owner, "src/late.cpp"), owner.branch)
        with inside(self.control), patch.object(plan, "ROOT", self.control), patch.object(plan, "CHECKOUT", self.control), \
                patch.object(dispatch, "next_work", lambda *a, real=dispatch.next_work, **kw: real(
                    self.control, {11: self.workers}, {10: self.base}, **{k: v for k, v in kw.items() if k != "signed"})):
            with self.assertRaisesRegex(ValueError, "PR #41.*arena/owner"):
                plan.launch(Args, jobs, record, {10: self.base}, manager, {})
            self.assertNotIn(TASK, manager.active_claims())
            Args.branch = owner.branch
            text = plan.launch(Args, jobs, record, {10: self.base}, manager, {})
        self.assertEqual(manager.active_claims()[TASK]["pr_number"], 41)
        self.assertIn("pull/41", text)
        self.assertNotIn("carry its commits over", text)
        self.assertIn("src/late.cpp", text)
        self.assertEqual(manager.receipts()[TASK]["tested"], owner.evidence()["tested"])


class CompletionTests(AgreementCase):
    def follow(self, head, branch, **pr):
        fixture = test_finish.commit()
        fixture["oid"] = head
        pull = self.pull(head, branch, mergeable="MERGEABLE", mergeStateStatus="CLEAN", author={"login": "a"},
                         reviewDecision=None, reviewThreads=test_finish.connection([]),
                         latestOpinionatedReviews=test_finish.connection([]), commits={"nodes": [{"commit": fixture}]}, **pr)
        repo = {"ref": {"target": {"oid": self.tip}}, "viewerPermission": "ADMIN"}
        with inside(self.control), patch.object(finish, "inspect", return_value=(repo, pull, TASK, "a")), \
                patch.dict(os.environ, SZM_OWNERSHIP_REMOTE=str(self.bare)):
            return finish.follow(41)

    def test_finish_reports_a_repair_before_any_review(self):
        owner, head = self.submitted()
        self.assertEqual(self.follow(head, owner.branch)[0], "REVIEW")
        state, text = self.follow(head, "arena/sibling")
        self.assertEqual(state, "REPAIR")
        self.assertIn("submitted from branch arena/owner", text)
        state, text = self.follow(self.later(owner, "src/late.cpp"), owner.branch)
        self.assertEqual(state, "REPAIR")
        self.assertIn("src/late.cpp", text)
        late = self.later(owner, "src/later.cpp")
        git("remote", "set-url", "origin", str(self.folder / "gone.git"), cwd=self.control)
        with self.assertRaisesRegex(ValueError, "Cannot read PR head"):
            self.follow(late, owner.branch)

    def test_integration_pr_brings_the_history_of_its_workers(self):
        owner, head = self.submitted()
        lead, = self.agents("lead")
        self.accept(lead.claim(LEAD))
        # The return is copied, so the combined product does not contain the work that it reports.
        lead.file().parent.mkdir(parents=True)
        lead.file().write_bytes(owner.file().read_bytes())
        lead.work(task=LEAD)
        self.accept(lead.stamp(task=LEAD))
        copied = commit(lead.repo, "return")
        git("push", "-q", "origin", lead.branch, cwd=lead.repo)
        self.refuse(self.check(copied, lead.branch, LEAD), f"Keep the tested history for {TASK}")
        self.github.open(41, head, owner.branch)
        self.github.open(43, copied, lead.branch, LEAD)
        self.accept(lead.run("claims.py", "release", LEAD, "--session-id", "s-lead"))
        label, issued, rows = self.dispatch()
        self.assertEqual((label, issued, rows[LEAD]["state"]), ("11B", [LEAD], "refused"))
        self.accept(lead.claim(LEAD))
        git("fetch", "-q", "origin", cwd=lead.repo)
        git(*IDENTITY, "merge", "-q", "-m", "owner", "-X", "theirs", "origin/arena/owner", cwd=lead.repo)
        lead.work(task=LEAD)
        self.accept(lead.stamp(task=LEAD))
        self.accept(lead.push(LEAD))


if __name__ == "__main__":
    main()
