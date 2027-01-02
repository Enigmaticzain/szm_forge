"""Offline gate tests. No GitHub credentials, actual reviews, or writes."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import dispatch, finish, plan, returns
from scripts.test_returns import sample

HEAD, MAIN, MERGE = "a"*40, "b"*40, "c"*40
TASK = "11.001"
LOGIN = returns.REPO.split("/")[0]
CANDIDATE = finish.candidate


def connection(rows):
    return {"nodes": rows, "pageInfo": {"hasNextPage": False}}


def run(name, conclusion="SUCCESS", *, main=False):
    return dict(name=name, status="COMPLETED", conclusion=conclusion, checkSuite={
        "branch": {"name": "main" if main else "agent"},
        "workflowRun": {"event": "push" if main else "pull_request",
                        "workflow": {"name": finish.WORKFLOWS.get(name, "Other")}}})


def commit(main=False):
    names = finish.BASE_CHECKS | ({finish.FULL} if main else {"required-return"})
    return dict(oid=MERGE if main else HEAD, messageBody="",
                statusCheckRollup={"contexts": connection([run(n, main=main) for n in names])})


class FinishTests(unittest.TestCase):
    def setUp(self):
        self.head = commit()
        self.repo = {"ref": {"target": {"oid": MAIN}}, "viewerPermission": "ADMIN"}
        self.pr = dict(title="[11.001] Replay", headRefOid=HEAD, isDraft=False, state="OPEN",
                       mergeable="MERGEABLE", mergeStateStatus="CLEAN", mergeCommit=None,
                       headRepository={"nameWithOwner": returns.REPO}, author={"login": LOGIN}, mergedBy={"login": LOGIN},
                       reviewThreads=connection([]), latestOpinionatedReviews=connection([]),
                       commits={"nodes": [{"commit": self.head}]}, reviewDecision=None)
        self.record = dict(head=HEAD, task=TASK, reviewer="independent agent B",
                           scope="checked all touched paths", negative="invalid option refused",
                           replay="replayed fixture and compared BOM", verdict="pass")
        self.data = sample(TASK, dispatch.SOURCE, "d"*40)
        self.data["owner"] = "agent A"
        for name, result in (("inspect", (self.repo, self.pr, TASK, LOGIN)),
                             ("report", self.data), ("candidate", None), ("on_main", True),
                             ("published_replay", None),
                             ("api", dict(object={"sha": MAIN}, merged=True, sha=MERGE, permission="write"))):
            mock = patch.object(finish, name, return_value=result)
            setattr(self, name, mock.start())
            self.addCleanup(mock.stop)

    def maintenance(self):
        task = "ops-example"
        self.inspect.return_value = self.repo, self.pr, task, LOGIN
        self.record.update(task=task, reviewer="AI reviewer B")
        self.data["task"] = task
        rows = self.head["statusCheckRollup"]["contexts"]["nodes"]
        for name, workflow in finish.OPS_CHECKS.items():
            check = run(name)
            check["checkSuite"]["workflowRun"]["workflow"]["name"] = workflow
            rows.append(check)
        return rows

    def test_maintenance_needs_owner_authorization_and_exact_independent_replay(self):
        self.maintenance()
        for authorized, review in ((None, self.record), (HEAD, None), (MAIN, self.record),
                                   (HEAD, dict(self.record, head=MAIN)),
                                   (HEAD, dict(self.record, reviewer="agent A"))):
            with self.subTest(authorized=authorized, review=review), self.assertRaises(ValueError):
                finish.follow(7, HEAD, review, owner_authorized=authorized)
        self.api.assert_not_called()
        self.assertEqual(finish.follow(7, replay=self.record, owner_authorized=HEAD)[0], "ELIGIBLE")
        self.api.assert_not_called()
        self.assertEqual(finish.follow(7, HEAD, self.record, owner_authorized=HEAD)[0], "VERIFY_MAIN")
        body = self.api.call_args.args[-1].removeprefix("commit_message=")
        self.assertEqual(json.loads(body.removeprefix(finish.PREFIX)), self.record)
        self.pr.update(state="MERGED", mergeCommit=dict(commit(True), messageBody=body))
        self.assertEqual(finish.follow(7)[0], "DONE")

    def test_owner_authorization_does_not_override_github_or_security_checks(self):
        rows = self.maintenance()

        def attempt():
            return finish.follow(7, HEAD, self.record, owner_authorized=HEAD)[0]

        self.pr["reviewDecision"] = "REVIEW_REQUIRED"
        self.assertEqual(attempt(), "REVIEW")
        self.pr.update(reviewDecision=None, mergeStateStatus="BLOCKED")
        self.assertEqual(attempt(), "ROUTE")
        self.pr.update(mergeStateStatus="CLEAN", reviewThreads=connection([{"isResolved": False}]))
        self.assertEqual(attempt(), "REPAIR")
        self.pr.update(reviewThreads=connection([]))
        for row in rows[-len(finish.OPS_CHECKS):]:
            row["conclusion"] = "SKIPPED"
            self.assertEqual(attempt(), "REPAIR")
            row["conclusion"] = "SUCCESS"
            row["checkSuite"]["workflowRun"]["event"] = "push"
            self.assertEqual(attempt(), "WAIT_CI")
            row["checkSuite"]["workflowRun"]["event"] = "pull_request"
        self.repo["viewerPermission"] = "WRITE"
        with self.assertRaises(ValueError):
            attempt()
        self.repo["viewerPermission"] = "ADMIN"
        for key, value in (("headRepository", {"nameWithOwner": "fork/repo"}), ("author", {"login": "other"})):
            with patch.dict(self.pr, {key: value}), self.assertRaises(ValueError):
                attempt()
        self.api.assert_not_called()

    def test_owner_flag_cannot_move_numbered_work_or_skip_second_read(self):
        with self.assertRaises(ValueError):
            finish.follow(7, HEAD, self.record, owner_authorized=HEAD)
        self.maintenance()
        self.inspect.side_effect = [self.inspect.return_value,
                                    (self.repo, dict(self.pr, headRefOid=MAIN), "ops-example", LOGIN)]
        with self.assertRaisesRegex(ValueError, "Head changed"):
            finish.follow(7, HEAD, self.record, owner_authorized=HEAD)
        self.api.assert_not_called()

    def test_maintenance_candidate_checks_unique_submission_without_numbered_claim(self):
        self.maintenance()
        with patch.object(returns, "git", side_effect=lambda cmd, *_: MAIN if cmd == "rev-parse" else ""), \
                patch.object(plan, "verify_checkout"), patch.object(returns, "obtain"), \
                patch.object(returns, "pull_requests") as prs, patch.object(finish, "submitted") as submitted:
            prs.return_value = {"ops-example": [(7, HEAD, ""), (8, HEAD, "")]}
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                CANDIDATE("ops-example", 7, self.pr, MAIN, self.data)
            prs.return_value["ops-example"].pop()
            submitted.return_value = {}
            with self.assertRaisesRegex(ValueError, "return changed"):
                CANDIDATE("ops-example", 7, self.pr, MAIN, self.data)
            submitted.return_value = self.data
            with patch.object(returns, "contains", return_value=False), self.assertRaisesRegex(ValueError, "retest"):
                CANDIDATE("ops-example", 7, self.pr, MAIN, self.data)
            with patch.object(returns, "contains", return_value=True):
                CANDIDATE("ops-example", 7, self.pr, MAIN, self.data)
            submitted.assert_called_with(MAIN, self.pr)

    def test_draft_failure_missing_and_pending_cannot_write(self):
        self.pr["isDraft"] = True
        self.assertEqual(finish.follow(7, HEAD)[0], "REPAIR")
        self.pr["isDraft"] = False
        rows = self.head["statusCheckRollup"]["contexts"]["nodes"]
        row = rows.pop()
        self.assertEqual(finish.follow(7, HEAD)[0], "WAIT_CI")
        rows.append(row)
        row["status"] = "IN_PROGRESS"
        self.assertEqual(finish.follow(7, HEAD)[0], "WAIT_CI")
        row["status"] = "COMPLETED"
        for verdict in ("FAILURE", "CANCELLED", "SKIPPED", "NEUTRAL"):
            row["conclusion"] = verdict
            self.assertEqual(finish.follow(7, HEAD)[0], "REPAIR")
        self.api.assert_not_called()

    def test_no_self_approval_stale_review_or_open_threads(self):
        item = dict(author={"login": LOGIN}, state="APPROVED", commit={"oid": HEAD})
        self.pr["latestOpinionatedReviews"] = connection([item])
        self.assertEqual(finish.follow(7, HEAD)[0], "REVIEW")
        item["author"]["login"] = "reviewer"
        item["commit"]["oid"] = MAIN
        self.assertEqual(finish.follow(7, HEAD)[0], "REVIEW")
        item["state"] = "CHANGES_REQUESTED"
        self.assertEqual(finish.follow(7, HEAD, self.record)[0], "REPAIR")
        item.update(state="APPROVED", commit={"oid": HEAD})
        self.pr["reviewThreads"] = connection([{"isResolved": False}])
        self.assertEqual(finish.follow(7, HEAD, self.record)[0], "REPAIR")
        self.pr.update(reviewThreads=connection([]), reviewDecision="REVIEW_REQUIRED")
        self.assertEqual(finish.follow(7, HEAD, self.record)[0], "REVIEW")
        self.api.assert_not_called()
        self.pr["reviewDecision"] = "APPROVED"
        self.repo["viewerPermission"] = "READ"
        self.assertEqual(finish.follow(7, HEAD)[0], "ROUTE")
        self.candidate.assert_not_called()

    def test_invalid_replay_or_changed_head_stops_integration(self):
        for rec in (dict(self.record, head=MERGE), dict(self.record, reviewer="Agent A"),
                    dict(self.record, negative="-"), dict(self.record, verdict="fail")):
            with self.assertRaises(ValueError):
                finish.follow(7, HEAD, rec)
        self.inspect.side_effect = [self.inspect.return_value,
                                    (self.repo, dict(self.pr, headRefOid=MAIN), TASK, LOGIN)]
        with self.assertRaisesRegex(ValueError, "Head changed"):
            finish.follow(7, HEAD, self.record)
        self.api.assert_not_called()

    def structured(self, **overrides):
        record = dict(task=TASK, head=HEAD, reviewer="independent agent B", verdict="pass",
                      negative="invalid option refused with no state change", scope="checked all touched paths",
                      criteria=[dict(tag="C2", procedure="replayed the fixture from clean state and compared endpoint and pose measurements",
                                     expected="endpoint and pose match the reference values", observed="endpoint and pose matched within tolerance, exit 0",
                                     verdict="pass")])
        record.update(overrides)
        return record

    def test_pending_reviewer_row_needs_an_independent_replay_that_reports_it(self):
        self.data["checks"].append(dict(command="independent replay", expected="[C2] A separate reviewer repeats it.",
                                        observed="not run by the author", result="not-run"))
        self.assertEqual(finish.follow(7)[0], "REVIEW")
        # Legacy free-text record, even mentioning [C2], is no longer evidence.
        with self.assertRaisesRegex(ValueError, "structured record"):
            finish.follow(7, HEAD, self.record)
        self.api.assert_not_called()
        self.assertEqual(finish.follow(7, HEAD, self.structured())[0], "VERIFY_MAIN")

    def test_generic_github_approval_cannot_satisfy_mandatory_criteria(self):
        # 11.006/C2 reproduction: a distinct APPROVED review with no
        # per-criterion evidence must yield REVIEW, not ELIGIBLE/DONE.
        self.data["checks"].append(dict(command="independent replay", expected="[C2] A separate reviewer repeats it.",
                                        observed="not run by the author", result="not-run"))
        self.pr["latestOpinionatedReviews"] = connection(
            [dict(author={"login": "reviewer"}, state="APPROVED", commit={"oid": HEAD}, body="Looks good")])
        self.pr["reviewDecision"] = "APPROVED"
        self.assertEqual(finish.follow(7, HEAD)[0], "REVIEW")
        # Self-filled reviewer row (pass by the author) also needs evidence.
        self.data["checks"][-1].update(result="pass", observed="author measured it")
        self.assertEqual(finish.follow(7, HEAD)[0], "REVIEW")
        self.assertEqual(finish.follow(7, HEAD, self.structured())[0], "VERIFY_MAIN")

    def test_structured_record_rejects_wrong_head_reviewer_and_missing_fields(self):
        self.data["checks"].append(dict(command="independent replay", expected="[C2] A separate reviewer repeats it.",
                                        observed="not run by the author", result="not-run"))
        for bad in (self.structured(head=MERGE), self.structured(reviewer="Agent A"),
                    self.structured(criteria=[dict(tag="C2", procedure="short", expected="x", observed="y", verdict="pass")]),
                    self.structured(criteria=[]), self.structured(verdict="fail")):
            with self.assertRaises(ValueError):
                finish.follow(7, HEAD, bad)
        self.api.assert_not_called()

    def test_draft_review_may_begin_but_integration_stays_blocked(self):
        self.pr["isDraft"] = True
        self.assertEqual(finish.follow(7)[0], "REVIEW")
        self.assertEqual(finish.follow(7, HEAD)[0], "REPAIR")

    def test_main_advanced_or_permission_denied_never_reports_success(self):
        self.api.return_value = {"object": {"sha": MERGE}}
        with self.assertRaisesRegex(ValueError, "Main advanced"):
            finish.follow(7, HEAD, self.record)
        self.assertEqual(self.api.call_count, 1)
        self.api.side_effect = [{"object": {"sha": MAIN}}, ValueError("permission denied")]
        with self.assertRaisesRegex(ValueError, "permission denied"):
            finish.follow(7, HEAD, self.record)

    def test_merge_once_verify_and_repeat_read_only(self):
        self.assertEqual(finish.follow(7, HEAD, self.record)[0], "VERIFY_MAIN")
        args = self.api.call_args.args
        self.assertIn(f"sha={HEAD}", args)
        self.assertIn("merge_method=merge", args)
        self.pr.update(state="MERGED", mergeCommit=commit(True))
        self.api.reset_mock()
        self.assertEqual(finish.follow(7)[0], "REVIEW")
        merge = self.pr["mergeCommit"]
        merge["messageBody"] = args[-1].removeprefix("commit_message=")
        self.pr["author"] = {"login": "someone-else"}
        self.assertEqual(finish.follow(7)[0], "REVIEW")
        self.pr["author"] = {"login": LOGIN}
        rows = merge["statusCheckRollup"]["contexts"]["nodes"]
        other = run("verify-stack", "FAILURE", main=True)
        other["checkSuite"]["branch"]["name"] = "different-branch"
        rows.append(other)
        for _ in range(2):
            self.assertEqual(finish.follow(7)[0], "DONE")
        rows[0]["conclusion"] = "FAILURE"
        self.assertEqual(finish.follow(7)[0], "REPAIR")
        self.on_main.return_value = False
        self.assertEqual(finish.follow(7)[0], "VERIFY_MAIN")
        self.api.assert_not_called()

    def test_merged_pr_accepts_supplied_post_merge_replay(self):
        # #191 class: merged through the UI with no replay in the merge
        # commit. The integrator's trusted record can now verify it
        # without --integrate and without any write.
        self.pr.update(state="MERGED", mergeCommit=commit(True))
        self.assertEqual(finish.follow(7)[0], "REVIEW")
        self.assertEqual(finish.follow(7, None, self.record)[0], "DONE")
        with self.assertRaises(ValueError):
            finish.follow(7, None, dict(self.record, reviewer="agent A"))
        self.api.assert_not_called()

    def test_merged_pr_accepts_published_review_record(self):
        self.pr.update(state="MERGED", mergeCommit=commit(True))
        self.published_replay.return_value = finish.PREFIX + "{}"
        self.assertEqual(finish.follow(7)[0], "DONE")
        self.published_replay.assert_called_once_with(TASK, HEAD, "agent A", [])
        self.api.assert_not_called()

    def test_merged_pr_with_unfinished_return_routes_to_followup(self):
        # 14.002/17.001 class: merged with a working return. finish must
        # not crash with pre-merge CHECK wording; it routes to a linked
        # follow-up PR that can actually be written.
        self.pr.update(state="MERGED", mergeCommit=commit(True))
        self.report.side_effect = ValueError(f"{TASK} is unfinished. Keep its PR in draft.")
        state, message = finish.follow(7)
        self.assertEqual(state, "REPAIR")
        self.assertIn("linked follow-up PR", message)
        self.assertNotIn("Keep its PR in draft", message)

    def test_merged_pr_with_only_generic_approval_still_needs_c2_evidence(self):
        self.data["checks"].append(dict(command="independent replay", expected="[C2] A separate reviewer repeats it.",
                                        observed="not run by the author", result="not-run"))
        self.pr.update(state="MERGED", mergeCommit=commit(True))
        self.pr["latestOpinionatedReviews"] = connection(
            [dict(author={"login": "reviewer"}, state="APPROVED", commit={"oid": HEAD}, body="LGTM")])
        self.assertEqual(finish.follow(7)[0], "REVIEW")

    def test_workflow_identity_and_superseded_packet(self):
        rows = self.head["statusCheckRollup"]["contexts"]["nodes"]
        packet = run("prepare", "CANCELLED")
        packet["checkSuite"]["workflowRun"]["workflow"]["name"] = "Forge dispatch"
        rows.append(packet)
        self.assertIsNone(finish.ci(self.head, False))
        rows[0]["checkSuite"]["workflowRun"]["workflow"]["name"] = "Imitation"
        self.assertEqual(finish.ci(self.head, False)[0], "WAIT_CI")


class CoverageTests(unittest.TestCase):
    def test_map_plan_and_missing_negative(self):
        jobs, _ = plan.load()
        for key, job in jobs.items():
            if job.group >= 10:
                self.assertIn("finish.py", job.text)
                self.assertIn("[negative]", returns.checklist(key))
        batches = plan.cycle.execution_batches(jobs)
        for n, ids in batches.items():
            fields = returns.checklist(f"{n}B.001")
            for key in ids:
                self.assertIn(f"[{key}]", fields)
        self.assertIn("[10.024]", returns.checklist("11B.001"))
        expected = returns.checklist(TASK)
        row = sample(TASK, dispatch.SOURCE, HEAD)
        row["checks"] = [dict(c, command="test", observed="5 mm", result="pass") for c in returns.rows_for(expected)]
        returns.coverage(row, expected)
        row["checks"][-1]["result"] = "skip"
        with self.assertRaisesRegex(ValueError, "skipped"):
            returns.coverage(row, expected)
        row["checks"].pop()
        with self.assertRaisesRegex(ValueError, "negative"):
            returns.coverage(row, expected)

    def test_coverage_accepts_ascii_symbols_for_brief_symbols(self):
        # 21.001 regression: the brief says "M8 × 1.25 ... ≤250 ms" and the
        # merged ready return typed "x" and "<=". Exact matching made the
        # merged PR permanently CHECK; a genuinely different criterion
        # must still fail.
        expected = returns.checklist("21.001")
        row = sample("21.001", dispatch.SOURCE, HEAD)
        row["checks"] = [dict(c, command="test", observed="measured", result="pass")
                         for c in returns.rows_for(expected)]
        for check in row["checks"]:
            check["expected"] = check["expected"].replace("×", "x").replace("≤", "<=")
        returns.coverage(row, expected)
        row["checks"][1]["expected"] = "[C2] An entirely different criterion about elephants"
        with self.assertRaisesRegex(ValueError, r"\[C2\]"):
            returns.coverage(row, expected)

    def test_live_integration_continues_existing_pr(self):
        with tempfile.TemporaryDirectory() as tmp:
            prs = {TASK: [(1, HEAD, "url")], "11B.001": [(2, MERGE, "url")]}
            with patch.object(returns, "pull_requests", return_value=prs), \
                    patch.object(dispatch, "remote_status", side_effect=["ready", "working"]):
                stage, ids, rows = dispatch.next_work(Path(tmp), {11: [TASK]}, {10: dispatch.SOURCE}, live=True)
            self.assertEqual((stage, ids), ("11B", ["11B.001"]))
            self.assertIn('finish.py" 2', dispatch.recovery(ids[0], rows[ids[0]]))

    def test_published_return_does_not_reissue_even_with_stale_pr(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / returns.path(TASK)
            file.parent.mkdir(parents=True)
            file.write_text(json.dumps(sample(TASK, dispatch.SOURCE, HEAD)))
            with patch.object(returns, "pull_requests", return_value={TASK: [(2, HEAD, "url")]}):
                stage, ids, rows = dispatch.next_work(root, {11: [TASK, "11.002"]}, {10: dispatch.SOURCE}, live=True)
            self.assertEqual((stage, ids, rows[TASK]["state"]), ("11", ["11.002"], "published"))

    def test_old_ready_reports_keep_the_existing_pr_and_require_new_evidence(self):
        old = sample(TASK, dispatch.SOURCE, HEAD)
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, json.dumps(old))):
            self.assertEqual(dispatch.remote_status((TASK, HEAD, dispatch.SOURCE)), "refresh-evidence")



class DeliveryRehearsal(unittest.TestCase):
    """Synthetic GitHub only. Real local Git objects, leases, receipts and CLI policies."""

    def test_only_original_archived_231_receipt_can_move(self):
        receipt = dict(branch=dispatch.RETIRED_231, tested="9d909c3a299a37ff79669778cdf8983f76009897",
                       receipt="75fe92a5f56442dab69a7d610a4a83ab")
        self.assertTrue(dispatch.retired_231('24.001', receipt))
        for key in receipt:
            self.assertFalse(dispatch.retired_231('24.001', receipt | {key: "changed"}))
        self.assertFalse(dispatch.retired_231('14.001', receipt))

    def test_delivery_matches_upstream_attempt_after_main_advances(self):
        from scripts import closeout
        title = f'delivery {HEAD} build 7 attempt 2'
        build = [HEAD,'main','push','fixture',7,2,'batch','completed','success']

        def workflow(number, result, status='completed', name=title):
            return [MAIN,'main','workflow_run','fixture',number,1,name,status,result]

        def job(run, result, status='completed', steps=None):
            return [MAIN,run,1,'delivery',status,result,
                    [f'Verified assignment {HEAD}'] if steps is None else steps]

        def pages(*rows):
            return '\n'.join(map(json.dumps, rows))

        with patch.object(closeout.subprocess, 'check_output') as call:
            passed = workflow(2,'success')
            for previous in ('success','failure'):
                call.side_effect = [pages(build),pages(passed,workflow(1,previous)),pages(job(2,'success'))]
                closeout.verify_delivery(HEAD)
                self.assertNotIn('head_sha=',call.call_args_list[-2].args[0][3])
                self.assertIn('/runs/2/attempts/1/jobs',call.call_args.args[0][3])
                self.assertIn('.jobs[]',call.call_args.args[0][-1])
            for newer in (workflow(3,'failure'),workflow(3,None,'in_progress')):
                call.side_effect = [pages(build), pages(passed,newer)]
                with self.assertRaisesRegex(ValueError,'Await successful delivery'):
                    closeout.verify_delivery(HEAD)
            for latest in (job(2,'failure'),job(2,None,'queued'),job(3,'success'),job(2,'success',steps=[])):
                call.side_effect = [pages(build),pages(passed),pages(job(1,'success'),latest)]
                with self.assertRaisesRegex(ValueError,'Await successful delivery'):
                    closeout.verify_delivery(HEAD)
            for name in (title.replace(HEAD,MAIN),title.replace('attempt 2','attempt 1'),'Verify delivery on main'):
                other = workflow(3,'success',name=name)
                other[0] = HEAD  # Same default-branch tip, but a different upstream build.
                call.side_effect = [pages(build),pages(other)]
                with self.assertRaisesRegex(ValueError,'Await successful delivery'):
                    closeout.verify_delivery(HEAD)

    def test_preserve_changed_protected_and_dependent_branches(self):
        from scripts import closeout
        remote = {'main': MAIN, 'topic': HEAD}
        for delta, opened, active, protected in [
                ({'topic': MERGE}, {}, {}, False),
                ({}, {1: ('child', 'topic')}, {}, False),
                ({}, {1: ('topic', 'main')}, {}, False),
                ({}, {}, {'other': {'branch': 'topic'}}, False),
                ({}, {}, {}, True)]:
            with self.subTest(delta=delta, opened=opened, active=active), self.assertRaises(ValueError):
                closeout.safe_ref(lambda _: dict(protected=protected, commit=dict(sha=HEAD)),
                                  'topic', HEAD, opened, active, remote | delta)

    def test_main_history_does_not_hide_a_direct_branch_dependency(self):
        from contextlib import chdir
        from scripts import closeout
        git = returns.git
        with tempfile.TemporaryDirectory() as folder, chdir(folder):
            git('init', '-q', '-b', 'main')
            git('config', 'user.name', 'Fixture')
            git('config', 'user.email', 'fixture@example.invalid')
            git('remote', 'add', 'origin', '.')
            tree = git('write-tree')

            def commit(name, *parents):
                return git('commit-tree', tree, '-m', name, *(arg for p in parents for arg in ('-p', p)))

            base = commit('before')
            unrelated = commit('previous topic', base)
            prior = commit('previous merge', base, unrelated)
            earlier = commit('draft submission', prior)
            worker = commit('submission', earlier)
            sibling = commit('other worker based on draft', earlier)
            gate = commit('combined', prior, worker, sibling)
            received = commit('receiving merge', prior, gate)
            later = commit('later independent topic', received)
            mixed = commit('later topic with a separate path to draft', received, sibling)
            main = commit('newer main', received, later, mixed)
            intermediate = commit('fork of draft submission', earlier)
            direct = commit('fork of worker', worker)
            ordinary = commit('unrelated work', base)
            def api(_):
                return dict(protected=False, commit=dict(sha=worker))

            remote = dict(main=main, topic=worker)
            with self.assertRaisesRegex(ValueError, 'unmerged tip'):
                closeout.safe_ref(api, 'topic', worker, {}, {}, remote | dict(main=base))
            with self.assertRaisesRegex(ValueError, 'Git could not resolve'):
                closeout.depends_on_topic(worker, '0'*40, main)
            for child in (commit('after merge', received), commit('on current main', main),
                          commit('fork of previous topic', unrelated),
                          commit('refreshed from main', ordinary, received)):
                closeout.safe_ref(api, 'topic', worker, {1:('child','main')}, {}, remote | dict(child=child))
            for child in (direct, commit('fork of combined head', gate),
                          commit('refresh dependent from main', direct, main),
                          intermediate, commit('refresh draft fork from main', intermediate, main)):
                with self.subTest(child=git('show', '-s', '--format=%s', child)):
                    with self.assertRaisesRegex(ValueError, 'dependent branch child'):
                        closeout.safe_ref(api, 'topic', worker, {}, {}, remote | dict(child=child))

            for upstream, parent, expected in (
                    (worker, sibling, True), (gate, sibling, True), (worker, mixed, True),
                    (worker, later, False), (gate, later, False), (later, later, True)):
                fork = commit('indirect fork', parent)
                for child in (fork, commit('refreshed indirect fork', fork, main)):
                    with self.subTest(upstream=upstream, parent=parent, tip=child):
                        self.assertEqual(closeout.depends_on_topic(upstream, child, main), expected)

            # A clock-skewed merge history where a date-ordered exclusion
            # walk can omit the separate edge back to the draft.
            import os

            def skew(seconds, *parents):
                with patch.dict(os.environ, GIT_COMMITTER_DATE=f'@{1690000000 + seconds} +0000'):
                    return commit(str(seconds), *parents)

            root = skew(887376)
            with self.assertRaisesRegex(ValueError, 'Cannot prove branch ancestry'):
                closeout.depends_on_topic(worker, root, main)
            before = skew(657229, root, skew(566069, skew(301337, skew(105481, root))))
            draft = skew(709571, before)
            submission = skew(589918, draft)
            merged = skew(28483, before, submission)
            current = skew(545861, merged, skew(822773, skew(481359, skew(447505, merged))))
            refreshed = skew(848414, skew(820326, draft), current)
            self.assertTrue(closeout.depends_on_topic(submission, refreshed, current))
            self.assertFalse(closeout.depends_on_topic(submission, skew(840000, current), current))

    def test_batch_to_verified_successor(self):
        self.rehearse(correction=False)

    def test_failed_receiving_build_needs_verified_linked_correction(self):
        self.rehearse(correction=True)

    def rehearse(self, *, correction):
        from contextlib import chdir, ExitStack
        import shutil
        from types import SimpleNamespace
        from scripts import claims, closeout
        jobs, record = plan.load()
        batches = plan.cycle.execution_batches(jobs)
        workers, gate = list(batches[14]), '14B.001'
        keys = workers + [gate]
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp) / 'control'
            root.mkdir()
            stack.enter_context(chdir(root))
            git = returns.git
            git('init', '-q', '-b', 'main')
            git('config', 'user.email', 'test@example.invalid')
            git('config', 'user.name', 'Fixture')
            git('init', '--bare', '-q', '../remote')
            git('remote', 'add', 'origin', '../remote')

            def save(message):
                git('add', '--', '.')
                git('commit', '-qm', message)
                return git('rev-parse', 'HEAD')

            for key in keys:
                brief = Path('agent_plans/sets') / key.split('.')[0] / (key + '.md')
                brief.parent.mkdir(exist_ok=True, parents=True)
                shutil.copy(repo / brief, brief)
            base = save('synthetic issued product')
            git('push', '-q', 'origin', 'main')
            manager = claims.ClaimManager(claims.MemoryStore(), keyring=claims.MemoryKeyring())
            comments, prs, delivery = {}, {}, {}
            calls = []
            repository = dict(ref={'target': {'oid': base}}, viewerPermission='ADMIN')
            source = {13: base}

            def respond(path, expression):
                if path.startswith('pulls?'):
                    return [[num, pr['title'], pr['state'].lower(), returns.REPO, pr['headRefName'],
                             pr['headRefOid'], 'main', pr['state'] == 'MERGED'] for num, pr in prs.items()
                            if 'state=all' in path or pr['state'] == 'OPEN']
                if path.startswith('issues?'):
                    return []
                if path.startswith('issues/'):
                    return comments.get(path, [])
                if path.startswith('actions/workflows/full-build-release.yml/'):
                    sha = path.split('head_sha=')[1].split('&')[0]
                    return [[sha,'main','push','fixture',7,1,'build','completed','success']]
                if path.startswith('actions/workflows/verify-delivery.yml/'):
                    return [[MAIN,'main','workflow_run','fixture',n,1,
                             f"delivery {p['mergeCommit']['oid']} build 7 attempt 1",
                             'completed',delivery.get(p['mergeCommit']['oid'],'success')]
                            for n,p in prs.items() if p.get('mergeCommit')]
                if path.startswith('actions/runs/'):
                    n = int(path.split('/')[2])
                    sha = prs[n]['mergeCommit']['oid']
                    return [[MAIN,n,1,'delivery','completed','success',[f'Verified assignment {sha}']]]
                raise AssertionError(path)

            def api(*args):
                if args[0].endswith('ref/heads/main'):
                    return dict(object={'sha': git('rev-parse', 'origin/main')})
                if '/branches/' in args[0]:
                    return dict(protected=False, commit=dict(sha=git('rev-parse', args[0].split('/')[-1])))
                verb, path = args[1], args[2].split(returns.REPO + '/')[1]
                num = int(path.split('/')[1])
                if verb == 'POST':
                    comments.setdefault(path + '?per_page=100', []).append([LOGIN, args[-1][5:]])
                    return {}
                if verb == 'PATCH':
                    prs[num]['state'] = 'CLOSED'
                    return {}
                self.assertEqual(verb, 'PUT')
                calls.append(num)
                self.assertEqual(args[4], 'sha=' + head)
                git('merge', '--no-ff', '-qm', 'fixture merge', head)
                git('push', '-q', 'origin', 'main')
                sha = git('rev-parse', 'HEAD')
                repository['ref']['target']['oid'] = sha
                prs[num].update(state='MERGED', mergeCommit=checks(sha, True) |
                                dict(messageBody=args[-1].removeprefix('commit_message=')))
                return dict(merged=True, sha=sha)

            def checks(sha, main=False):
                result = commit(main)
                result['oid'] = sha
                for name, workflow in finish.OPS_CHECKS.items():
                    if main and not name.startswith(('Repository', 'Security')):
                        continue
                    item = run(name, main=main)
                    item['checkSuite']['workflowRun']['workflow']['name'] = workflow
                    result['statusCheckRollup']['contexts']['nodes'].append(item)
                return result

            def inspect(num):
                return repository, prs[num], keys[num-1], LOGIN

            def report(key, sha, submission=None):
                if submission:
                    return finish.submitted(repository['ref']['target']['oid'], submission)
                return returns.parse(git('show', f'{sha}:{returns.path(key)}'))

            def pulls():
                return {keys[n-1]: [returns.PullRequest(n, pr['headRefOid'], 'fixture', pr['headRefName'],
                        returns.REPO, 'main', False, pr['title'])] for n, pr in prs.items() if pr['state']=='OPEN'}

            def status(item, receipts, pr, cwd):
                row = finish.submitted(base, prs[pr.number])
                return 'ready' if row['base'] == item[2] else 'wrong-base'

            for mod, name, fn in [(claims, 'open_manager', lambda *a: manager),
                                  (returns, 'pull_requests', pulls), (returns, 'ownership', lambda: claims),
                                  (dispatch, 'remote_status', status), (closeout, 'pages', respond),
                                  (finish, 'inspect', inspect), (finish, 'api', api),
                                  (finish, 'report', report), (finish, 'on_main', returns.contains),
                                  (plan, 'working_products', lambda jobs: source),
                                  (plan, 'load', lambda: (jobs, record))]:
                stack.enter_context(patch.object(mod, name, fn))
            stack.enter_context(patch.object(plan, 'ROOT', root))
            stack.enter_context(patch.object(plan, 'CHECKOUT', root))
            self.assertEqual(dispatch.next_work(root, batches, source, live=True)[:2], ('14', workers))
            for num, key in enumerate(keys, 1):
                branch = 'fixture' + str(num)
                holder = 'writer' + str(num)
                args = SimpleNamespace(launch=key, holder=holder, branch=branch, session_id=None)
                if key == gate:
                    self.assertEqual(dispatch.next_work(root, batches, source, live=True)[:2], ('14B', [gate]))
                plan.launch(args, jobs, record, source, manager, {})
                session = manager.held_here(key)
                plan.launch(args, jobs, record, source, manager, manager.active_claims())
                self.assertEqual(session, manager.held_here(key))
                git('switch', '-qc', branch, base)
                if key == gate:
                    for worker in range(1, num):
                        git('merge', '-q', '--no-ff', '-m', 'combine worker', 'fixture'+str(worker))
                Path(key).write_text('synthetic change')
                tested = save('synthetic tested revision')
                row = sample(key, base, tested)
                row.update(owner=holder, checks=[dict(c, command='synthetic check', observed='fixture',
                           result='pass') for c in returns.rows_for(returns.checklist(key))])
                with self.assertRaises(claims.ClaimConflict):
                    returns.submit(row | dict(base='f'*40), manager, session)
                returns.submit(row, manager, session)
                file = returns.path(key)
                file.parent.mkdir(exist_ok=True, parents=True)
                file.write_text(json.dumps(row))
                head = save('return only')
                git('push', '-q', 'origin', branch)
                prs[num] = dict(title=f'[{key}] fixture', headRefOid=head, isDraft=False,
                    headRefName=branch, baseRefName='main', headRepository=dict(nameWithOwner=returns.REPO),
                    author=dict(login=LOGIN), mergedBy=dict(login=LOGIN), reviewDecision=None,
                    reviewThreads=connection([]), latestOpinionatedReviews=connection([]),
                    mergeable='MERGEABLE', mergeStateStatus='CLEAN', state='OPEN',
                    commits=dict(nodes=[dict(commit=checks(head))]))
                git('switch', '-q', 'main')
                manager.release(key, session_id=session)

            replay = dict(task=gate, reviewer='synthetic reviewer', head=head, verdict='pass',
                          negative='fixture rejected wrong input', scope='synthetic test only',
                          criteria=[dict(tag=t, procedure='synthetic fixture replay', expected='fixture expected',
                                         observed='fixture measured', verdict='pass') for t in returns.review_tags(row)])
            # Even a JSON-equivalent rewrite would invalidate cleanup after the merge.
            git('switch', '-q', '--detach', tested)
            original_file = returns.path(workers[0])
            original_file.write_text(json.dumps(json.loads(original_file.read_text()), indent=2))
            rewritten = save('synthetic formatting change')
            git('switch', '-q', 'main')
            with self.assertRaisesRegex(ValueError, 'Repair and replay'):
                finish.require_submissions(workers, row | dict(tested=rewritten))
            self.assertEqual(finish.follow(num)[0], 'REVIEW')
            own_work = replay | dict(reviewer="Writer1")
            with self.assertRaisesRegex(ValueError, 'independent of'):
                finish.follow(num, head, own_work)
            self.assertFalse(finish._review_body_evidence(
                {'body': finish.PREFIX + json.dumps(own_work)}, gate, head, holder, returns.review_tags(row)))
            failed = prs[1]['commits']['nodes'][0]['commit']['statusCheckRollup']['contexts']['nodes'][0]
            failed['conclusion'] = 'FAILURE'
            with self.assertRaisesRegex(ValueError, 'Resolve checks'):
                finish.follow(num, head, replay)
            repair = SimpleNamespace(launch=workers[0], holder='writer1', branch='other', session_id=None)
            with self.assertRaises(ValueError):
                plan.launch(repair, jobs, record, source, manager, {})
            repair.branch = 'fixture1'
            plan.launch(args, jobs, record, source, manager, {})
            with self.assertRaises(claims.ClaimConflict):
                plan.launch(repair, jobs, record, source, manager, manager.active_claims())
            manager.release(gate, session_id=manager.held_here(gate))
            plan.launch(repair, jobs, record, source, manager, {})
            self.assertEqual(manager.get(workers[0])['pr_number'], 1)
            manager.release(workers[0], session_id=manager.held_here(workers[0]))
            failed['conclusion'] = 'SUCCESS'
            with self.assertRaises(ValueError):
                finish.follow(num, head, replay | dict(reviewer=holder))
            with self.assertRaises(ValueError):
                finish.follow(num, head, replay | dict(criteria=replay['criteria'][:-1]))
            with self.assertRaises(ValueError):
                finish.follow(num, 'f'*40, replay)
            prs[num]['mergeable'] = 'CONFLICTING'
            self.assertEqual(finish.follow(num, head, replay)[0], 'REPAIR')
            prs[num]['mergeable'] = 'MERGEABLE'
            failing = prs[num]['commits']['nodes'][0]['commit']['statusCheckRollup']['contexts']['nodes'][0]
            failing['conclusion'] = 'FAILURE'
            self.assertEqual(finish.follow(num, head, replay)[0], 'REPAIR')
            failing['conclusion'] = 'SUCCESS'
            original = prs[1]['headRefOid']
            prs[1]['headRefOid'] = 'b'*40
            with self.assertRaises(ValueError):
                finish.follow(num, head, replay)
            prs[1]['headRefOid'] = original
            self.assertFalse(calls)
            self.assertEqual(finish.follow(num, head, replay)[0], 'VERIFY_MAIN')
            contexts = prs[num]['mergeCommit']['statusCheckRollup']['contexts']['nodes']
            security = contexts.pop()
            self.assertIn(security['name'], {'Security regression tests', 'Repository security policy'})
            self.assertEqual(finish.follow(num, head, replay)[0], 'VERIFY_MAIN')
            contexts.append(security)
            security['status'] = 'IN_PROGRESS'
            self.assertEqual(finish.follow(num, head, replay)[0], 'VERIFY_MAIN')
            security.update(status='COMPLETED', conclusion='FAILURE')
            self.assertEqual(finish.follow(num, head, replay)[0], 'REPAIR')
            security['conclusion'] = 'SUCCESS'
            self.assertEqual(finish.follow(num, head, replay)[0], 'DONE')
            self.assertEqual(calls, [num])
            source[14] = tested
            if correction:
                import copy
                original = git('rev-parse', 'HEAD')
                full = next(c for c in contexts if c['name'] == finish.FULL)
                full['conclusion'] = 'FAILURE'
                delivery[original] = 'failure'
                self.assertEqual(finish.follow(num)[0], 'REPAIR')
                with self.assertRaisesRegex(ValueError, 'Inspect logs'):
                    closeout.reconcile(finish, num, head, tested, workers, write=True)
                self.assertIn('fixture1', closeout.heads())
                fix = num + 1
                task = returns.repair_task(gate)
                keys.append(task)
                branch = 'fixture' + str(fix)
                git('switch', '-qc', branch)
                Path('bugfix').write_text('synthetic corrected implementation')
                repaired = save('synthetic corrected product')
                new = sample(task, original, repaired)
                new.update(owner='repair writer', checks=row['checks'])
                evidence = returns.path(task)
                evidence.parent.mkdir()
                evidence.write_text(json.dumps(new))
                tip = save('repair return')
                git('push', '-q', 'origin', branch)
                git('switch', '-q', 'main')
                corrected = prs[fix] = copy.deepcopy(prs[num])
                corrected.update(title=f'[{task}] linked to #{num}', state='OPEN', headRefName=branch,
                                 headRefOid=tip, mergeCommit=None, commits=dict(nodes=[dict(commit=checks(tip))]))
                repair_replay = replay | dict(task=task, head=tip)
                with self.assertRaisesRegex(ValueError, 'independent'):
                    finish.replay_record(repair_replay | dict(reviewer=holder), task, tip, new['owner'],
                                         returns.review_tags(new))
                with self.assertRaisesRegex(ValueError, 'original receiving'):
                    closeout.check_correction(gate, original, new | dict(base=base), tip)
                with self.assertRaisesRegex(ValueError, 'single ops-repair'):
                    closeout.reconcile(finish, num, head, tested, workers, write=True)
                self.assertEqual(finish.follow(fix, replay=repair_replay, owner_authorized=tip)[0], 'ELIGIBLE')
                finish.candidate(task, fix, corrected, original, new)
                # Model a second, owner-authorized ops merge. Never retry the B merge.
                git('merge', '--no-ff', '-qm', 'synthetic approved repair', tip)
                git('push', '-q', 'origin', 'main')
                new_main = git('rev-parse', 'HEAD')
                repository['ref']['target']['oid'] = new_main
                message = finish.replay_record(repair_replay, task, tip, new['owner'], returns.review_tags(new))
                corrected.update(state='MERGED', mergeCommit=checks(new_main, True) | dict(messageBody=message))
                with self.assertRaisesRegex(ValueError, 'corrected product'):
                    closeout.reconcile(finish, num, head, tested, workers, write=True)
                source[14] = tested = returns.working_revision(root, gate, tested)
                self.assertEqual(tested, repaired)
                with patch.dict(corrected['mergeCommit'], messageBody=finish.PREFIX + json.dumps(replay)), \
                        self.assertRaisesRegex(ValueError, 'exact ID'):
                    closeout.reconcile(finish, num, head, tested, workers, write=True)
                delivery[new_main] = 'failure'
                with self.assertRaisesRegex(ValueError, 'Await successful delivery'):
                    closeout.reconcile(finish, num, head, tested, workers, write=True)
                delivery[new_main] = 'success'
                self.assertEqual(finish.follow(num)[0], 'REPAIR')
                self.assertEqual(finish.follow(fix)[0], 'DONE')
            with self.assertRaises(ValueError):
                plan.next_stage(jobs, source, live=True, claims={})
            git('switch', '-qc', 'unrelated', 'main')
            Path('unrelated').write_text('already contains the receiving merge through main')
            keep = save('unrelated work after integration')
            git('push', '-q', 'origin', 'unrelated')
            git('switch', '-q', 'main')
            git('worktree', 'add', '-q', '../clean', 'fixture1')
            git('switch', '-qc', 'dependent', 'fixture2')
            Path('work').write_text('dependent')
            save('unrelated work')
            git('push', '-q', 'origin', 'dependent')
            git('switch', '-q', 'main')
            with self.assertRaisesRegex(ValueError, 'dependent'):
                closeout.reconcile(finish, num, head, tested, workers, write=True)
            self.assertNotIn('fixture1', closeout.heads())
            self.assertFalse((root.parent / 'clean').exists())
            self.assertIn('fixture2', closeout.heads())
            with self.assertRaises(ValueError):
                plan.next_stage(jobs, source, live=True, claims={})
            git('push', '-q', 'origin', ':dependent')  # test owner removes the synthetic dependency
            closeout.reconcile(finish, num, head, tested, workers, write=True)
            closeout.reconcile(finish, num, head, tested, workers, write=True)
            self.assertEqual(closeout.heads(), {'main': git('rev-parse','main'), 'unrelated': keep})
            stage, issued, _ = plan.next_stage(jobs, source, live=True, claims={})
            self.assertEqual((stage, issued), ('15', list(batches[15])))
            self.assertTrue(all(tested in plan.prompt(k, jobs, record, products=source) for k in issued))
            self.assertFalse(manager.active_claims())
            self.assertEqual(calls, [num])


if __name__ == "__main__":
    unittest.main()
