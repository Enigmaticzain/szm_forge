"""Ready submissions need shared ownership, and stay checkable after it ends.

Every agent here is a separate clone with its own credentials, running the real command line.
"""
import contextlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from scripts import claims, dispatch, finish, plan, returns
from scripts.test_ownership import clean_env, git

ROOT = Path(__file__).resolve().parents[1]
TASK = "11.002"
MAIN = "refs/remotes/origin/main"


def commit(repo, message="work"):
    git("add", "-A", cwd=repo)
    git("-c", "user.name=T", "-c", "user.email=t@example.org", "commit", "--allow-empty", "-qm", message, cwd=repo)
    return git("rev-parse", "HEAD", cwd=repo)


@contextlib.contextmanager
def inside(folder):
    before = os.getcwd()
    os.chdir(folder)
    try:
        yield
    finally:
        os.chdir(before)


class Agent:
    """One machine: a clone, a branch and a private keyring."""

    def __init__(self, case, name, *clone, base=None):
        self.case, self.name, self.branch = case, name, f"arena/{name}"
        self.repo = case.folder / name
        git("clone", "-q", *(clone or ["--no-local"]), str(case.bare), str(self.repo))
        git("switch", "-qc", self.branch, *([base] if base else []), cwd=self.repo)

    def start(self, tool, *args, **env):
        return subprocess.Popen([sys.executable, "-B", str(ROOT / "scripts" / tool), *args], cwd=self.repo,
                                env=clean_env(**env), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def run(self, tool, *args, **env):
        proc = self.start(tool, *args, **env)
        out, err = proc.communicate(timeout=120)
        self.case.output.append(out + err)
        return proc.returncode, out + err

    def claim(self, task=TASK, session=None, **kw):
        return self.run("claims.py", "claim", task, "--holder", f"agent-{self.name}", "--branch", self.branch,
                        "--session-id", session or f"s-{self.name}", "--file", f"src/{task}", **kw)

    def file(self, task=TASK):
        return self.repo / returns.path(task)

    def work(self, status="ready", task=TASK, text="work"):
        """Commit product work and fill a complete return for it."""
        (self.repo / f"{self.name}.txt").write_text(text)
        head = commit(self.repo)
        wanted = [{"expected": "5 mm"}] if task.startswith("ops-") else returns.rows_for(returns.checklist(task))
        rows = [dict(row, command="replay", observed="measured 5 mm", result="pass") for row in wanted]
        data = returns.template(task, self.case.base, head)
        data.update({key: "Documented in the fixture" for key in returns.TEXT}, status=status, checks=rows)
        self.file(task).parent.mkdir(parents=True, exist_ok=True)
        self.file(task).write_text(json.dumps(data))
        return head

    def stamp(self, *args, task=TASK, **env):
        return self.run("returns.py", "stamp", task, *args, **env)

    def push(self, task=TASK):
        """Publish the return and check it as a PR, in a clone that never held a claim."""
        head = commit(self.repo, "return")
        git("push", "-q", "origin", self.branch, cwd=self.repo)
        return self.case.check(head, self.branch, task)

    def submit(self, *args, task=TASK):
        self.work(task=task)
        code, text = self.stamp(*args, task=task)
        self.case.assertEqual(code, 0, text)
        self.case.accept(self.push(task))
        return self

    def evidence(self, task=TASK):
        return json.loads(self.file(task).read_text()).get("ownership")


class SubmissionCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.bare = self.folder / "remote.git"
        self.output = []
        git("init", "-q", "--bare", "-b", "main", str(self.bare))
        seed = self.folder / "seed"
        git("init", "-q", "-b", "main", str(seed))
        for number in ("11", "11B"):
            shutil.copytree(ROOT / "agent_plans/sets" / number, seed / "agent_plans/sets" / number)
        (seed / "scripts").mkdir()
        for name in ("returns.py", "claims.py"):
            shutil.copy(ROOT / "scripts" / name, seed / "scripts")
        self.base = commit(seed, "base")
        git("push", "-q", str(self.bare), "main", cwd=seed)
        env = patch.dict(os.environ, clean_env(), clear=True)
        env.start()
        self.addCleanup(env.stop)

    def agents(self, *names):
        return [Agent(self, name) for name in names]

    def ledger(self):
        return json.loads(git("show", f"{claims.LEDGER_REF}:{claims.LEDGER_FILE}", cwd=self.bare))

    def check(self, head, branch, task=TASK, draft=False, pull=None, **env):
        """The PR check exactly as CI does it: a fresh clone and the two scripts alone.

        ``pull`` replaces the event's pull request with a complete GitHub row.
        """
        folder = Path(tempfile.mkdtemp(dir=self.folder))
        repo = folder / "repo"
        git("clone", "-q", "--no-local", str(self.bare), str(repo))
        event = folder / "event.json"
        event.write_text(json.dumps({"pull_request": pull or dict(
            base=dict(sha=self.base), head=dict(sha=head, ref=branch), title=f"[{task}] Replay", draft=draft)}))
        steps = (ROOT / ".github/workflows/agent-return.yml").read_text().split("run: |\n")[1]
        result = subprocess.run(["bash", "-c", re.sub("^ {10}", "", steps, flags=re.M)], cwd=repo, text=True,
                                capture_output=True,
                                env=clean_env(BASE=self.base, RUNNER_TEMP=str(folder), GITHUB_EVENT_PATH=str(event), **env))
        self.output.append(result.stdout + result.stderr)
        return result.returncode, result.stdout + result.stderr

    def accept(self, result):
        self.assertEqual(result[0], 0, result[1])

    def refuse(self, result, text):
        self.assertNotEqual(result[0], 0, result[1])
        self.assertIn(text, result[1])


class OwnershipRequiredTests(SubmissionCase):
    def test_audit_two_unclaimed_checkouts_cannot_submit(self):
        """The reproduced defect: the ledger holds 11.001 and two others submit 11.002."""
        owner, a, b = self.agents("owner", "a", "b")
        self.accept(owner.claim("11.001"))
        for agent in (a, b):
            agent.work()
            before = agent.file().read_bytes()
            self.refuse(agent.stamp(), "11.002 needs live ownership")
            self.assertEqual(agent.file().read_bytes(), before)
            self.refuse(agent.run("returns.py", "check", TASK), "no ownership evidence")
            self.refuse(agent.push(), "no ownership evidence")
            head = git("rev-parse", "HEAD", cwd=agent.repo)
            self.refuse(self.check(head, agent.branch, draft=True), "no ownership evidence")
        self.assertEqual(self.ledger()["receipts"], {})

    def test_blocked_and_working_diagnostics_need_no_claim(self):
        a, = self.agents("a")
        for status in ("blocked", "working"):
            for env in ({}, {"SZM_OWNERSHIP_REMOTE": str(self.folder / "gone.git")}):
                a.work(status, text=status + str(env))
                self.accept(a.stamp(**env))
                self.assertIsNone(a.evidence())
            head = commit(a.repo, "return")
            git("push", "-qf", "origin", a.branch, cwd=a.repo)
            self.accept(self.check(head, a.branch, draft=True))

    def test_integration_needs_a_claim_and_maintenance_does_not(self):
        a, = self.agents("a")
        a.work(task="11B.001")
        self.refuse(a.stamp(task="11B.001"), "11B.001 needs live ownership")
        a.work(task="ops-fix")
        self.accept(a.stamp(task="ops-fix"))
        self.assertIsNone(a.evidence("ops-fix"))

    def test_unavailable_or_inactive_ownership_refuses_ready_work(self):
        a, = self.agents("a")
        self.accept(a.claim())
        a.work()
        gone = {"SZM_OWNERSHIP_REMOTE": str(self.folder / "gone.git")}
        self.refuse(a.stamp(**gone), "Ownership is unavailable")
        self.accept(a.stamp())
        head = commit(a.repo, "return")
        git("push", "-q", "origin", a.branch, cwd=a.repo)
        self.refuse(self.check(head, a.branch, **gone), "Cannot verify ownership")
        git("update-ref", "-d", claims.LEDGER_REF, cwd=self.bare)
        self.refuse(self.check(head, a.branch), "no submission of 11.002")
        with patch.object(claims, "is_local", return_value=False), patch.dict(os.environ, SZM_OWNERSHIP_REMOTE=str(self.bare)):
            with self.assertRaisesRegex(ValueError, "needs live ownership.*not activated.*Open PRs and local files are not"):
                returns.require_owner(TASK, ready=True)

    def test_no_origin_is_no_way_around_the_claim(self):
        a, = self.agents("a")
        a.work()
        git("remote", "remove", "origin", cwd=a.repo)
        self.refuse(a.stamp(), "Ownership is unavailable")

    def test_reports_from_before_the_rule_stay_valid(self):
        a, = self.agents("a")
        a.work()
        git("update-ref", MAIN, commit(a.repo, "published"), cwd=a.repo)
        self.accept(a.run("returns.py", "check", TASK))
        returns.validate(returns.parse(a.file().read_bytes()), TASK, ready=True)
        a.file().write_text(a.file().read_text().replace("measured 5 mm", "measured 6 mm"))
        self.refuse(a.run("returns.py", "check", TASK), "no ownership evidence")


class EvidenceTests(SubmissionCase):
    def test_receipt_names_the_exact_work_and_survives_release(self):
        a, = self.agents("a")
        self.accept(a.claim())
        head = a.work()
        self.accept(a.stamp())
        receipt = a.evidence()
        self.assertEqual({key: receipt[key] for key in ("assignment", "branch", "session_id", "base", "tested")},
                         dict(assignment=TASK, branch="arena/a", session_id="s-a", base=self.base, tested=head))
        self.accept(a.push())
        self.accept(a.run("claims.py", "release", TASK, "--session-id", "s-a"))
        self.assertEqual(self.ledger()["claims"], {})
        head = git("rev-parse", "HEAD", cwd=a.repo)
        self.accept(self.check(head, a.branch))
        self.accept(a.run("returns.py", "check", TASK))
        # Many later operations push the first entries out of the bounded journal.
        with patch.object(claims, "JOURNAL_LIMIT", 2):
            other = claims.ClaimManager(claims.GitStore(str(self.bare)))
            for name in "xyz":
                other.claim("11.003", session_id=name, holder=name, branch=name)
                other.release("11.003", session_id=name)
        self.assertEqual(len(self.ledger()["journal"]), 2)
        self.accept(self.check(head, a.branch))

    def test_no_credential_is_published(self):
        a, = self.agents("a")
        self.accept(a.claim())
        a.work()
        self.accept(a.stamp())
        self.accept(a.push())
        self.accept(a.run("claims.py", "receipts"))
        keys = json.loads((a.repo / ".git/szm-ownership/credentials.json").read_text())
        secrets = re.findall(r"[A-Za-z0-9_-]{40,}", json.dumps(keys))
        self.assertTrue(secrets)
        public = a.file().read_text() + json.dumps(self.ledger()) + "".join(self.output)
        for secret in secrets:
            self.assertNotIn(secret, public)
        self.assertNotRegex(a.file().read_text(), "verifier|sha256:|token")

    def test_copied_or_edited_evidence_is_refused(self):
        a, b = self.agents("a", "b")
        self.accept(a.claim())
        a.submit()
        good = a.evidence()
        head = b.work()
        data = json.loads(b.file().read_text())
        for change, message in (({}, "changed its base or tested revision"),
                                ({"tested": head}, "submitted from branch arena/a"),
                                ({"tested": head, "branch": b.branch}, "not the recorded submission"),
                                ({"tested": head, "branch": b.branch, "token": "x"}, "needs exactly"),
                                ({"tested": head, "session_id": "../x"}, "invalid session")):
            b.file().write_text(json.dumps(dict(data, ownership=dict(good, **change))))
            self.refuse(b.push(), message)

    def test_branch_must_be_the_claimed_one(self):
        a, = self.agents("a")
        self.accept(a.claim())
        a.work()
        git("switch", "-qc", "arena/elsewhere", cwd=a.repo)
        self.refuse(a.stamp(), "claimed for branch arena/a")
        git("switch", "-q", "--detach", cwd=a.repo)
        self.refuse(a.stamp(), "HEAD is detached")
        self.assertEqual(self.ledger()["receipts"], {})

    def test_changes_after_the_stamp_need_a_new_one(self):
        a, = self.agents("a")
        self.accept(a.claim())
        a.submit()
        first = a.evidence()
        (a.repo / "a.txt").write_text("late edit")
        self.refuse(a.push(), "Retest")
        self.accept(a.stamp())
        self.assertEqual(a.evidence()["replaces"], first["tested"])
        self.accept(a.push())

    def test_downgrade_to_blocked_removes_the_evidence(self):
        a, = self.agents("a")
        self.accept(a.claim())
        a.submit()
        a.file().write_text(json.dumps(json.loads(a.file().read_text()) | {"status": "blocked"}))
        self.accept(a.stamp())
        self.assertIsNone(a.evidence())


class LifecycleTests(SubmissionCase):
    def test_duplicate_submission_is_refused_until_it_continues_the_first(self):
        a, b = self.agents("a", "b")
        self.accept(a.claim())
        self.refuse(b.claim(), "conflict")
        b.work()
        self.refuse(b.stamp(), "held by agent-a")
        a.submit()
        self.accept(a.run("claims.py", "release", TASK, "--session-id", "s-a"))
        code, text = b.claim()
        self.accept((code, text))
        self.assertIn("already submitted from branch arena/a", text)
        b.work()
        self.refuse(b.stamp(), "already submitted by agent-a")
        self.assertEqual(self.ledger()["receipts"][TASK], a.evidence())
        commit(b.repo, "own attempt")
        git("fetch", "-q", "origin", cwd=b.repo)
        git("-c", "user.name=T", "-c", "user.email=t@example.org", "merge", "-q", "-X", "theirs", "-m", "continue",
            "origin/arena/a", cwd=b.repo)
        b.submit()
        self.assertEqual(b.evidence()["replaces"], a.evidence()["tested"])

    def test_deliberate_replacement_names_the_discarded_work(self):
        a, b = self.agents("a", "b")
        self.accept(a.claim())
        a.submit()
        self.accept(a.run("claims.py", "release", TASK, "--session-id", "s-a"))
        self.accept(b.claim())
        b.work()
        self.refuse(b.stamp("--replaces", "f" * 40), "already submitted")
        b.submit("--replaces", a.evidence()["tested"])
        head = git("rev-parse", "HEAD", cwd=a.repo)
        self.refuse(self.check(head, a.branch), "not the recorded submission")

    def test_transfer_moves_the_right_to_submit(self):
        a, b = self.agents("a", "b")
        self.accept(a.claim())
        a.submit()
        offer = json.loads(b.run("claims.py", "prepare", TASK, "--session-id", "s-b")[1])
        self.accept(a.run("claims.py", "transfer", TASK, "--session-id", "s-a", "--to-session-id", "s-b",
                          "--to-holder", "agent-b", "--to-verifier", offer["verifier"], "--to-branch", b.branch))
        # The first submission stays valid until the new owner submits.
        self.accept(self.check(git("rev-parse", "HEAD", cwd=a.repo), a.branch))
        a.work(text="more")
        self.refuse(a.stamp(), "held by agent-b")
        git("fetch", "-q", "origin", cwd=b.repo)
        git("reset", "-q", "--hard", "origin/arena/a", cwd=b.repo)
        b.submit()
        self.assertEqual((b.evidence()["session_id"], b.evidence()["branch"]), ("s-b", b.branch))

    def test_ownership_is_checked_in_the_write_itself(self):
        """The claim moves on after the stamp command looked at it and before it writes."""
        old, new = (claims.ClaimManager(claims.GitStore(str(self.bare))) for _ in "ab")
        old.claim(TASK, session_id="s-a", holder="agent-a", branch="arena/a")
        work = dict(branch="arena/a", base=self.base, tested="d" * 40, continues=lambda _: True)
        read, moved = old.store.read, []

        def late(*args):
            result = read(*args)
            if not moved:
                moved.append(1)
                offer = new.prepare(TASK, session_id="s-b")
                old_view = claims.ClaimManager(claims.GitStore(str(self.bare)), keyring=old.keyring)
                old_view.transfer(TASK, session_id="s-a", to_session_id="s-b", to_holder="agent-b",
                                  to_verifier=offer["verifier"])
            return result
        token = old.keyring.get(TASK, "s-a")
        with patch.object(old.store, "read", late), self.assertRaisesRegex(claims.ClaimError, "stale owner"):
            old.submit(TASK, session_id="s-a", token=token, **work)
        with self.assertRaisesRegex(claims.ClaimError, "stale owner"):
            old.submit(TASK, session_id="s-b", token=token, **work)
        self.assertEqual(self.ledger()["receipts"], {})
        self.assertEqual(new.submit(TASK, session_id="s-b", **work)["holder"], "agent-b")

    def test_expired_owner_cannot_submit_but_can_report_a_blocker(self):
        a, b = self.agents("a", "b")
        old = claims.open_manager(a.repo, keyring=claims.default_keyring(a.repo))
        old.clock = lambda: time.time() - 10_000
        old.claim(TASK, session_id="s-a", holder="agent-a", branch=a.branch)
        a.work()
        self.refuse(a.stamp(), "Claim it again before reporting")
        # The lease can also end between the first check and the ledger write.
        with patch.object(old, "clock", time.time), self.assertRaisesRegex(claims.ClaimError, "has expired"):
            old.submit(TASK, session_id="s-a", branch=a.branch, base=self.base, tested="d" * 40,
                       continues=lambda _: True)
        a.work("blocked", text="blocker")
        self.accept(a.stamp())
        self.accept(b.claim())
        self.refuse(a.stamp(), "held by agent-b")
        b.submit()

    def test_submission_survives_expiry_of_its_claim(self):
        a, = self.agents("a")
        self.accept(a.claim())
        a.submit()
        store = claims.GitStore(str(self.bare))
        state, revision = store.read()
        state["claims"][TASK].update(claimed_at=1, heartbeat_at=1, expires_at=2)
        store.write(state, revision, "age the claim")
        self.assertEqual(claims.ClaimManager(store).active_claims(), {})
        self.accept(self.check(git("rev-parse", "HEAD", cwd=a.repo), a.branch))

    def test_simultaneous_agents_produce_one_submission(self):
        agents = self.agents(*[f"n{i}" for i in range(8)])
        for agent in agents:
            agent.work()
        script = ("import subprocess, sys\n"
                  "claim = subprocess.run([sys.executable, '-B', sys.argv[1], *sys.argv[3:]]).returncode\n"
                  "stamp = subprocess.run([sys.executable, '-B', sys.argv[2], 'stamp', '11.002']).returncode\n"
                  "print('RESULT', claim, stamp)\n")
        procs = [subprocess.Popen(
            [sys.executable, "-c", script, str(ROOT / "scripts/claims.py"), str(ROOT / "scripts/returns.py"), "claim",
             TASK, "--holder", agent.name, "--branch", agent.branch, "--session-id", f"s-{agent.name}"],
            cwd=agent.repo, env=clean_env(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            for agent in agents]
        results = [re.search(r"RESULT (\d+) (\d+)", p.communicate(timeout=240)[0]).groups() for p in procs]
        self.assertEqual(sorted(results), [("0", "0")] + [("3", "1")] * 7)
        winner = agents[results.index(("0", "0"))]
        self.assertEqual(self.ledger()["receipts"][TASK], winner.evidence())
        for agent in agents:
            result = agent.push()
            self.accept(result) if agent is winner else self.refuse(result, "no ownership evidence")

    def test_interrupted_stamp_is_repeated_with_the_same_receipt(self):
        a, = self.agents("a")
        self.accept(a.claim())
        a.work()
        before = a.file().read_bytes()
        self.accept(a.stamp())
        receipt = a.evidence()
        a.file().write_bytes(before)  # Stopped after the ledger write and before the report was saved.
        self.accept(a.stamp())
        self.assertEqual(a.evidence(), receipt)
        self.accept(a.push())

    def test_replacement_agent_continues_an_interrupted_session(self):
        a, b = self.agents("a", "b")
        old = claims.open_manager(a.repo, keyring=claims.default_keyring(a.repo))
        old.clock = lambda: time.time() - 10_000
        old.claim(TASK, session_id="s-a", holder="agent-a", branch=a.branch)
        a.work("working")
        self.accept(a.stamp())
        commit(a.repo, "checkpoint")
        git("push", "-q", "origin", a.branch, cwd=a.repo)
        self.accept(b.claim())
        git("fetch", "-q", "origin", cwd=b.repo)
        git("reset", "-q", "--hard", "origin/arena/a", cwd=b.repo)
        b.submit()

    def test_incomplete_return_leaves_no_receipt(self):
        a, = self.agents("a")
        self.accept(a.claim())
        a.work()
        data = json.loads(a.file().read_text())
        a.file().write_text(json.dumps(dict(data, checks=data["checks"][:1])))
        self.refuse(a.stamp(), "needs")
        self.assertEqual(self.ledger()["receipts"], {})


class IntegrationTests(SubmissionCase):
    def published(self, agent, task=TASK):
        raw = agent.file(task).read_bytes()
        return patch.object(finish.subprocess, "check_output", return_value=raw)

    def pull(self, agent, branch):
        """The committed head as GitHub describes its PR."""
        head = git("rev-parse", "HEAD", cwd=agent.repo)
        return head, {"headRefOid": head, "headRefName": branch, "title": f"[{TASK}] Replay", "isDraft": False,
                      "baseRefName": "main", "headRepository": {"nameWithOwner": returns.REPO}}

    def test_combined_pr_after_every_worker_released(self):
        a, b, lead = self.agents("a", "b", "lead")
        for agent, task in ((a, "11.002"), (b, "11.003")):
            self.accept(agent.claim(task))
            agent.submit(task=task)
            self.accept(agent.run("claims.py", "release", task, "--session-id", f"s-{agent.name}"))
        self.accept(lead.claim("11B.001"))
        git("fetch", "-q", "origin", cwd=lead.repo)
        for name in "ab":
            git("-c", "user.name=T", "-c", "user.email=t@example.org", "merge", "-q", "--no-ff", "-m", name,
                f"origin/arena/{name}", cwd=lead.repo)
        lead.work(task="11B.001")
        self.accept(lead.stamp(task="11B.001"))
        self.accept(lead.push("11B.001"))
        # A worker result without its recorded submission stops the combined PR too.
        data = json.loads(lead.file("11.003").read_text())
        data.pop("ownership")
        lead.file("11.003").write_text(json.dumps(data))
        commit(lead.repo, "strip")
        self.accept(lead.stamp(task="11B.001"))
        self.refuse(lead.push("11B.001"), "11.003 has no ownership evidence")

    def test_completion_tool_checks_open_submissions_only(self):
        a, = self.agents("a")
        self.accept(a.claim())
        a.submit()
        self.accept(a.run("claims.py", "release", TASK, "--session-id", "s-a"))
        with patch.dict(os.environ, SZM_OWNERSHIP_REMOTE=str(self.bare)), inside(a.repo):
            for branch, message in ((a.branch, None), ("arena/copy", "submitted from branch arena/a")):
                with self.published(a):
                    head, pr = self.pull(a, branch)
                    if message:
                        with self.assertRaisesRegex(ValueError, message):
                            finish.report(TASK, head, pr)
                    else:
                        finish.report(TASK, head, pr)
            data = json.loads(a.file().read_text())
            data.pop("ownership")
            a.file().write_text(json.dumps(data))
            commit(a.repo, "strip")
            with self.published(a):
                head, pr = self.pull(a, a.branch)
                finish.report(TASK, head)  # Already merged, for example before this rule.
                with self.assertRaisesRegex(ValueError, "no ownership evidence"):
                    finish.report(TASK, head, pr)

    def test_dispatch_does_not_treat_an_unowned_result_as_submitted(self):
        a, = self.agents("a")
        self.accept(a.claim())
        a.submit()
        receipts = self.ledger()["receipts"]

        head = git("rev-parse", "HEAD", cwd=a.repo)
        pr = returns.PullRequest(7, head, "url", a.branch, returns.REPO, "main", False, f"[{TASK}] Replay")
        real = subprocess.run

        def status(recorded):
            raw = a.file().read_bytes()

            def run(command, *args, **kw):
                return subprocess.CompletedProcess([], 0, raw) if command[0] == "gh" else real(command, *args, **kw)
            with patch.object(dispatch.subprocess, "run", side_effect=run):
                return dispatch.remote_status((TASK, head, self.base), recorded, pr, a.repo)
        self.assertEqual(status(receipts), "ready")
        self.assertEqual(status({}), "unowned")
        data = json.loads(a.file().read_text())
        data.pop("ownership")
        a.file().write_text(json.dumps(data))
        self.assertEqual(status(receipts), "unowned")
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(returns, "pull_requests", return_value={TASK: [(7, "e" * 40, "url")]}), \
                patch.object(dispatch, "remote_status", return_value="unowned"):
            label, issued, rows = dispatch.next_work(Path(folder), {11: [TASK]}, {10: self.base}, live=True, receipts=dict)
        self.assertEqual((label, issued), ("11", [TASK]))
        self.assertIn("stamp the tested result again", dispatch.recovery(TASK, rows[TASK]))


class CloneTests(SubmissionCase):
    def test_shared_ordinary_shallow_and_worktree_clones(self):
        for number, options in enumerate((["--shared"], ["--no-local"], ["--local"],
                                          ["--reference", str(self.folder / "seed")])):
            task = f"11.{number + 2:03}"
            agent = Agent(self, f"c{number}", *options)
            self.accept(agent.claim(task))
            agent.submit(task=task)
            self.assertNotRegex(git("fsck", "--connectivity-only", cwd=agent.repo), "missing|broken")
            self.assertNotIn("refs/claims", git("for-each-ref", cwd=agent.repo))
        tree = self.folder / "tree"
        git("worktree", "add", "-q", "-b", "arena/tree", str(tree), self.base, cwd=agent.repo)
        linked = object.__new__(Agent)
        linked.case, linked.name, linked.branch, linked.repo = self, "tree", "arena/tree", tree
        self.accept(linked.claim("11.007"))
        linked.submit(task="11.007")

    def test_clone_of_a_checkout_does_not_get_its_own_ledger(self):
        source, = self.agents("source")
        git("remote", "set-url", "origin", "https://user:secret@forge.invalid/team/forge.git", cwd=source.repo)
        copy = self.folder / "copy"
        for address in (str(source.repo), f"file://{source.repo}"):
            git("clone", "-q", "--shared" if address[0] == "/" else "--no-local", address, str(copy))
            with self.assertRaisesRegex(claims.StoreConfigError, "local copy of https://.*set-url origin") as caught:
                claims.open_manager(copy)
            self.assertNotIn("secret", str(caught.exception))
            shutil.rmtree(copy)
        self.assertNotIn("refs/claims", git("for-each-ref", cwd=source.repo))


class InstructionTests(unittest.TestCase):
    def test_prompts_never_offer_a_way_around_ownership(self):
        jobs, record = plan.load()
        for key in ("11.001", "2.001", "11B.001"):
            text = plan.prompt(key, jobs, record, "b" * 40)
            self.assertIn(f"--launch {key} ", text)
            self.assertIn("If ownership is unavailable or not activated, stop", text)
        files = [ROOT / "scripts/plan.py", ROOT / "scripts/claims.py", *(ROOT / "docs/engineering").glob("*.md"),
                 ROOT / "docs/reports/README.md", *(ROOT / "agent_plans").rglob("*.md"),
                 ROOT / "docs/reports/ops-readiness-2027-continuation/LAPTOP_PROMPT.md"]
        for file in files:
            text = re.sub(r"\s+", " ", file.read_text(encoding="utf-8"))
            self.assertNotRegex(text, r"(?i)open PRs are the only record|continue only if I agree", str(file))


if __name__ == "__main__":
    unittest.main()
