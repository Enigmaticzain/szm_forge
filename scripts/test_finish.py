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


if __name__ == "__main__":
    unittest.main()
