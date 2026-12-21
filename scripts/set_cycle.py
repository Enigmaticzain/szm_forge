"""Dependency-batched integration assignments and independently evidenced revisions."""
import json
import re
import subprocess
from functools import lru_cache
from urllib.parse import urlsplit

if __package__:
    from . import dispatch
else:
    import dispatch

START = "3cf23cb9059df6066145b50d64f2f23224df7cdf"
FIRST, LAST = 10, 67
MAX_PARALLEL = 24
TERMINAL_GROUPS = (65, 66, 67)
PACKAGED = {10, 11, 28, 43, 56, 57, 59, 62, 65, 66, 67}
LOCAL = set("""10.002 10.023 10.024 11.001 11.003 11.022 11.023 11.024 12.004 14.003 15.002 26.003
28.001 43.001 44.003 45.004 47.002 50.003 53.002 53.003 54.002 55.001 55.003
56.001 56.002 57.003 58.004 59.004 62.001 62.002 63.001 64.001 65.001 66.001 67.001""".split())
DEVICE_GROUPS = {54: "VR headset and tracked controllers", 55: "AR device, scale reference and recovery target"}
DEVICES = {"54.002": DEVICE_GROUPS[54], "55.003": DEVICE_GROUPS[55]}
LAPTOP = "Perform with AI on your laptop"
SPECIAL = {
    10: "Finish the combined Workshop build and prove the installer",
    11: "Verify the bolted plate and catalogue on one build",
    28: "Reopen and drive the integrated gearbox",
    43: "Replay the two reference experiments independently",
    54: "Verify the VR measurements on hardware",
    55: "Verify anchored AR and offline performance",
    62: "Recover the full machine record from the package",
    63: "Retest every defect closure against the candidate",
    64: "Audit the blind challenge without changing the inputs",
    65: "Run the independent final regression before freeze",
    66: "Check both builds, reinstall and demonstrate rollback",
    67: "Verify the delivered build and finish the evidence archive",
}


def title(n, jobs=None, batches=None):
    source_groups = {jobs[key].group for key in batches[n]} if jobs and batches else set()
    if len(source_groups) == 1 and source_groups <= set(SPECIAL) and (
        n == FIRST or (len(batches[n]) == 1 and next(iter(source_groups)) != 11)
    ):
        source_group = next(iter(source_groups))
        return SPECIAL[source_group]
    return f"Integrate execution batch {n}, test the combined changes and prepare the next batch"


def location(key):
    if key in LOCAL:
        device = DEVICES.get(key)
        return LAPTOP + (f" with {device}" if device else "")
    return "Repository agent"


def card_path(n):
    return f"sets/{n}B/{n}B.001.md"


def report_path(n):
    return f"docs/reports/{n}B.001/handoff.json"


def check(ok, message):
    if not ok:
        raise ValueError(message)


class ExecutionBatches(dict):
    def __init__(self, batches, jobs):
        super().__init__(batches)
        self.task_batch = {
            key: number for number, keys in batches.items() for key in keys
        }
        self.scope_conflicts = {}
        for number, keys in batches.items():
            conflicts = []
            for index, key in enumerate(keys):
                for other_key in keys[index + 1:]:
                    for left in jobs[key].scope:
                        for right in jobs[other_key].scope:
                            left_folded, right_folded = left.casefold(), right.casefold()
                            if (left_folded == right_folded
                                or left_folded.startswith(right_folded.rstrip("/") + "/")
                                or right_folded.startswith(left_folded.rstrip("/") + "/")):
                                conflicts.append((key, other_key, left, right))
            if conflicts:
                self.scope_conflicts[number] = tuple(conflicts)


@lru_cache(maxsize=8)
def _schedule(signature, max_parallel, first, terminal_groups):
    """Cache schedules by the dependency fields and relevant policy."""
    jobs = {key: (group, inputs, scope) for key, group, inputs, scope in signature}
    completed = {key for key, (group, _, _) in jobs.items() if group <= first}
    remaining = {key for key, (group, _, _) in jobs.items() if group > first}
    batches = {first: [key for key, (group, _, _) in jobs.items() if group == first]}
    number = first + 1

    def schedule(pool):
        nonlocal number
        while pool:
            ready = sorted(
                (key for key in pool
                 if all(dep not in jobs or dep in completed for dep in jobs[key][1])),
                key=lambda key: (jobs[key][0], key),
            )
            check(ready, f"Execution batch scheduler is blocked by {sorted(pool)[:8]}")
            selected = ready[:max_parallel]
            check(selected, f"No dependency-ready assignments can enter execution batch {number}")
            batches[number] = selected
            completed.update(selected)
            pool.difference_update(selected)
            number += 1

    terminal = {key for key in remaining if jobs[key][0] in terminal_groups}
    schedule(remaining - terminal)
    for group in terminal_groups:
        group_jobs = {key for key in terminal if jobs[key][0] == group}
        check(group_jobs, f"Missing required terminal source group {group}")
        schedule(group_jobs)
    return batches


def execution_batches(jobs):
    """Pack dependency-ready assignments into isolated waves, retaining release gates."""
    signature = tuple(
        (key, job.group, job.inputs, job.scope)
        for key, job in jobs.items()
    )
    return ExecutionBatches(
        _schedule(signature, MAX_PARALLEL, FIRST, TERMINAL_GROUPS), jobs
    )


def batch_numbers(batches):
    return list(batches)


def batch_labels(batches):
    return {f"{n}B": n for n in batches}


def batch_ids(batches):
    return {f"{label}.001": n for label, n in batch_labels(batches).items()}


def batch_for_task(key, batches):
    task_batch = getattr(batches, "task_batch", None)
    if task_batch is not None:
        return task_batch[key]
    return next(number for number, keys in batches.items() if key in keys)


def batch_location(n, jobs, batches):
    devices = batch_devices(n, jobs, batches)
    if devices:
        return LAPTOP + " with " + " and ".join(devices.values())
    if batch_has_package(n, jobs, batches) or LOCAL.intersection(batches[n]):
        return LAPTOP
    return "Repository agent"


def batch_has_package(n, jobs, batches):
    return any(jobs[key].group in PACKAGED for key in batches[n])


def batch_devices(n, jobs, batches):
    return {key: DEVICES[key] for key in batches[n] if key in DEVICES}


def template(n, jobs, batches):
    rows = [jobs[key] for key in batches[n]]
    final = max(batches)
    result = dict(batch=f"{n}B", base="", product="", integrator="", reviewer="",
                  review_url="", checks_url="", checks_passed=False, jobs={
                      j.key: dict(source="", evidence="", observed="", passed=False) for j in rows})
    if batch_has_package(n, jobs, batches):
        result["package"] = dict(sha256="", url="", built_from="", replay_url="")
    devices = batch_devices(n, jobs, batches)
    if devices:
        result["device_tests"] = {key: "" for key in devices}
    if n == final:
        result["owner_decision_url"] = ""
    return result


def validate(n, data, jobs, batches, previous, ancestor):
    """Require a contiguous chain. Humans still inspect the linked evidence."""
    ref = template(n, jobs, batches)
    label = f"{n}B"

    def keys(obj, expected):
        check(isinstance(obj, dict) and obj.keys() == expected.keys(),
              f"{label} needs exactly {list(expected)}")

    def digest(value, size=40):
        check(isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{size}}}", value)
              and int(value, 16), f"{label} requires a full nonzero {size}-digit digest")

    def link(value):
        parsed = urlsplit(value if isinstance(value, str) else "")
        check(parsed.scheme == "https" and parsed.hostname and parsed.path.strip("/")
              and not parsed.username and not parsed.password and not re.search(r"\s", value),
              f"{label} requires an HTTPS evidence link")

    keys(data, ref)
    check(data["batch"] == label and data["checks_passed"] is True, f"{label} checks incomplete")
    for k in ("integrator", "reviewer"):
        check(isinstance(data[k], str) and data[k].strip(), f"{label} needs a named {k}")
    check(data["integrator"].strip().casefold() != data["reviewer"].strip().casefold(),
          f"{label} needs an independent reviewer")
    for k in ref:
        if k.endswith("_url"):
            link(data[k])
    if "device_tests" in ref:
        keys(data["device_tests"], ref["device_tests"])
        for value in data["device_tests"].values():
            link(value)
    for k in ("base", "product"):
        digest(data[k])
    check(not previous or data["base"] == previous, f"{label} does not continue the prior product")
    check(n != FIRST or data["product"] != START, "Set 10 requires the combined product after Set 9")
    keys(data["jobs"], ref["jobs"])
    for key, row in data["jobs"].items():
        keys(row, ref["jobs"][key])
        digest(row["source"])
        link(row["evidence"])
        check(row["passed"] is True and isinstance(row["observed"], str) and row["observed"].strip(),
              f"{key} needs a passing replay and observations")
    if "package" in ref:
        pkg = data["package"]
        keys(pkg, ref["package"])
        digest(pkg["sha256"], 64)
        link(pkg["url"])
        link(pkg["replay_url"])
        digest(pkg["built_from"])
        # The last audit must inspect the frozen bytes without rebuilding.
        expected = data["base"] if n == max(batches) else data["product"]
        check(pkg["built_from"] == expected, f"{label} package SHA mismatch")
    check(ancestor(data["base"], data["product"]) and ancestor(data["product"], "origin/main"),
          f"{label} needs full history and a tested product integrated into origin/main")
    return data["product"]


def history(root, jobs, unique, ancestor, *, published=False):
    batches = execution_batches(jobs)
    result = {}
    last_data = None
    for n in batches:
        path = root / report_path(n)
        if not path.exists():
            continue
        check(n == FIRST or n-1 in result, f"Missing {n-1}B handoff before {n}B")
        if published:
            content = subprocess.run(["git", "show", f"origin/main:{report_path(n)}"],
                                     cwd=root, capture_output=True)
            check(content.returncode == 0 and content.stdout == path.read_bytes(),
                  f"Unpublished {n}B handoff. Use current main for dispatch.")
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
        prior = result.get(n-1, START)
        # #111's archive and the Set 11 branch point differ only in docs and controls.
        if n == dispatch.FIRST_BATCH and prior == dispatch.ARCHIVE and data.get("base") == dispatch.SOURCE:
            check(ancestor(prior, dispatch.SOURCE), "Set 11 source must include the packaged product")
            prior = dispatch.SOURCE
        result[n] = validate(n, data, jobs, batches, prior, ancestor)
        if n == max(batches):
            check("package" in data and last_data is not None
                  and "package" in last_data
                  and data["package"]["sha256"] == last_data["package"]["sha256"],
                  f"{n}B must verify the same bytes as {n-1}B")
        last_data = data
    return result


def route(history, batches):
    if not history:
        return "10B"
    return str(max(history)+1) if max(history) < max(batches) else None


def focus(n):
    if n == 10:
        return """The software from #109, #110 and #111 is integrated. Use [the verified Linux build](../../../docs/reports/10B.001/progress.md) at `b820db30d80e690c9a2c93386ebfff835a00dc05`. Run `bash docs/reports/10B.001/replay.sh` from clean main on your Linux laptop. This handles the download, identity verification and private reinstall checks below for the pinned build. Preserve its evidence and complete the interactive and independent checks. Use [the 24-return map](../../../docs/engineering/reviews/SET_10.md) to inspect later changes. Do not remerge returned branches.

Replay from an empty profile and again after saving and reopening. Measure 100 mm as 0.1 m in USD and 10 mm steel as 7.8 g. Export both M8 hands, inspect the actual section, edit and remove a mate, move the assembly and compare local and world bounds. Reproduce malformed storage recovery. Verify the edited BOM at 10.5 g, missing density as unknown, and the 240 to 360 RPM edit. Require exact STEP readback with the real service and an honest mesh fallback. Re-run each provider and rights test from 10.015–10.022. Label offline fixtures and live access separately. Record offline budgets using 10.024. Replace the preliminary 10.002 report with measured combined evidence in the review PR."""
    if n == 11:
        return "Reopen the same bolted plate on the downloaded artifact. Compare catalogue queries and dimensioned exports with 11.001–003. Run with no optional model installed and refuse assets with unknown rights."
    if n in DEVICE_GROUPS:
        return ("Record device model, runtime, permissions, calibration, observed errors and tracking loss on the "
                + DEVICE_GROUPS[n] + ". Include a recovery trace. An emulator cannot establish these results.")
    if n == 63:
        return "Map every open and closed defect to the affected revision and a replay. Repeat the original failing case, the fix and a neighboring case. Reopen failures with a named repair owner. Hold the candidate for any remaining mandatory defect."
    if n == 64:
        return "Preserve the sealed inputs. Have someone outside the implementation team compare the first run with the scoring rubric. Include failures, evidence gaps and reruns separately. Recheck regressions after repairs."
    if n == 65:
        return "Run every row of the demonstration matrix in the index on one clean candidate. Repeat CAD/units, gearbox, coupled solvers, evidence-bound AI edits and undo, rights, held-out life estimates, manufacturing exports, AR/VR claims and recovery. Independently sample the raw exports and compare against frozen tolerances. Publish a per-platform pass/fail/skip table with test links. Fix blockers and repeat before freezing."
    if n == 66:
        return "Use two independent clean builds of the identical frozen SHA. Compare archive members, UI and executable hashes, SBOM, licenses and build IDs. Investigate every difference. Keep the chosen artifact, checksum, machine-readable manifest, build log and known-good rollback archive. Reinstall offline and repeat recovery with copies of user files. Any product fix requires a new freeze and two new builds."
    if n == 67:
        return "Retrieve the exact prior-batch artifact by digest. Do not rebuild, retag or publish. Compare the installed identity, sample the examples, verify rollback and reconcile every published claim against independent evidence. Obtain the actual release owner's documented decision and record its URL. A HOLD keeps this assignment open. Deliver the artifact links, checksums, limits, support notes and recovery instructions. This is the final execution batch."
    return ("Repeat the user-visible outcomes below on one revision. Compare each measurement to the brief's "
            "reference and tolerance, test an invalid input and reopen saved state where applicable. "
            f"Read Set {n+1}'s inputs and demonstrate that its consumers can load these outputs.")


def batch_focus(n, jobs, batches):
    source_groups = {jobs[key].group for key in batches[n]}
    special = [focus(group) for group in sorted(source_groups)
               if group in {FIRST, 11, 54, 55, 63, 64, *TERMINAL_GROUPS}]
    common = ("Repeat each brief’s independent checks on one revision. Report each measurement, "
              "negative control, persistence result and unavailable platform separately.")
    return "\n\n".join([common, *special])


PACKAGE = """## Check the downloadable package

**Perform with AI on your laptop.** Use an isolated Linux profile and a copy of a representative project. Never overwrite the daily install, personal settings or the only project copy. Use a supported Linux host for the reference run. Record OS, GPU, driver, memory and free space. If hardware is missing, retain the log and resume this ID on the named host.

Use the Full Build workflow with tests and AppImage enabled for the exact candidate. For the final audit reuse the frozen download. Match the workflow checkout SHA to the package identity, even on PR builds. Download the artifact and checksum from that run, extract into an empty folder and compare SHA-256 with the trusted build record before launching. Set `ARCHIVE` to the absolute tar.gz path and `TESTED_SHA` to its full build commit.

```sh
sha256sum "$ARCHIVE"
bash scripts/smoke_downloaded_release.sh "$ARCHIVE" "$TESTED_SHA"
```

Use the paired checksum file beside the archive. Set `DECLARED_UI_DIGEST` from the trusted build notice or `python3 -B scripts/verify_workshop_identity.py --print-declared-digest build-final/ui` on the clean build host. Never derive the expected value from the downloaded package. Use an empty scratch directory for extraction. Retain the JSON report.

```sh
python3 -B scripts/verify_workshop_identity.py --candidate-sha "$TESTED_SHA" --build-id "$TESTED_SHA" --declared-ui-digest "$DECLARED_UI_DIGEST" --package "$ARCHIVE" --extract-dir "$(mktemp -d)" --json
```
Launch the installed executable offline outside the source tree. Compare About/build ID with the manifest, open the example, edit, save, exit, reopen and export. Check the prior install still runs after rollback and a damaged download is refused. Attach the artifact URL, digest and replay evidence. Check that the agent is testing the newly installed path, without an old server, cache or dev preview.
"""


def acceptance(job):
    checks = job.text.partition("## Independent acceptance checks\n")[2].partition("\n## ")[0].strip()
    check(checks, f"Missing independent acceptance checks for {job.key}")
    proof = re.search(r"^\*\*Prove\*\* (.+)$", job.text, re.M)
    if proof:
        checks = proof[1] + "\n\n" + checks
    return f"### {job.key} · {job.title}\n\n{checks}"


def finish_instructions(key):
    return f"""## Finish this assignment on main

Keep one owner, branch and PR for `[{key}]`. Preserve existing work. Read [the completion procedure](../../../docs/reports/README.md#finish-on-main). The owner coordinates review and integration in this assignment.

1. In the task worktree use `python3 -B "$CONTROL/scripts/returns.py" criteria {key}`. New returns already include these rows. Map every requested outcome to the implementation and tests. Measure each expected result and a deliberately failing control. Check relevant regressions, scope, sources, rights and the complete diff.
2. Reproduce any failure, fix the cause, add a regression and rerun affected checks. Log failed attempts in `defects`. Keep required gaps in draft with evidence and a named recovery agent. Continue independent work. Stamp the tested commit, commit only the return, push and update the same PR. Never claim a skipped test passed.
3. Request independent replay on this head. Run `python3 -B "$CONTROL/scripts/finish.py" NUMBER` with the PR number. Resolve comments, CI failures and conflicts on this branch. Retest and renew review after changes. Have the delegated integrator run `python3 -B "$CONTROL/scripts/finish.py" NUMBER --integrate REVIEWED_HEAD --watch`. On a shared GitHub login, use the independent reviewer record with `--replay` as documented above. Never self-approve. If access is missing, route this PR and command to the batch lead.
4. Verify the merge and main checks. Report `DONE` with PR, tested and merge SHAs, measurements and remaining limits. A draft, a passing local test or a ready return alone is unfinished. If integrated through a combined PR, link its verified result and the worker evidence. Preserve completed IDs and record later regressions separately.
"""


def card(n, jobs, batches):
    key = f"{n}B.001"
    batch_jobs = [jobs[task] for task in batches[n]]
    matrix = "\n".join(
        f"| [{j.key}](../{j.group}/{j.key}.md) | {j.title} | {j.owner} |" for j in batch_jobs
    )
    replays = "\n\n".join(acceptance(j) for j in batch_jobs)
    if n == 11:
        replays += ("\n\n## Outstanding 10B review carried into this integration\n\n"
                    "Read [PR #141](https://github.com/Enigmaticzain/szm_forge/pull/141) and [PR #142](https://github.com/Enigmaticzain/szm_forge/pull/142) together. "
                    "Preserve the resource results as diagnostics and retest the autosave failure case with the pinned browser and real CAD service. "
                    "Reconcile the [24 worker assignments and earlier PRs](../../../docs/engineering/reviews/SET_11.md) "
                    "against the [previous evidence](../../../docs/reports/10B.001/progress.md). "
                    "Reuse results only for the same source, fixture and build identity. Record open hardware "
                    "and licensing limits, retain rejected cases and run each missing control below.\n\n"
                    + "\n\n".join(acceptance(jobs[k]) for k in batches[10]))
    conflicts = batches.scope_conflicts.get(n, ())
    conflict_section = ""
    if conflicts:
        def display_paths(left, right):
            return f"`{left}`" if left == right else f"`{left}` · `{right}`"

        conflict_rows = "\n".join(
            f"| [{left}](../{jobs[left].group}/{left}.md) | "
            f"[{right}](../{jobs[right].group}/{right}.md) | {display_paths(left_path, right_path)} |"
            for left, right, left_path, right_path in conflicts
        )
        conflict_section = f"""## Parallel scope overlaps to reconcile

These workers were dependency-ready but declare overlapping write scopes. Their worktrees must remain isolated. Workers must return proposed changes and exact hunks; do not merge shared paths concurrently. The integrator reviews each proposal, resolves overlap deliberately, and records rejected or combined changes.

| Assignment | Assignment | Overlapping paths |
|---|---|---|
{conflict_rows}

"""
    devices = batch_devices(n, jobs, batches)
    device_section = ""
    if devices:
        device_rows = "\n".join(f"- **{task}** · {device}" for task, device in devices.items())
        device_section = f"**Required device checks**\n\n{device_rows}\n\n"
    base = ("Use the recorded common Set 9 base from the return map. Confirm ancestry."
            if n == FIRST else f"Use `python3 -B scripts/plan.py --context {key}` for the shared input.")
    if n == FIRST:
        base += " Historical evidence review only. Carry unfinished checks into 11 and 11B."
    elif n == 11:
        base += f" Work from `{dispatch.SOURCE}`. Earlier Linux archive identity is `{dispatch.ARCHIVE}`."
    final = max(batches)
    finish = (f"Verify that `--next` issues **execution batch {n+1}** with this exact product. "
              f"After all worker returns run `--set {n+1}B`."
              if n < final else "Verify that `--next` reports the end of the plan. Deliver the signed decision separately.")
    if n == FIRST:
        finish = "Set 11 already has a development base. Reconcile these results in 11B."
    where = batch_location(n, jobs, batches)
    return f"""# {key} · {title(n, jobs, batches)}

**Owner** One integration agent with a separate reviewer

**Where** {where}

**Inputs** All {len(batch_jobs)} dependency-ready returns in execution batch {n}. Original assignment IDs and source set numbers are preserved. {base}

{device_section}
**Scope** `docs/reports/{key}/`, integration fixes within the linked scopes and reviewed shared changes only.

[Single plan](../../README.md) · [Working agreement](../../../AGENTS.md) · [Defects](../../../docs/engineering/DEFECTS.md)

## Collect and reconcile

Read the [reports and recovery guide](../../../docs/reports/README.md). Run `python3 -B scripts/returns.py board {n} --github` on current main. Inspect existing PRs, checkpoints and unresolved reviews before assigning repairs. Save your own `docs/reports/{key}/return.json` on the integration branch. Use `[{key}]` first in its PR title.

Run only after the workers have returned or stopped. Do not start a later set. Read the linked briefs, their regression IDs, skill actions, pinned sources, licenses, acceptance checks and proposed shared diffs. Existing PRs and partial branches are inputs. Recover unfinished work here.

| Return | Replay on one product | Repair owner |
|---|---|---|
{matrix}

{conflict_section}
```sh
git status --short --branch
git fetch --no-tags origin '+refs/heads/*:refs/remotes/origin/*'
git worktree list
git branch -r --sort=-committerdate
gh pr list --state all --limit 200 --json number,title,headRefName,headRefOid,isDraft,mergeable,url
python3 -B scripts/plan.py --check
```

1. Use current main for controls. Check for an existing integration branch and report before creating `integration/batch-{n}-product` in a fresh worktree. Inspect assigned local worktrees read-only when available. Compare PR reviews, checks, commits and branch-only returns, including older pages if needed. For each ID log the original base, actual tested head, PR or branch, changed paths and missing work. Never upload private files, caches, binaries or credentials.
2. Compare each head to its merge base with `git diff --stat BASE...HEAD_SHA` and inspect the actual hunks. Check for already integrated work by behavior and tests. Incorporate clean dependencies before UI and registration changes. Port only reviewed deltas from stale branches. Preserve migrations, tests, licenses and the current plan. Never accept a whole side of a conflict blindly. Keep one shared writer. Propose changes outside scope separately. Do not delete overlapping branches or close unrelated PRs.
3. For a missing, stopped or failing return, reproduce the failure, save a checkpoint, repair within that ID or send the exact failing case and paths back to its owner. Apply the linked reconstruction skill and verify the original source terms. Require independent replay for each repair. Register defects with the first affected ID, expected vs observed, fixture, severity, owner and retest. Put blocked work and the exact resume command in `docs/reports/{key}/progress.md`. Continue all independent checks. Never publish a partial handoff.

## Verify the integrated result

{batch_focus(n, jobs, batches)}

## Independent replays for this set

{replays}

## Combined checks

Run the commands and negative controls in **every** linked brief. Keep raw evidence outside the source tree and retain durable sanitized links. In the integrated worktree run the following baseline plus affected native, Python, CAD, UI, solver and end-to-end workflows. Use pinned environments per AGENTS.md and at most two local build jobs.

```sh
git diff --check origin/main...HEAD
python3 -B -m unittest scripts.test_plan scripts.test_set_cycle scripts.test_agent_handoff scripts.test_repo_guard scripts.test_forge_dev
python3 -B scripts/forge_dev.py doctor
git rev-parse HEAD
```

For Workshop changes run `npm ci`, `npm test`, `npx tsc --noEmit` and `npm run build` in `new ui`. Use the same CAD-backed Playwright invocation as the full build workflow. Run the relevant pytest and native suites against the real dependencies. Record exit codes, measurements, skipped checks, platform and version. An absent required dependency, skipped mandatory check, red CI or lost capability keeps this set open.

{PACKAGE if batch_has_package(n, jobs, batches) else ""}{finish_instructions(key)}
## Deliver and advance

1. Push the integration branch and open or update a single PR with the matrix above. Have a different reviewer replay the combined changes and inspect every source, failure control and evidence link. Run `gh pr checks NUMBER --watch`. Fix failures and repeat affected and combined tests on the new SHA. Recheck main and the exact reviewed head before integration. Merge only with delegated authority and required reviews. If merge changes product content, rebuild and retest the receiving revision. Keep the actual tested product reachable from main. Record remaining limitations and rollback steps.
2. Retain one reviewed `return.json` per linked worker. For missing or stopped jobs recover the work, rerun its checks, keep the original evidence and record the repair in that same ID. Every worker report uses the issued input as `base`. Keep the combined source, tests, reviewed worker reports and supporting evidence in a tested commit descended from that input. Use an integration branch containing the latest main controls.
3. Use the normal `docs/reports/{key}/return.json` on the same PR. Set `base` to the issued input, `tested` to the combined tested commit and `status` to `ready` only after checks and review. Use `python3 -B "$CONTROL/scripts/returns.py" stamp {key}` at that commit, then commit only the report. Keep `working` or `blocked` during repairs. Preserve tested history when merging. A changed product requires a new test and stamp.
4. Run `python3 -B scripts/plan.py --check` and inspect the [automatic dispatch instructions](../../README.md#get-prompts-for-any-set) after merge. {finish} Keep the current review ledger and any unfinished evidence. Never make a worker wait for separate approval paperwork.
5. Formal qualification is separate. Keep the published B return immutable. For later evidence use `[ops-qualify-{n}b]` and `docs/reports/ops-qualify-{n}b/return.json`. Use `--template {n}B` for the independent review record. Save partial evidence as `draft.json`. Publish `{report_path(n)}` only with a contiguous chain, real reviewer, measured results, exact source revisions, evidence links and required package or device proofs. Keep approvals owner-only. A release needs the complete chain and a documented owner decision.
"""


def sync(plan, jobs, batches, write):
    for n in batches:
        path = plan / card_path(n)
        expected = card(n, jobs, batches)
        if write:
            path.parent.mkdir(exist_ok=True)
            path.write_text(expected, encoding="utf-8")
        check(path.is_file() and path.read_text(encoding="utf-8") == expected,
              f"Missing or stale {n}B assignment. Regenerate with --index")
    final = max(batches)
    for n in range(final + 1, LAST + 1):
        path = plan / card_path(n)
        retired = (f"# {n}B.001 · Retired integration alias\n\n"
                   f"This historical integration-card path is not a dispatchable set. "
                   f"The single plan now schedules source assignments in dependency-safe batches "
                   f"through {final}B. Use the generated agent_plans/README.md and `scripts/plan.py`.\n")
        if write and path.exists():
            path.write_text(retired, encoding="utf-8")
        elif path.exists():
            check(path.read_text(encoding="utf-8") == retired,
                  f"Stale retired {n}B alias. Regenerate with --index")
    for j in jobs.values():
        if j.group < FIRST:
            continue
        head = j.text.partition("\n## Execution and return\n")[0].rstrip()
        batch = batch_for_task(j.key, batches)
        head = head.replace("Treat the scope above as exclusive for this set.",
                            "Keep overlapping paths read-only and propose exact hunks in your report.")
        head = re.sub(r"(?<=\) · )Set \d+(?=\. Start only when the dispatcher)",
                      f"Execution batch {batch}", head)
        extra = ""
        if batch == 11:
            extra = (f"**Set 11 source** `{dispatch.SOURCE}`. The prior Linux package was built from "
                     f"`{dispatch.ARCHIVE}`. Keep those identities distinct. "
                     "Use the [recovery map](../../../docs/engineering/reviews/SET_11.md) for earlier PRs "
                     "and your remaining review checks. Continue now. Supersede old instructions to wait for "
                     "a 10B receipt. Keep the previous evidence and never mark an unrun check passed.\n\n")
        worker_footer = (
            f"\n\n## Execution and return\n\n**{location(j.key)}.** Use the product issued for execution "
            f"batch {batch}. If you already ran the launcher, skip this command and execute the brief. Otherwise resume your branch with this command.\n\n"
            f"```sh\ngit fetch --no-tags origin main && git show FETCH_HEAD:scripts/resume.sh | bash -s -- {j.key}\n```\n\n"
            + extra +
            f"Read the issued prompt once, then execute the assignment. Keep the same branch and PR. "
            f"Use `[{j.key}]` first in the title. Update `docs/reports/{j.key}/return.json` using "
            f"the [report procedure](../../../docs/reports/README.md). Keep existing evidence. "
            f"Coordinate shared changes and unavailable resources with "
            f"[{batch}B](../{batch}B/{batch}B.001.md). Keep responsibility through verified integration.\n\n"
            + finish_instructions(j.key)
        )
        expected = head + worker_footer
        if write:
            (plan / j.path).write_text(expected, encoding="utf-8")
        else:
            check(j.text == expected, f"Missing or stale handoff for {j.key}. Regenerate with --index")
