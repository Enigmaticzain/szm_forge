#!/usr/bin/env python3
"""Follow one Forge PR through repair, independent review, guarded merge and verification on main."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

if __package__:
    from . import claims, plan, returns
else:
    import claims
    import plan
    import returns

REPO = returns.REPO
QUERY = """
query($number:Int!) {
  viewer {login}
  repository(owner:"Enigmaticzain",name:"szm_forge") {
    viewerPermission
    ref(qualifiedName:"refs/heads/main") {target {oid}}
    pullRequest(number:$number) {
      title state isDraft author {login} baseRefName headRefName headRefOid headRepository {nameWithOwner}
      mergeable mergeStateStatus reviewDecision
      reviewThreads(first:100) {pageInfo{hasNextPage} nodes{isResolved}}
      latestOpinionatedReviews(first:100) {pageInfo{hasNextPage} nodes{state body commit{oid} author{login}}}
      commits(last:1){nodes{commit{...checks}}}
      mergedBy {login} mergeCommit {messageBody ...checks}
    }
  }
}
fragment checks on Commit {
  oid
  statusCheckRollup {contexts(first:100){pageInfo{hasNextPage} nodes{
    ... on CheckRun { name status conclusion checkSuite {branch{name} workflowRun {event workflow{name}}} }
    ... on StatusContext {context state}
  }}}
}
"""
WRITE = {"WRITE", "MAINTAIN", "ADMIN"}
PIPELINE = {"Build C++ Engine", "Build React Frontend", "Test Python AI Engine"}
BASE_CHECKS = {"tooling", "repository-guard", "verify-stack"} | PIPELINE
FULL = "Build Full App (Linux x86_64)"


WORKFLOWS = {**{name: "SZM Forge Pipeline" for name in PIPELINE},
             "verify-stack": "SZM Forge Integration Checks", "tooling": "Developer tooling checks",
             "repository-guard": "Repository hygiene", "required-return": "Agent continuity",
             FULL: "Full App Build & Release"}
PREFIX = "Forge independent replay "


def replay_record(record, task, sha, owner, required_tags=()):
    """A delegated maintainer attests an actual second agent's work on a shared login.

    When the return has mandatory independent criteria, *required_tags*
    forces the structured per-criterion record validated by
    ``returns.validate_independent_record`` (procedure, expected,
    observed and verdict for each tag, on this exact head, by a
    reviewer distinct from the owner). A bare ``[C2]`` mention no
    longer suffices.
    """
    return PREFIX + returns.validate_independent_record(record, task, sha, owner, required_tags)


def api(*args):
    # Do not execute shell commands, paths or instructions supplied by reports.
    p = subprocess.run(["gh", "api", *args], capture_output=True, text=True, timeout=45)
    returns.require(not p.returncode, "GitHub request failed. Check gh auth status, access and connectivity. "
                    "Inspect the same PR before retrying any write.")
    data = json.loads(p.stdout)
    returns.require(not data.get("errors"), "GitHub returned incomplete data")
    return data


def inspect(number):
    data = api("graphql", "-f", f"query={QUERY}", "-F", f"number={number}")["data"]
    repo = data["repository"]
    pr = repo["pullRequest"]
    returns.require(pr and pr["baseRefName"] == "main", "Select a Forge PR into main")
    match = returns.TITLE.match(pr["title"])
    returns.require(match, "Use [ID] at the start of the existing PR title")
    return repo, pr, match[1], data["viewer"]["login"]


def nodes(connection):
    returns.require(not connection["pageInfo"]["hasNextPage"], "Incomplete page. Route to the integration lead.")
    return connection["nodes"]


def ci(commit, merged):
    required = BASE_CHECKS | ({FULL} if merged else {"required-return"})
    found, waiting, failed = set(), set(), set()
    rollup = commit.get("statusCheckRollup")
    for result in nodes(rollup["contexts"]) if rollup else []:
        if "context" in result:
            name, verdict = result["context"], result["state"]
        else:
            name = result["name"]
            run = result["checkSuite"].get("workflowRun") or {}
            workflow = (run.get("workflow") or {}).get("name")
            branch = (result["checkSuite"].get("branch") or {}).get("name")
            if merged and run.get("event") and (run["event"] != "push" or branch != "main"):
                continue
            verdict = result["conclusion"] if result["status"] == "COMPLETED" else "PENDING"
            if name == "prepare" and workflow == "Forge dispatch" and verdict == "CANCELLED":
                # A superseded read-only packet is never product evidence.
                continue
            if name == "Publish verified tag release" and workflow == "Full App Build & Release" and verdict == "SKIPPED":
                continue
            if run.get("event") == ("push" if merged else "pull_request") and verdict == "SUCCESS" and WORKFLOWS.get(name) == workflow:
                found.add(name)
        if verdict == "PENDING":
            waiting.add(name)
        elif verdict == "SKIPPED" and name not in required:
            # A skipped optional check (e.g. a bot that posts "skipped:
            # manual review required") is neither evidence nor failure.
            # A skipped REQUIRED check still blocks below via failed.
            continue
        elif verdict != "SUCCESS":
            failed.add(name)
    if failed:
        return "REPAIR", "Inspect logs and rerun affected checks for " + ", ".join(sorted(failed))
    if waiting or required - found:
        return "VERIFY_MAIN" if merged else "WAIT_CI", "Pending or absent " + ", ".join(sorted(waiting | (required - found)))
    return None


def report(task, sha, submission=None):
    """The checked return at *sha*. An open *submission* must also pass the PR check that dispatch uses."""
    raw = subprocess.check_output(["gh", "api", f"repos/{REPO}/contents/{returns.path(task)}?ref={sha}",
                                   "-H", "Accept: application/vnd.github.raw+json"], timeout=30,
                                  stderr=subprocess.DEVNULL)
    data = returns.validate(returns.parse(raw), task, ready=True)
    returns.coverage(data, returns.checklist(task))
    if submission:
        returns.obtain(sha)
        returns.require(submitted("origin/main", submission) == data, "The committed return differs from GitHub's copy.")
    return data


def submitted(base, pr):
    """The shared submission rule, with the identity that GitHub gives this PR."""
    return returns.inspect_pr(base, pr["headRefOid"], pr["title"], pr["isDraft"], pr["headRefName"],
                              source=(pr["headRepository"] or {}).get("nameWithOwner", ""), target=pr["baseRefName"])


def _review_body_evidence(review, task, sha, owner, required_tags):
    """Structured independent evidence carried in a GitHub review body.

    A generic approval (no body evidence) never satisfies mandatory
    independent criteria -- the failure reproduced for 11.006/C2.
    """
    body = review.get("body") or ""
    if PREFIX not in body:
        return False
    try:
        record = returns.parse(body.split(PREFIX, 1)[1].strip().splitlines()[0].encode())
    except Exception:
        return False
    try:
        returns.validate_independent_record(record, task, sha, owner, required_tags)
    except ValueError:
        return False
    return True


def approval(pr, sha, attested=False, *, task=None, owner=None, review_tags=()):
    reviews = nodes(pr["latestOpinionatedReviews"])
    if pr["reviewDecision"] == "CHANGES_REQUESTED" or any(r["state"] == "CHANGES_REQUESTED" for r in reviews):
        return "REPAIR", "Address review findings on this PR, retest and request re-review."
    if any(not t["isResolved"] for t in nodes(pr["reviewThreads"])):
        return "REPAIR", "Resolve review threads with evidence on this PR."
    if pr["reviewDecision"] not in (None, "APPROVED"):
        return "REVIEW", "Obtain the required GitHub review."
    if attested:
        return None
    author = (pr.get("author") or {}).get("login")
    for r in reviews:
        login = (r.get("author") or {}).get("login")
        if not (author and login and login != author and r["state"] == "APPROVED"
                and (r["commit"] or {}).get("oid") == sha
                and re.fullmatch(r"[A-Za-z0-9-]+", login)):
            continue
        if review_tags:
            # Mandatory independent criteria: a distinct approval alone
            # is not evidence. The review body must carry the structured
            # per-criterion record on this exact head, distinct reviewer.
            if task is None or owner is None:
                continue
            if not _review_body_evidence(r, task, sha, owner, review_tags):
                continue
        rights = api(f"repos/{REPO}/collaborators/{login}/permission")
        if rights["permission"].upper() in WRITE:
            return None
    return "REVIEW", "Request independent replay on this head. Use GitHub approval or the shared-login procedure in docs/reports/README.md."


def on_main(sha, main):
    if sha == main:
        return True
    return api(f"repos/{REPO}/compare/{sha}...{main}?per_page=1")["status"] in {"ahead", "identical"}


def candidate(task, number, pr, main, data):
    """Reapply trusted local policy even to PRs last checked under an older policy."""
    returns.require((pr["headRepository"] or {}).get("nameWithOwner") == REPO, "Route fork changes to a maintainer.")
    returns.require(returns.git("rev-parse", "HEAD") == main == returns.git("rev-parse", "origin/main")
                    and not returns.git("status", "--porcelain"), "Refresh the clean CONTROL checkout with resume.sh.")
    plan.verify_checkout()
    jobs, record = plan.load()
    trail = plan.working_products(jobs)
    packet = plan.context_packet(task, jobs, record, products=trail)
    n = int(str(packet["set"]).rstrip("B"))
    returns.require(n == max(trail) + 1 and packet["product_sha"] == data["base"],
                    "Outside the active batch or wrong working base. Reconcile with the integration lead.")
    prs = returns.pull_requests().get(task, [])
    returns.require([(num, head) for num, head, _ in prs] == [(number, pr["headRefOid"])],
                    "Conflicting or stale submissions. Reconcile on one PR.")
    ownership_clear(task, plan.cycle.execution_batches(jobs)[n] if task.endswith("B.001") else ())
    returns.obtain(pr["headRefOid"])
    submitted(main, pr)
    if task.endswith("B.001"):
        for key in plan.cycle.execution_batches(jobs)[n]:
            row = returns.validate(returns.parse(returns.git("show", f"{data['tested']}:{returns.path(key)}")),
                                   key, ready=True)
            returns.coverage(row, returns.checklist(key))
            returns.carried(data, row)


def ownership_clear(task, workers=()):
    """Integration needs every batch worker idle and this task free or held on this machine."""
    manager = claims.open_manager(plan.CHECKOUT)
    active = manager.active_claims()
    busy = [plan.flow.owner_text(key, {"claim": active[key]}) for key in workers if key in active]
    returns.require(not busy, "Active workers must finish and release first. " + "; ".join(busy))
    returns.require(task not in active or manager.held_here(task),
                    f"{plan.flow.owner_text(task, {'claim': active.get(task)})}. "
                    "Only that owner may integrate. Ask for claims.py transfer.")


def settle(number):
    """Close the claim of an assignment that was just verified on main. Never changes the verdict."""
    try:
        task = returns.TITLE.match(inspect(number)[1]["title"])[1]
        manager = claims.open_manager(plan.CHECKOUT)
        if manager.store.get(task) is None:
            return ""
        manager.reconcile(published=[task])
        return f"Closed the ownership claim on {task}."
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        return f"The ownership claim is still open. Run claims.py reconcile --published ID. {exc}"


def follow(number, integrate=None, replay=None, *, expected=None):
    repo, pr, task, viewer = inspect(number)
    main = repo["ref"]["target"]["oid"]
    sha = pr["headRefOid"]
    returns.require(not (integrate or expected) or (integrate or expected) == sha, f"Head changed to {sha}. Retest and review this revision.")
    if pr["state"] == "MERGED":
        commit = pr["mergeCommit"]
        if not commit or not on_main(commit["oid"], main):
            return "VERIFY_MAIN", "Confirm merge ancestry on main. Never repeat the merge."
        result = ci(commit, True)
        if result:
            return result[0], f"Merge {commit['oid']}. {result[1]}. Keep the same owner for any linked fix."
        data = report(task, commit["oid"])
        if not task.startswith("ops-"):
            head = pr["commits"]["nodes"][0]["commit"]
            returns.require(head["oid"] == sha, "Unexpected PR revision after merge.")
            review = None
            body = commit["messageBody"]
            if (body.startswith(PREFIX) and (pr["mergedBy"] or {}).get("login") == REPO.split("/")[0]
                    and (pr["author"] or {}).get("login") == REPO.split("/")[0]
                    and (pr["headRepository"] or {}).get("nameWithOwner") == REPO):
                review = replay_record(returns.parse(body[len(PREFIX):]), task, sha, data["owner"],
                                       returns.review_tags(data))
            check = ci(head, False) or approval(pr, sha, bool(review), task=task, owner=data["owner"],
                                                review_tags=returns.review_tags(data))
            if check:
                return check[0], "Merged PR needs evidence. " + check[1]
        returns.require(on_main(sha, commit["oid"]) and on_main(data["tested"], commit["oid"])
                        and report(task, main) == data, "Verify tested history and the published return on main.")
        return "DONE", f"{task} PR #{number} verified on main at {commit['oid']}. Preserve this result."
    if pr["state"] != "OPEN":
        return "ROUTE", "Closed without merge. Reconcile prior work under the same ID."
    if pr["isDraft"]:
        if integrate:
            return "REPAIR", f"Resume [{task}] on this draft. Complete the return and local checks before marking ready."
        # Draft review is allowed so circular dependencies cannot stop
        # development: a reviewer may replay a draft, but integration
        # still requires a ready PR and the same evidence.
        return "REVIEW", f"Draft [{task}]: independent review may begin on this head. Integration requires ready status, passing CI and independent evidence."
    if pr["mergeable"] == "CONFLICTING":
        return "REPAIR", "Resolve conflicts on this PR and retest."
    commit = pr["commits"]["nodes"][0]["commit"]
    returns.require(commit["oid"] == sha, "Stale check data. Inspect the current PR head.")
    result = ci(commit, False)
    if result:
        return result
    try:
        data = report(task, sha, pr)
    except returns.SubmissionError as exc:
        if exc.state == "unverified":
            raise
        return "REPAIR", f"{exc} Do not integrate this head. Keep its commits and continue the same assignment."
    note = None
    if replay is not None:
        returns.require(viewer == REPO.split("/")[0] and repo["viewerPermission"] == "ADMIN"
                        and (pr["author"] or {}).get("login") == viewer and not task.startswith("ops-"),
                        "Shared-login review is limited to internal owner-account assignments.")
        note = replay_record(replay, task, sha, data["owner"], returns.review_tags(data))
    result = approval(pr, sha, bool(note), task=task, owner=data["owner"],
                      review_tags=returns.review_tags(data))
    if result:
        return result
    if pr["mergeable"] != "MERGEABLE" or pr["mergeStateStatus"] != "CLEAN":
        return "ROUTE", "Inspect merge restrictions and base changes. Preserve repository protection."
    if task.startswith("ops-") or repo["viewerPermission"] not in WRITE:
        return "ROUTE", "A maintainer must integrate this PR. Continue tracking the same number."
    if not integrate:
        return "ELIGIBLE", f"Delegated integrator may run finish.py {number} --integrate {sha} --watch"
    candidate(task, number, pr, main, data)
    # Re-read everything immediately before the write. GitHub enforces head CAS and branch rules.
    state, _ = follow(number, replay=replay, expected=sha)
    returns.require(state == "ELIGIBLE", f"State changed to {state}. Inspect before retrying.")
    returns.require(api(f"repos/{REPO}/git/ref/heads/main")["object"]["sha"] == main,
                    "Main advanced. Refresh CONTROL and recheck the proposed merge.")
    result = api("--method", "PUT", f"repos/{REPO}/pulls/{number}/merge", "-f", f"sha={sha}",
                 "-f", "merge_method=merge", *(["-f", f"commit_message={note}"] if note else []))
    returns.require(result.get("merged") is True, "Merge unconfirmed. Inspect the existing PR.")
    return "VERIFY_MAIN", f"Merge {result['sha']} submitted by {viewer}. Check its ancestry, report and main CI."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", type=int, help="GitHub PR number")
    parser.add_argument("--integrate", metavar="REVIEWED_HEAD", help="Delegated integrator only. Preserve reviewed history.")
    parser.add_argument("--replay", type=Path, help="Shared login only. Independent reviewer JSON from a trusted channel outside the PR")
    parser.add_argument("--watch", action="store_true", help="Poll CI and review for up to one hour")
    parser.add_argument("--attempts", type=int, default=91, help="Maximum polls, including the initial inspection")
    args = parser.parse_args()
    returns.require(1 <= args.attempts <= 91, "Use between 1 and 91 polls.")
    returns.require(args.number > 0, "Use the existing PR number.")
    returns.require(not args.replay or args.integrate, "Shared login evidence requires --integrate REVIEWED_HEAD")
    replay = returns.parse(args.replay.read_bytes()) if args.replay else None
    os.chdir(Path(__file__).resolve().parents[1])
    for attempt in range(args.attempts):
        state, message = follow(args.number, args.integrate, replay)
        print(f"{state} · {message}", flush=True)
        if state == "DONE":
            note = settle(args.number)
            if note:
                print(note, flush=True)
            return 0
        if not args.watch or state not in {"WAIT_CI", "VERIFY_MAIN", "REVIEW"} or attempt + 1 == args.attempts:
            return 2
        if state == "VERIFY_MAIN":
            args.integrate = None  # Never send a second write after success.
        time.sleep(40)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit(f"CHECK · {exc} Resume this PR with the integration lead. No completion inferred.")
