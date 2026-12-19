"""Sequential integration assignments and independently evidenced working revisions."""
import json
import re
import subprocess
from urllib.parse import urlsplit

START = "3cf23cb9059df6066145b50d64f2f23224df7cdf"
FIRST, LAST = 10, 67
ORDER = range(FIRST, LAST + 1)
LABELS = {f"{n}B": n for n in ORDER}
IDS = {f"{label}.001": n for label, n in LABELS.items()}
PACKAGED = {10, 11, 28, 43, 56, 57, 59, 62, 65, 66, 67}
LOCAL = set("""10.002 10.023 10.024 11.001 11.003 12.004 14.003 15.002 26.003
28.001 43.001 44.003 45.004 47.002 50.003 53.002 53.003 54.002 55.001 55.003
56.001 56.002 57.003 58.004 59.004 62.001 62.002 63.001 64.001 65.001 66.001 67.001""".split())
LOCAL_SETS = {int(k.split(".")[0]) for k in LOCAL} | PACKAGED
DEVICES = {54: "VR headset and tracked controllers", 55: "AR device, scale reference and recovery target"}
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


def title(n):
    return SPECIAL.get(n, f"Integrate Set {n}, test the combined changes and prepare Set {n+1}")


def location(key):
    n = IDS.get(key)
    if key in LOCAL or n in LOCAL_SETS:
        device = DEVICES.get(n) or {"54.002": DEVICES[54], "55.003": DEVICES[55]}.get(key)
        return LAPTOP + (f" with {device}" if device else "")
    return "Repository agent"


def card_path(n):
    return f"sets/{n}B/{n}B.001.md"


def report_path(n):
    return f"docs/reports/{n}B.001/handoff.json"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def template(n, jobs):
    result = dict(batch=f"{n}B", base="", product="", integrator="", reviewer="",
                  review_url="", checks_url="", checks_passed=False, jobs={
                      j.key: dict(source="", evidence="", observed="", passed=False)
                      for j in jobs.values() if j.group == n})
    if n in PACKAGED:
        result["package"] = dict(sha256="", url="", built_from="", replay_url="")
    if n in DEVICES:
        result["device_test_url"] = ""
    if n == LAST:
        result["owner_decision_url"] = ""
    return result


def validate(n, data, jobs, previous, ancestor):
    """Require a contiguous chain. Humans still inspect the linked evidence."""
    ref = template(n, jobs)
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
        expected = data["base"] if n == LAST else data["product"]
        check(pkg["built_from"] == expected, f"{label} package SHA mismatch")
    check(ancestor(data["base"], data["product"]) and ancestor(data["product"], "origin/main"),
          f"{label} needs full history and a tested product integrated into origin/main")
    return data["product"]


def history(root, jobs, unique, ancestor, *, published=False):
    result = {}
    last_data = None
    for n in ORDER:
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
        result[n] = validate(n, data, jobs, result.get(n-1, START), ancestor)
        if n == LAST:
            check(data["package"]["sha256"] == last_data["package"]["sha256"],
                  "67B must verify the same bytes as 66B")
        last_data = data
    return result


def route(history):
    if not history:
        return "10B"
    return str(max(history)+1) if max(history) < LAST else None


def footer(job):
    n = job.group
    return (f"\n## Execution and return\n\n**{location(job.key)}.** "
            + (f"Use the published {n-1}B product or the owner's explicit working SHA. " if n > FIRST else "")
            + f"Keep a separate branch. Push the tested commit and send the PR link, exact base and head, "
            f"evidence and outstanding issues under {job.key}. Put the ID in the PR title. "
            f"After **all** Set {n} workers have returned, give [Set {n}B](../{n}B/{n}B.001.md) "
            f"to one integration agent. Do not launch a later set yourself.\n")


def focus(n):
    if n == 10:
        return """The software from #109, #110 and #111 is integrated. Use [the verified Linux build](../../../docs/reports/10B.001/progress.md) at `b820db30d80e690c9a2c93386ebfff835a00dc05`. Run `bash docs/reports/10B.001/replay.sh` from clean main on your Linux laptop. This handles the download, identity verification and private reinstall checks below for the pinned build. Preserve its evidence and complete the interactive and independent checks. Use [the 24-return map](../../../docs/engineering/reviews/SET_10.md) to inspect later changes. Do not remerge returned branches.

Replay from an empty profile and again after saving and reopening. Measure 100 mm as 0.1 m in USD and 10 mm steel as 7.8 g. Export both M8 hands, inspect the actual section, edit and remove a mate, move the assembly and compare local and world bounds. Reproduce malformed storage recovery. Verify the edited BOM at 10.5 g, missing density as unknown, and the 240 to 360 RPM edit. Require exact STEP readback with the real service and an honest mesh fallback. Re-run each provider and rights test from 10.015–10.022. Label offline fixtures and live access separately. Record offline budgets using 10.024. Replace the preliminary 10.002 report with measured combined evidence in the review PR."""
    if n == 11:
        return "Reopen the same bolted plate on the downloaded artifact. Compare catalogue queries and dimensioned exports with 11.001–003. Run with no optional model installed and refuse assets with unknown rights."
    if n in DEVICES:
        return ("Record device model, runtime, permissions, calibration, observed errors and tracking loss on the "
                + DEVICES[n] + ". Include a recovery trace. An emulator cannot establish these results.")
    if n == 63:
        return "Map every open and closed defect to the affected revision and a replay. Repeat the original failing case, the fix and a neighboring case. Reopen failures with a named repair owner. Hold the candidate for any remaining mandatory defect."
    if n == 64:
        return "Preserve the sealed inputs. Have someone outside the implementation team compare the first run with the scoring rubric. Include failures, evidence gaps and reruns separately. Recheck regressions after repairs."
    if n == 65:
        return "Run every row of the demonstration matrix in the index on one clean candidate. Repeat CAD/units, gearbox, coupled solvers, evidence-bound AI edits and undo, rights, held-out life estimates, manufacturing exports, AR/VR claims and recovery. Independently sample the raw exports and compare against frozen tolerances. Publish a per-platform pass/fail/skip table with test links. Fix blockers and repeat before freezing."
    if n == 66:
        return "Use two independent clean builds of the identical frozen SHA. Compare archive members, UI and executable hashes, SBOM, licenses and build IDs. Investigate every difference. Keep the chosen artifact, checksum, machine-readable manifest, build log and known-good rollback archive. Reinstall offline and repeat recovery with copies of user files. Any product fix requires a new freeze and two new builds."
    if n == 67:
        return "Retrieve the exact 66B artifact by digest. Do not rebuild, retag or publish. Compare the installed identity, sample the examples, verify rollback and reconcile every published claim against independent evidence. Obtain the actual release owner's documented decision and record its URL. A HOLD keeps this assignment open. Deliver the artifact links, checksums, limits, support notes and recovery instructions. There is no Set 68."
    return ("Repeat the user-visible outcomes below on one revision. Compare each measurement to the brief's "
            "reference and tolerance, test an invalid input and reopen saved state where applicable. "
            f"Read Set {n+1}'s inputs and demonstrate that its consumers can load these outputs.")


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


def card(n, jobs):
    key = f"{n}B.001"
    rows = [j for j in jobs.values() if j.group == n]
    matrix = "\n".join(f"| [{j.key}](../{n}/{j.key}.md) | {j.title} | {j.owner} |" for j in rows)
    replays = "\n\n".join(acceptance(j) for j in rows)
    base = ("Use the recorded common Set 9 base from the return map. Confirm ancestry."
            if n == FIRST else f"Use the product in `{report_path(n-1)}` as the shared input.")
    finish = (f"Verify that `--next` issues **Set {n+1}** with this exact product in every prompt. "
              f"Send the numbered briefs separately. After all returns run `--set {n+1}B`."
              if n < LAST else "Verify that `--next` reports the end of the plan. Deliver the signed decision separately.")
    return f"""# {key} · {title(n)}

**Owner** One integration agent with a separate reviewer

**Where** {location(key)}

**Inputs** All {len(rows)} returns from Set {n}. {base}

**Scope** `docs/reports/{key}/`, integration fixes within the linked scopes and reviewed shared changes only.

[Single plan](../../README.md) · [Working agreement](../../../AGENTS.md) · [Defects](../../../docs/engineering/DEFECTS.md)

## Collect and reconcile

Run only after the workers have returned or stopped. Do not start a later set. Read the linked briefs, their regression IDs, skill actions, pinned sources, licenses, acceptance checks and proposed shared diffs. Existing PRs and partial branches are inputs. Recover unfinished work here.

| Return | Replay on one product | Repair owner |
|---|---|---|
{matrix}

```sh
git status --short --branch
git fetch --no-tags origin '+refs/heads/*:refs/remotes/origin/*'
git worktree list
git branch -r --sort=-committerdate
gh pr list --state all --limit 200 --json number,title,headRefName,headRefOid,isDraft,mergeable,url
python3 -B scripts/plan.py --check
```

1. Use current main for controls. Check for an existing integration branch and report before creating `integration/set-{n}-product` in a fresh worktree. Inspect assigned local worktrees read-only when available. Compare PR reviews, checks, commits and branch-only returns, including older pages if needed. For each ID log the original base, actual tested head, PR or branch, changed paths and missing work. Never upload private files, caches, binaries or credentials.
2. Compare each head to its merge base with `git diff --stat BASE...HEAD_SHA` and inspect the actual hunks. Check for already integrated work by behavior and tests. Incorporate clean dependencies before UI and registration changes. Port only reviewed deltas from stale branches. Preserve migrations, tests, licenses and the current plan. Never accept a whole side of a conflict blindly. Keep one shared writer. Propose changes outside scope separately. Do not delete overlapping branches or close unrelated PRs.
3. For a missing, stopped or failing return, reproduce the failure, save a checkpoint, repair within that ID or send the exact failing case and paths back to its owner. Apply the linked reconstruction skill and verify the original source terms. Require independent replay for each repair. Register defects with the first affected ID, expected vs observed, fixture, severity, owner and retest. Put blocked work and the exact resume command in `docs/reports/{key}/progress.md`. Continue all independent checks. Never publish a partial handoff.

## Verify the integrated result

{focus(n)}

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

{PACKAGE if n in PACKAGED else ""}## Deliver and advance

1. Push the integration branch and open or update a single PR with the matrix above. Have a different reviewer replay the combined changes and inspect every source, failure control and evidence link. Run `gh pr checks NUMBER --watch`. Fix failures and repeat affected and combined tests on the new SHA. Recheck main and the exact reviewed head before integration. Merge only with delegated authority and required reviews. If merge changes product content, rebuild and retest the receiving revision. Keep the actual tested product reachable from main. Record remaining limitations and rollback steps.
2. From updated main create a separate evidence PR. Run `python3 -B scripts/plan.py --template {n}B` and save the filled JSON at `{report_path(n)}`. Use full commit IDs for `base` (shared input), `product` (tested integrated revision) and each `source` (reviewed return or receiving fix). Give actual measured observations and permanent HTTPS evidence per row. Link the independent review and the CI run. Fill any package or device fields from the real replay. Only mark passed after verification. Keep `agent_plans/record.json` for the release owner's separate decisions.
3. Run `python3 -B scripts/plan.py --check` with full Git history. Publish the reviewed evidence through the normal PR process. From a clean, updated main run `python3 -B scripts/plan.py --next`. {finish} If controls or history are stale, fetch full history, refresh the clean checkout and repeat. Never fabricate approval or publish a release.
"""


def sync(plan, jobs, write):
    for n in ORDER:
        path = plan / card_path(n)
        expected = card(n, jobs)
        if write:
            path.parent.mkdir(exist_ok=True)
            path.write_text(expected, encoding="utf-8")
        check(path.is_file() and path.read_text(encoding="utf-8") == expected,
              f"Missing or stale {n}B assignment. Regenerate with --index")
    for j in jobs.values():
        if j.group < FIRST:
            continue
        head = j.text.partition("\n## Execution and return\n")[0].rstrip()
        expected = head + "\n" + footer(j)
        if write:
            (plan / j.path).write_text(expected, encoding="utf-8")
        else:
            check(j.text == expected, f"Missing or stale handoff for {j.key}. Regenerate with --index")
