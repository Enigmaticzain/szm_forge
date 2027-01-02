#!/usr/bin/env python3
"""Issue one dependency-safe SZM Forge batch. Only the release owner records reviewed decisions."""
import argparse
from collections import defaultdict
from dataclasses import dataclass
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

if __package__:
    from . import claims as ownership, dispatch as flow, returns, set_cycle as cycle
else:
    import claims as ownership, dispatch as flow, returns, set_cycle as cycle

ROOT = Path(__file__).resolve().parents[1]
CHECKOUT = ROOT  # Ownership always comes from the remote of the checkout that holds these tools.
PLAN = ROOT / "agent_plans"
PRODUCT = "86967f4b900bfefca1635a841a4810d6dd13e23f"
URL = "https://github.com/Enigmaticzain/szm_forge"
SHA = re.compile("[a-f0-9]{40}")
ID = re.compile(r"([1-9]\d*)\.(\d{3})")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    data = {}
    for key, value in pairs:
        require(key not in data, f"Repeated key {key}")
        data[key] = value
    return data


@dataclass(frozen=True)
class Job:
    key: str
    title: str
    origin: str
    owner: str
    inputs: tuple
    scope: tuple
    text: str

    @property
    def group(self):
        return int(self.key.split(".")[0])

    @property
    def path(self):
        return f"sets/{self.group}/{self.key}.md"


def read_jobs():
    jobs = {}
    for file in (PLAN / "sets").rglob("*.md"):
        if re.fullmatch(r"[1-9]\d*B", file.parent.name) and file.name == f"{file.parent.name}.001.md":
            continue
        text = file.read_text(encoding="utf-8")
        first = re.fullmatch(r"# ([1-9]\d*\.\d{3}) · (.+)", text.split("\n")[0])
        require(first, f"Invalid heading in {file}")
        key, title = first.groups()

        def field(name):
            values = re.findall(r"^\*\*" + name + r"\*\* (.+)$", text, re.M)
            require(len(values) == 1, f"{key} needs exactly one {name}")
            return values[0]

        raw = field("Scope")
        paths = tuple(re.findall("`([^`]+)`", raw))
        require(paths and raw == " · ".join(f"`{p}`" for p in paths), f"{key} scope syntax")
        job = Job(key, title, field("Origin"), field("Owner"), tuple(field("Inputs").split(", ")),
                  paths, text)
        require(file == PLAN / job.path and key not in jobs, f"Duplicate or misplaced {key}")
        jobs[key] = job
    return dict(sorted(jobs.items(), key=lambda item: (item[1].group, item[0])))


# Stable IDs for the integration repairs, licensed asset adapters and machine studies.
EXTENSIONS = {
    "10.003": "EXAMPLE-UNITS",
    "10.004": "ANSWER-UNITS",
    "10.005": "MATE-FEATURE",
    "10.006": "BOUNDS-FINITE",
    "10.007": "LIVE-INSPECTOR",
    "10.008": "CONNECTED-SECTION",
    "10.009": "RECOVERY-PORT",
    "10.010": "STRICT-STARTER",
    "10.011": "STEP-REPLAY",
    "10.012": "DEPENDENCY-PORT",
    "10.013": "CONTACT-PORT",
    "10.014": "BOM-GEAR",
    "10.015": "SIMREADY-INDEX",
    "10.016": "USD-UNITS",
    "10.017": "MJCF-MODEL",
    "10.018": "SDF-MODEL",
    "10.019": "GLTF-PREVIEW",
    "10.020": "ASSET-RIGHTS",
    "10.021": "SHADER-METAL",
    "10.022": "OEM-PACKAGES",
    "10.023": "BUILD-DIFF",
    "10.024": "BENCH-TOOLS",
    "11.002": "ASSET-REGISTRY",
    "11.003": "STARTER-EXIT",
    "11.004": "PATTERN-POSITION",
    "11.005": "UNIT-USD",
    "11.006": "MATE-CANCEL",
    "11.007": "WORLD-BOUNDS",
    "11.008": "LIVE-CAD-INSPECTOR",
    "11.009": "PERSISTENCE-RECOVERY",
    "11.010": "STEP-ACCEPTANCE",
    "11.011": "MESH-FALLBACK",
    "11.012": "BOM-MISSING-DENSITY",
    "11.013": "GEAR-CANCEL",
    "11.014": "NVIDIA-SIMREADY",
    "11.015": "USD-SCALE",
    "11.016": "MJCF-JOINT",
    "11.017": "SDF-GEOMETRY",
    "11.018": "GLTF-PREVIEW-LANE",
    "11.019": "ASSET-PERMISSION",
    "11.020": "APPEARANCE-MATERIAL",
    "11.021": "GRIPPER-CATALOG",
    "11.022": "PACKAGE-IDENTITY",
    "11.023": "RESOURCE-BUDGET",
    "11.024": "DEFECT-CLOSURE",
    "12.004": "ASSET-SHELF",
    "12.005": "ASSET-MEASURE",
    "13.003": "ASSET-LINK",
    "14.003": "ASSET-PILOT",
    "21.003": "BEARING-SWAP",
    "26.003": "DEPOT-SCALE",
    "29.002": "SERVICE-HISTORY",
    "30.005": "ALLOY-STATE",
    "30.006": "FLUID-STATE",
    "30.007": "CYCLE-COUNTS",
    "30.008": "SURFACE-LOSS",
    "31.005": "MATERIAL-STUDY",
    "34.004": "FATIGUE-DAMAGE",
    "39.003": "DEGRADATION-UQ",
    "40.002": "SENSOR-ALIGN",
    "41.002": "HEALTH-VIEW",
    "42.003": "LIFE-BACKTEST",
    "45.007": "FIXTURE-STAGE",
    "45.008": "CABIN-DUCT",
    "45.009": "INSTRUMENT-LOOP",
    "46.004": "STAGE-ERROR",
    "46.005": "BENCH-OPTICS",
    "46.006": "DUCT-TWIN",
    "46.007": "THERMAL-CYCLE",
    "47.004": "STAGE-CORRELATE",
    "47.005": "LOT-TRAVELER",
    "48.005": "INSPECTION-GUARD",
    "49.002": "SHOP-REPLAY",
    "50.004": "SERVICE-DECISION",
    "51.002": "ENGINEERING-TOOLS",
    "52.004": "MACHINE-TRADEOFF",
    "53.003": "WORKSHOP-LIFE",
    "57.004": "BRAKE-THERMAL",
    "58.007": "TYRE-DATA",
    "59.006": "VEHICLE-CYCLE",
    "60.004": "LIFE-CHASSIS",
    "61.002": "BLIND-DOMAINS",
    "62.002": "THREAD-REPLAY",
}

# Keep the historical 150 outcomes and P01–P24 traceable separately.
ADDITIONS = {"EXAMPLE", "INSPECT", "ANSWER", "COMPARE", "SECTION", "WALKTHROUGH",
             "VEHICLE", "REACTIONS", "STUDY"} | set(EXTENSIONS.values())
REFERENCES = "docs/engineering/REUSE.md"
PIN = r"https://github\.com/[^/\s]+/[^/\s]+/blob/[a-f0-9]{40}/[^#\s)]+"
SOURCE = PIN + r"#L[1-9][0-9]*"


def source_index():
    """Read the reviewed file, blob and terms triples without network access."""
    data = (ROOT / REFERENCES).read_text(encoding="utf-8")
    links = {}
    for line in data.splitlines():
        if not line.startswith("| ") or line.startswith("| Project |"):
            continue
        row = re.search(rf"\]\(({SOURCE})\) \| `([a-f0-9]{{40}})` \| \[[^]]+\]\(({PIN})\) \|$", line)
        require(row, "Malformed reference in " + REFERENCES)
        url, blob, terms = row.groups()
        require(url not in links and int(blob, 16), f"Duplicate or empty reference {url}")
        require(url.split("/blob/")[1][:40] == terms.split("/blob/")[1][:40]
                and url.split("/blob/")[0] == terms.split("/blob/")[0],
                f"Terms from another project or revision for {url}")
        links[url] = terms
    require(links, "Missing reviewed sources")
    return links


def check_reuse(job, sources, *, directory=None):
    """Validate the issuing instructions, independently of the product checkout."""
    key = job.key
    require(f"`docs/reports/{key}/`" in job.text and f"`handoff/{key}/`" not in job.text,
            f"{key} needs its own report directory under docs/reports")
    report_only = job.scope == (f"docs/reports/{key}",)
    boundary = "Replay protocol" if report_only else "Implementation"
    block = re.findall(
        rf"^## Reuse and proof\n(.*?)^## {re.escape(boundary)}$",
        job.text, re.S | re.M,
    )
    require(len(block) == 1, f"{key} needs one reuse and proof section")
    if report_only:
        require("This assignment is report-only." in job.text
                and "Do not edit code" in job.text,
                f"{key} report-only replay must forbid product edits")
    for label in ("Skill", "Reuse", "Integration", "Prove"):
        fields = re.findall(rf"^\*\*{label}\*\* (\S.*)$", block[0], re.M)
        require(len(fields) == 1, f"{key} needs one {label} instruction")
        if label == "Skill":
            links = re.findall(r"\]\(([^)]+)\)", fields[0])
            require(len(links) >= 2 and links[0] == "../../../.agents/skills/szm-feature-reconstruction/SKILL.md",
                    f"{key} needs the Forge skill and a specialist skill")
            for link in links:
                if link.startswith("https:"):
                    require(re.fullmatch(PIN, link) and link.endswith("/reverse-engineer-anything/SKILL.md"),
                            f"{key} unpinned external skill")
                else:
                    require(re.fullmatch(r"\.\./\.\./\.\./\.(agents|claude)/skills/[\w-]+/(SKILL|skill)\.md", link)
                            and (directory or (PLAN / job.path).parent).joinpath(link).is_file(), f"{key} missing skill {link}")
    rows = [line for line in block[0].splitlines() if line.startswith("- ")]
    require(rows, f"{key} needs a pinned implementation")
    for line in rows:
        links = re.findall(r"\]\(([^)]+)\)", line)
        require(len(links) == 2 and sources.get(links[0]) == links[1], f"{key} unverified source or terms")


def check_jobs(jobs, baseline):
    sources = source_index()
    scopes = defaultdict(dict)
    origins = set(baseline)
    previous = number = 0
    for key, job in jobs.items():
        require(key == job.key and ID.fullmatch(key), f"Invalid job {key}")
        if job.group != previous:
            require(job.group == previous + 1, f"Missing set before {key}")
            number, previous = 0, job.group
        number += 1
        require(key == f"{job.group}.{number:03d}", f"Missing or repeated number at {key}")
        require(job.origin not in origins, f"Duplicated source {job.origin}")
        if key in EXTENSIONS:
            require(job.origin == EXTENSIONS[key], f"{key} lost its assigned outcome")
        origins.add(job.origin)
        require(job.inputs and len(set(job.inputs)) == len(job.inputs), f"{key} duplicate or missing input")
        for dep in job.inputs:
            if dep == "baseline":
                require(job.group == 1 and len(job.inputs) == 1, f"{key} invalid baseline marker")
            elif dep.startswith("accepted "):
                require(dep[9:] in baseline, f"{key} unknown acceptance {dep}")
            else:
                require(dep in jobs and jobs[dep].group < job.group, f"{key} needs earlier input {dep}")
        require(job.scope, f"{key} empty scope")
        for path in job.scope:
            p = PurePosixPath(path.casefold())
            require(not p.is_absolute() and ".." not in p.parts and p.parts and "\\" not in path
                    and str(p) == path.casefold(), f"{key} invalid path {path}")
            for other, writer in scopes[job.group].items():
                require(writer == key or not (p == other or p in other.parents or other in p.parents),
                        f"Set {job.group} overlapping scope {path} with {writer}")
            scopes[job.group][p] = key
        if job.group == 1:
            require(job.scope == (f"handoff/{key}",), f"{key} must deliver isolated evidence")
        else:
            check_reuse(job, sources)
    require(set(EXTENSIONS) <= set(jobs), "Missing integration or lifecycle brief")
    # Historical diagnostics are evidence. Every implementation must reach release review.
    reachable = set()
    pending = [f"{previous}.001"]
    while pending:
        key = pending.pop()
        if key in jobs and key not in reachable:
            reachable.add(key)
            pending.extend(jobs[key].inputs)
    missing = [k for k, job in jobs.items() if job.group > 1 and k not in reachable]
    require(not missing, f"Release review cannot reach {missing}")
    required = ADDITIONS | {f"{n:03d}" for n in range(1, 151)} | {f"P{n:02d}" for n in range(1, 25)}
    require(origins == required and len(baseline) == 14, "Incomplete migration of outcomes or reviews")


def evidence(entry, label):
    require(isinstance(entry, dict) and SHA.fullmatch(entry["sha"]) and int(entry["sha"], 16)
            and re.fullmatch(r"https://[^\s/]+/\S+", entry["evidence"]), f"{label} needs SHA and evidence URL")


def current(jobs, record):
    """Completed sets form a prefix. Each implementation set closes on its final review."""
    accepted, closed = record["accepted"], record["closed"]
    require(isinstance(accepted, dict) and isinstance(closed, dict), "Invalid decision record")
    require(record["product"] == PRODUCT and record["approval"].strip(), "Missing approved product")
    for n, item in record["baseline"].items():
        require(item["sha"] == PRODUCT and item["evidence"].strip(), f"Missing evidence {n}")
    batches = cycle.execution_batches(jobs)
    total = max(batches)
    active = len(closed) + 1
    require(set(closed) == {str(i) for i in range(1, active)} and active <= total + 1,
            "Set decisions must be consecutive")
    for k, item in closed.items():
        evidence(item, f"Set {k}")
        if 1 < int(k) < total:
            final = item.get("final_job")
            require(final in accepted and final in jobs
                    and task_stage(jobs[final], batches) == int(k),
                    f"Set {k} needs the receipt that completed it")
    for k, item in accepted.items():
        require(k in jobs and task_stage(jobs[k], batches) <= active,
                f"Premature or unknown acceptance {k}")
        evidence(item, k)
        author, reviewer = item["author"].strip(), item["reviewer"].strip()
        require(author and reviewer and author.casefold() != reviewer.casefold(),
                f"{k} requires independent review")
    for k, job in jobs.items():
        require(task_stage(job, batches) >= active or k in accepted,
                f"Cannot skip {k} when closing its set")
    if 1 < active < total:
        require(any(task_stage(job, batches) == active and k not in accepted
                    for k, job in jobs.items()),
                "Record the final acceptance and combined product together")
    return active, closed[str(active - 1)]["sha"] if closed else PRODUCT


def load():
    for pattern in ("generate_plans.py", ".planning/ROADMAP.md", ".planning/phases/*/*-PLAN.md",
                    "docs/Phase6/INTEGRATION_ROADMAP_PHASE6.md", "docs/reports/*_ROADMAP*.md",
                    ".kiro/specs/expanded-shape-library/tasks.md"):
        require(not any(ROOT.glob(pattern)), f"Retired planning entry found: {pattern}")
    for path in PLAN.rglob("*"):
        if path.is_file() and path.suffix.lower() in {".md", ".csv", ".json", ".py"}:
            rel = path.relative_to(PLAN).as_posix()
            annual_file = rel in {"annual/guide.md", "annual/calendar.md"} or re.fullmatch(
                r"annual/library/(?:6[89]|[789][0-9]|[1-5][0-9]{2})\.md", rel)
            require(annual_file or rel in {"README.md", "record.json"} or (rel.startswith("sets/") and rel.endswith(".md")),
                    f"Unexpected file beside the single plan: {rel}")
    jobs = read_jobs()
    record = json.loads((PLAN / "record.json").read_text(encoding="utf-8"), object_pairs_hook=unique)
    check_jobs(jobs, record["baseline"])
    current(jobs, record)
    return jobs, record


def available(jobs, record):
    active, _ = current(jobs, record)
    batches = cycle.execution_batches(jobs)
    return [k for k, job in jobs.items()
            if task_stage(job, batches) == active and k not in record["accepted"]]


def task_stage(job, batches):
    """Keep Sets 1–9 on their historical labels; schedule Set 10 onward by batch."""
    return job.group if job.group < cycle.FIRST else cycle.batch_for_task(job.key, batches)


def set_keys(number, jobs):
    """Return one dependency-safe batch, preserving the original assignment IDs."""
    batches = cycle.execution_batches(jobs)
    if number in batches:
        return batches[number]
    keys = [key for key, job in jobs.items() if job.group == number and number < cycle.FIRST]
    require(keys, f"Unknown execution batch {number}. Choose 1 through {max(batches)}.")
    return keys


def handoffs(jobs, published=False):
    trail = cycle.history(ROOT, jobs, unique, lambda x, y: git_ok("merge-base", "--is-ancestor", x, y),
                          published=published)
    batches = cycle.execution_batches(jobs)
    for n in trail:
        previous = flow.SOURCE if n == flow.FIRST_BATCH else trail.get(n - 1, cycle.START)
        returns.require_batch(ROOT, n, batches[n], previous, published)
    return trail


def working_products(jobs, *, published=True):
    return flow.working(ROOT, cycle.execution_batches(jobs), git_ok, published=published)


def active_claims():
    """Live shared ownership. Raises when it cannot be read, so nothing is issued on a guess."""
    manager = ownership.open_manager(CHECKOUT)
    active = manager.active_claims()
    text = ownership.notice(manager.store)
    if text:
        print(text, file=sys.stderr)
    return manager, active


def claim_terms(key, jobs=None):
    """Write scope to reserve for an ID, and the IDs that must be idle while it runs.

    Paths that the plan shares between workers of one batch are read-only for all of
    them, so they are left out. Integration and the workers of its batch exclude each other.
    """
    jobs = read_jobs() if jobs is None else jobs
    batches = cycle.execution_batches(jobs)
    integrations = cycle.batch_ids(batches)
    if key in integrations:
        return (f"docs/reports/{key}",), tuple(set_keys(integrations[key], jobs))
    if key not in jobs:
        return (), ()
    batch = task_stage(jobs[key], batches)
    shared = {path for left, right, a, b in batches.scope_conflicts.get(batch, ())
              for name, path in ((left, a), (right, b)) if name == key}
    return (tuple(path for path in jobs[key].scope if path not in shared),
            (f"{batch}B.001",) if batch >= cycle.FIRST else ())


class PendingCleanup(ValueError):
    """A merged B is still waiting for its verification or cleanup."""


def confirm_previous(products, batches):
    """No persistent local success bit. Re-read the last receiving PR even after a restart."""
    last = max(products)
    if last >= 14:
        if __package__:
            from . import closeout, finish
        else:
            import closeout, finish
        try:
            closeout.confirm(finish, last, products[last], batches[last])
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            raise PendingCleanup(f"Set {last}B still held. {exc}") from exc


def next_stage(jobs, products, *, live=False, claims=None, receipts=None):
    # Ownership is read before the PR states. A worker publishes and then releases, so an ID
    # that is already free here also shows its finished PR in the later read.
    if claims is None:
        manager, claims = active_claims()
        receipts = manager.receipts
    batches = cycle.execution_batches(jobs)
    if max(products) >= 14:
        require(live, "Refresh verified cleanup with --next --live before advancing")
        confirm_previous(products, batches)
    final = max(batches)
    signed = False
    if final in products:
        qualified = handoffs(jobs, True)
        signed = all(qualified.get(n) == products[n] for n in products if n >= flow.FIRST_BATCH)
    return flow.next_work(ROOT, batches, products, live=live, signed=signed, claims=claims,
                          receipts=receipts, repo=CHECKOUT)


def context_packet(key, jobs, record, base=None, *, products=None):
    """The owner schedules work. The decision record tracks independent acceptance."""
    active, approved = current(jobs, record)
    batches = cycle.execution_batches(jobs)
    integration_ids = cycle.batch_ids(batches)

    def prior(n):
        return (working_products(jobs) if products is None else products).get(n-1)

    if key in integration_ids:
        n = integration_ids[key]
        require(base is None or (SHA.fullmatch(base) and int(base, 16)), "Use a full 40-character handoff commit for --base")
        product = base or (cycle.START if n == cycle.FIRST else prior(n))
        return dict(task=key, set=f"{n}B", title=cycle.title(n, jobs, batches), owner="Integration lead",
                    product_sha=product, approved_product_sha=approved, replay_only=False,
                    package_source_sha=flow.ARCHIVE if n in (10, 11) else None,
                    brief="agent_plans/" + cycle.card_path(n), scope=[f"docs/reports/{key}/"],
                    inputs=set_keys(n, jobs), rules="AGENTS.md",
                    where=cycle.batch_location(n, jobs, batches),
                    report_path=f"docs/reports/{key}/", checkpoint=str(returns.path(key)),
                    next=f"python3 -B scripts/plan.py --prompt {key}" + (f" --base {base}" if base else ""),
                    note="Check the current return matrix before integration. Preserve the owner record.")
    require(key in jobs, "Choose a dotted ID listed in the single plan, for example 2.001")
    if base is not None:
        require(SHA.fullmatch(base) and int(base, 16), "Use a full 40-character handoff commit for --base")
    job = jobs[key]
    batch = task_stage(job, batches)
    receipt = record["accepted"].get(key)
    product = base or (receipt["sha"] if receipt else approved)
    if batch > cycle.FIRST and not receipt and base is None:
        product = prior(batch)
    if receipt:
        note = "Reviewed job. Use this brief for replay only. Preserve the recorded decision."
    else:
        note = "Run only the owner's selected set. Verify the listed inputs on the working commit before editing."
        if not product:
            note = (f"PREVIEW ONLY. Run --next to continue the current batch. The {batch-1}B integrator "
                    "issues the next working revision through the normal reviewed PR.")
        elif batch > active and job.group <= cycle.FIRST and base is None:
            note += (" The recorded baseline may predate the preceding set. Use --base with its actual"
                     " combined handoff SHA when available. You can dispatch while review is pending.")
    if base is not None:
        note += " The supplied handoff is a working revision and grants no new approval."
    if batch == 11 and not receipt and product == flow.SOURCE:
        note = (f"Start now on the issued development source {flow.SOURCE}. The packaged build was made "
                f"from {flow.ARCHIVE}. The runtime files match. Continue any existing checkpoint. "
                "The unfinished 10B review travels with this work. Never wait for a separate receipt.")
    return {
        "checkpoint": str(returns.path(key)),
        "package_source_sha": flow.ARCHIVE if batch == 11 else None,
        "overlaps": [list(pair) for pair in batches.scope_conflicts.get(batch, ()) if key in pair[:2]],
        "task": key, "set": batch, "source_set": job.group, "title": job.title, "owner": job.owner,
        "where": cycle.location(key),
        "product_sha": product, "approved_product_sha": approved, "replay_only": bool(receipt),
        "brief": "agent_plans/" + job.path, "scope": list(job.scope), "inputs": list(job.inputs),
        "rules": "AGENTS.md",
        "report_path": f"docs/reports/{key}/" if job.group > 1 else job.scope[0] + "/",
        "next": f"python3 -B scripts/plan.py --prompt {key}" + (f" --base {base}" if base else ""),
        "note": note,
    }


def reserve_text(key):
    """The one ownership rule in every worker and integration prompt."""
    return (f"Before creating a branch, check live PRs, remote heads, claims and returns for {key} and its scope. "
            "Reuse the existing branch and PR across retries, reviews and provider changes. "
            "If several match, preserve all tips and route reconciliation to the integrator. "
            f"Reserve {key} with python3 -B scripts/plan.py --launch {key} --holder AGENT --branch BRANCH "
            "from the current main checkout. Any exit code except 0 means that you do not own it: do not edit, "
            "resume or integrate it. If ownership is unavailable or not activated, stop and tell the repository owner. "
            "Open PRs, drafts and local files never replace the reservation. "
            "Without it only a working or blocked report is accepted. "
            "Recheck before publishing. After verified integration, report branch cleanup or name the blocker "
            "and responsible integrator on the same PR.")


def delivery_instructions(key, n):
    if n < 14:
        return ""
    recovery = {
        "14.001": "Recover #218 generator and tests. Reconcile proposed shared catalogue and UI hunks.",
        "14.002": "Linked follow-up to #217. Reuse the existing implementation on the issued product. "
                  "Preserve the old report as pr-217.json before restamping and replay the inspector proposal.",
        "14.003": "Laptop and licensed real supplier package required. Verify dependencies, collider and inertia "
                  "independently. Record the NVIDIA gap even when a fallback passes.",
        "15.001": "Batch 14. Recover #219 and the four proposed patches. Keep shared changes proposal-only.",
        "14B.001": "Reuse #220 as a checkpoint only. Reconcile #217, #218 and #219 with the supplier result.",
        "15.003": "Recover #222 on the verified 14B product.",
        "16.001": "Recover blocked #226 on the verified 14B product.",
        "17.001": "Replay the existing #224 implementation on the verified 14B product.",
        "21.001": "Replay #223. Preserve the original byte-for-byte as docs/reports/21.001/pr-223.json.",
        "15B.001": "Recover #228 evidence only. Do not promote the old product.",
        "24.001": "Batch 16. Link #231 on the issued product. Keep its original receipt and archived "
                  "tip. Reuse the solver diagnostics and submit a tested successor on fix/24.001-diagnostics "
                  "if none exists. Reconcile the old tested revision explicitly when stamping.",
    }
    note = recovery.get(key, "")
    if n == 14:
        note += " Read docs/reports/ops-verified-set-delivery/RECOVERY.md on CONTROL."
    if key.endswith("B.001"):
        return note + (
            " One B integrator owns repairs, conflicts, verification and cleanup. Read every worker PR, "
            "return and review thread. For failed or stopped jobs release the B lease, recover and restamp the same "
            "worker under its claim, release it and resume B. Merge fresh main and the exact worker heads "
            "into one candidate. Replay all rows and negative controls, then stamp and commit only the return. "
            "Obtain replay by a reviewer independent of all workers and the integrator on that final head, "
            "covering worker/criterion tags, combined "
            "and negative. Retest and renew review on any change. Use finish.py NUMBER --integrate HEAD "
            "--watch once with the documented reviewer record. If a receiving defect requires changed code, "
            f"preserve the failure and follow the owner-authorized ops-repair-{n}b procedure in "
            "docs/reports/README.md. After main CI and delivery refresh clean "
            "CONTROL, run python3 -B scripts/finish.py NUMBER --closeout HEAD and "
            "python3 -B scripts/plan.py --next --live. Report the verified "
            "base and prompts. Never launch the next set or grant qualification.\n")
    return note + (
        " Use one PR and the issued base. Repair failures there and transfer the released head to "
        "the B integrator. Only the combined B is merged. Never independently merge a worker.\n")


def current_brief(text, key, batch):
    """Keep pinned technical checks. Replace obsolete delivery steps in the issued packet only."""
    if batch < 14:
        return text
    body, marker, tail = text.partition("## Finish this assignment on main")
    if not marker:
        return text
    steps = """
## Return evidence

Run `python3 -B "$CONTROL/scripts/returns.py" criteria ID` in the task worktree.
Reproduce defects and add regressions. Record actual and expected results, units,
negative controls, scope, rights and limitations. Keep required gaps in draft.
Stamp the tested commit and push a report-only commit on the same PR. Recheck
changed heads, CI and review threads. Never self-approve.
""".replace("criteria ID", "criteria " + key)
    if not key.endswith("B.001"):
        return body + steps + "Release the worker claim. Wait for the user to select the B integrator.\n"
    _, _, qualification = tail.partition("5. Formal qualification is separate.")
    require(qualification, "Missing formal qualification instructions")
    return (body + steps + delivery_instructions(key, batch)
            + "\nFormal qualification is separate." + qualification)


def prompt(key, jobs, record, base=None, *, products=None):
    packet = context_packet(key, jobs, record, base, products=products)
    product = packet["product_sha"]
    batches = cycle.execution_batches(jobs)
    integration_ids = cycle.batch_ids(batches)
    if key in integration_ids:
        n = integration_ids[key]
        line = f"Shared input commit {product}." if product else f"PREVIEW ONLY. Run --next and complete the current integration before editing."
        return (f"Work only on SZM Forge {key} for execution batch {n}B. {line}\n"
                f"Read {URL}/blob/main/AGENTS.md and {URL}/blob/main/{packet['brief']}. "
                + reserve_text(key) + "\n\n"
                + current_brief(cycle.card(n, jobs, batches), key, n))
    job = jobs[key]
    batch = task_stage(job, batches)
    dispatch = ""
    conflicts = [
        item for item in batches.scope_conflicts.get(batch, ())
        if key in item[:2]
    ]
    if conflicts:
        partners = sorted({
            right if left == key else left
            for left, right, _, _ in conflicts
        })
        paths = sorted({path for _, _, left, right in conflicts for path in (left, right)})
        dispatch += (
            "This batch has other dependency-ready workers with overlapping write scopes: "
            + ", ".join(partners) + ". "
            "Keep overlapping paths read-only. Use a separate worktree and return proposed diffs "
            "with exact hunks. Test the proposal in a disposable worktree at the same SHA and record "
            "its digest. Do not merge or cherry-pick shared-file changes. The batch "
            "integrator will reconcile the listed overlaps: " + ", ".join(paths) + ".\n"
        )
    if job.group == 10:
        dispatch = (f"Use the shared Set 9 handoff for all workers. Check {URL}/blob/main/docs/engineering/reviews/SET_7.md "
                    "and compare prior returns before editing. The integrator retests the combined artifact after all returns.\n")
        if base is None and not packet["replay_only"]:
            dispatch += ("Check that this default commit contains the actual Set 9 drawing and combined product. "
                         "If it predates them, obtain the handoff and reissue this brief with --base before editing.\n")
    work = (f"Fetch and verify working commit {product} in an isolated worktree. " if product else
            "No working commit issued. Read this brief for preparation only. ")
    return (f"Work only on SZM Forge {key} in execution batch {batch} (legacy source group {job.group}). "
            "Do not start a later batch concurrently.\n"
            f"{packet['note']}\n"
            f"Read {URL}/blob/main/agent_plans/README.md and {URL}/blob/main/AGENTS.md first.\n"
            f"{delivery_instructions(key, batch)}{dispatch}Your brief is {URL}/blob/main/agent_plans/{job.path}\n"
            f"{work}"
            "Keep the current main checkout for plan commands. "
            "Ignore retired assignment instructions present on historical product branches. "
            "Read each relevant defect, use licensed sources, and check prior submissions first. "
            + reserve_text(key) + " "
            "Declare the job ID and files before editing. Keep proposed shared edits in your own handoff. "
            f"Start the PR title with [{key}]. Commit docs/reports/{key}/return.json even if stopped. "
            f"Read {URL}/blob/main/docs/reports/README.md and check existing returns before editing. "
            "If the plan or review head changes, report the delta before proceeding. "
            "Checkpoint after reproduction. Own repairs through verified merge with a delegated integrator. Never self-approve, delete branches or change owner records.\n\n"
            + (f"Open skills from the CONTROL checkout ({URL}/tree/main). Use the named skills in the brief. "
               f"Check {URL}/blob/main/{REFERENCES} for exact source blobs. "
               "Reproduce the baseline, reuse the smallest compatible implementation and test the actual product path. "
               "If a graph tool is missing, trace callers with git grep. For REA use only owned local artifacts. "
               "Return skill action, source revision and terms, reuse decision, changed paths, runnable comparison, "
               "actual versus expected values and a failing control in the PR. Leave unverified claims open.\n\n"
               if job.group > 1 else "")
            + current_brief(job.text, key, batch) + ("\n" + cycle.finish_instructions(key) if job.group < cycle.FIRST else ""))


def check_launch_branch(key, branch, row, claim):
    """Recheck after potentially slow status reads. Local previews cannot authorize a new claim."""
    require(branch.strip() == branch and branch and branch not in ("main", "refs/heads/main"),
            "Use a temporary task branch.")
    try:
        found = returns.pull_requests()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise ownership.StoreUnavailable("Cannot verify open PRs. Restore GitHub access and retry.") from exc
    matches = found.get(key, [])
    require(len(matches) <= 1, f"Reconcile competing PRs for {key} with the integrator before launch.")
    if matches:
        pr = matches[0]
        require(pr.identified and pr.branch, f"Cannot verify PR #{pr.number} identity. Inspect it before launch.")
        returns.check_source(key, pr.source, pr.target)
        require(branch == pr.branch,
                f"PR #{pr.number} for {key} is on branch {flow.plain(pr.branch)}. Resume it without a new PR.")
    elif row.get("submission"):
        recorded = row["submission"]["branch"]
        require(branch == recorded, f"Recover the recorded {key} submission on {flow.plain(recorded)} first.")
    require([(p.number, p.head) for p in matches] == [(p["number"], p["head"]) for p in row["prs"]],
            f"PRs changed during dispatch for {key}. Refresh with --resume {key} --live before retrying.")
    for task, pulls in found.items():
        if task != key and any((p.source or "").casefold() == returns.REPO.casefold() and p.branch == branch
                               for p in pulls):
            raise ValueError(f"This branch already has a PR for {task}. Keep assignments separate.")
    if claim:
        require(branch == claim["branch"], f"Your current claim for {key} uses {flow.plain(claim['branch'])}. "
                "Resume or transfer it before changing branches.")


def launch(args, jobs, record, products, manager, claimed):
    """Reserve one issued ID, then return its brief. Exactly one agent gets past the reservation."""
    key = args.launch
    batches = cycle.execution_batches(jobs)
    require(key in jobs or key in cycle.batch_ids(batches), f"Unknown assignment {key}")
    label, requested, rows = next_stage(jobs, products, live=True, claims=claimed, receipts=manager.receipts)
    mine = key in claimed and manager.held_here(key)
    if key in claimed and not mine:
        raise ownership.ClaimConflict(flow.owner_text(key, {"claim": claimed[key]}) + ". Not launched.")
    stage = str(context_packet(key, jobs, record, products=products)["set"])
    # A ready report can still fail CI or independent replay. Permit an explicit
    # repair on that same submission. The ledger excludes an active B atomically.
    existing = rows.get(key, {})
    repairing = label == stage + "B" and (existing.get("state") == "blocked" or
                 (int(stage) >= 14 and existing.get("state") == "ready" and len(existing["prs"]) == 1))
    require((mine and stage == label) or key in requested or repairing,
            f"{key} is not issued now. The active stage is {label}. "
            + (f"Its state is {rows[key]['state']}." if key in rows else "Run --next --live."))
    packet = context_packet(key, jobs, record, products=products)
    require(packet["product_sha"], f"{key} has no working revision yet")
    files, exclusive = claim_terms(key, jobs)
    # Final audit and returning owners can be outside the current worker matrix.
    row = rows.get(key)
    if row is None:
        row = flow.snapshot(ROOT, packet["set"], [key], packet["product_sha"], live=True,
                            receipts=manager.receipts, repo=CHECKOUT)[key]
    if int(stage.rstrip("B")) >= 14:
        require(int(stage.rstrip("B")) == max(products) + 1, "Already delivered. Do not launch again.")
        require(returns.git("rev-parse", "HEAD") == returns.git("rev-parse", "origin/main")
                and returns.git("rev-parse", "--is-shallow-repository") == "false"
                and not returns.git("replace", "-l") and not returns.git("status", "--porcelain"),
                "Use clean full-history current main for dispatch.")
        prior = manager.get(key)
        if row.get("archived") == 231:
            archive = "refs/tags/archive/2026-12-31/" + flow.RETIRED_231
            require(args.branch != flow.RETIRED_231 and
                    returns.git("ls-remote", "origin", archive, "refs/heads/" + flow.RETIRED_231)
                    == flow.TIP_231 + "\t" + archive, "Reconcile the retired #231 archive and branch")
            if prior and prior["branch"] == flow.RETIRED_231:
                require(key not in claimed and prior["pr_number"] == 231, "Reconcile live #231 ownership")
                prior = None
        require(not prior or prior["branch"] == args.branch, "Recover the previous claim branch or transfer it.")
        refs = returns.git("ls-remote", "--heads", "origin").splitlines()
        require([line.split()[0] for line in refs if line.endswith("refs/heads/main")] ==
                [returns.git("rev-parse", "HEAD")], "Main advanced. Fetch and refresh the control checkout.")
        names = {line.split()[1].removeprefix("refs/heads/") for line in refs}
        linked = {name for name in names if re.search(r"(?<![\w.])" + re.escape(key) + r"(?![\d.])", name)}
        require(linked <= {args.branch}, f"Resume the existing branch for {key}: {sorted(linked)}")
        require(args.branch not in names or prior or row["prs"] or row.get("submission") or linked,
                "Reconcile this existing branch with the integration lead")
    check_launch_branch(key, args.branch, row, claimed.get(key))
    held = manager.claim(key, session_id=mine or args.session_id, holder=args.holder, branch=args.branch,
                         base_sha=packet["product_sha"],
                         files=[*ownership.repository_scope(files, CHECKOUT), f"docs/reports/{key}"],
                         pr_number=row["prs"][0]["number"] if len(row["prs"]) == 1 else None,
                         exclusive_with=exclusive)
    session = held["session_id"]
    header = (f"Reserved {key} as session {session} on branch {held['branch']} for {', '.join(held['files'])}. "
              "The private credential stays on this machine.\n"
              f"Before it expires run python3 -B scripts/claims.py heartbeat {key} --session-id {session}\n"
              f"After the finished return is pushed run python3 -B scripts/claims.py release {key} --session-id {session}\n")
    if row["prs"] or row.get("reported"):
        header += flow.recovery(key, dict(row, state=row.get("reported", row["state"])))
    return header + prompt(key, jobs, record, products=products)


def git_ok(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True).returncode == 0


def verify_checkout():
    require(git_ok("rev-parse", "--verify", "origin/main"), "Fetch origin/main in the control checkout")
    require(git_ok("diff", "--quiet", "origin/main", "--", "agent_plans", "scripts/plan.py",
                   "scripts/set_cycle.py", "scripts/returns.py", "scripts/dispatch.py", "scripts/finish.py", "scripts/resume.sh",
                   "scripts/claims.py", "scripts/closeout.py",
                   ":(glob)docs/reports/*/return.json", "AGENTS.md", ":(glob)docs/reports/*B.001/handoff.json",
                   REFERENCES, ".agents/skills", ".claude/skills"),
            "Plan differs from origin/main. Fetch and use the current control checkout.")
    # A diff does not list untracked files, and dispatch reads a ready return here as published work.
    loose = subprocess.run(["git", "ls-files", "--others", "-z", "--", ":(glob)docs/reports/*/return.json"], cwd=ROOT,
                           capture_output=True, text=True)
    require(loose.returncode == 0 and not loose.stdout,
            f"Not on origin/main: {', '.join(loose.stdout.split(chr(0))[:-1])}. Keep the file, commit it on its task "
            "branch and dispatch from a clean control checkout.")


def record_decision(jobs, record, args):
    """Check a proposed update in memory. A failed last review cannot leave partial receipts."""
    active, product = current(jobs, record)
    remaining = available(jobs, record)
    batches = cycle.execution_batches(jobs)
    automatic = 1 < active < max(batches)
    combined = getattr(args, "combined_sha", None)
    combined_evidence = getattr(args, "combined_evidence", None)
    require(args.sha and args.evidence, "Supply --sha and --evidence")
    entry = dict(sha=args.sha, evidence=args.evidence)
    evidence(entry, "Owner decision")
    require(git_ok("cat-file", "-e", args.sha + "^{commit}"), "Fetch the reviewed revision first")
    trial = dict(record, accepted=record["accepted"].copy(), closed=record["closed"].copy())
    final_review = bool(args.accept and automatic and remaining == [args.accept])
    require(final_review or (combined is None and combined_evidence is None),
            "Combined inputs belong on the final implementation review only")
    if args.accept:
        require(args.accept in remaining, "Only a current, unaccepted job may be signed off")
        require(args.author and args.reviewer, "Identify --author and --reviewer")
        entry.update(author=args.author, reviewer=args.reviewer)
        trial["accepted"][args.accept] = entry
        if final_review:
            # A last job may itself be the tested integration commit. Parallel heads
            # normally need a distinct merge SHA and its own combined test report.
            require((combined is None) == (combined_evidence is None),
                    "Supply --combined-sha and --combined-evidence together")
            decision = dict(sha=combined if combined is not None else args.sha,
                            evidence=combined_evidence if combined_evidence is not None else args.evidence,
                            final_job=args.accept)
            evidence(decision, f"Set {active} combined review")
            sha = decision["sha"]
            require(sha != product and git_ok("merge-base", "--is-ancestor", product, sha),
                    "Fetch a new combined product descended from the previous approved revision")
            for key, job in jobs.items():
                if task_stage(job, batches) == active:
                    reviewed = trial["accepted"][key]["sha"]
                    require(git_ok("merge-base", "--is-ancestor", reviewed, sha),
                            f"Combined product must include {key} at {reviewed}. Fetch full history "
                            "and pass --combined-sha and --combined-evidence on the last review.")
            trial["closed"][str(active)] = decision
    else:
        require(not automatic, "Implementation sets close automatically on the last accepted job")
        require(args.close == str(active) and any(task_stage(j, batches) == active
                                                  for j in jobs.values()),
                "Only the active set can close")
        require(not remaining, "Every job in this set needs acceptance first")
        require(git_ok("merge-base", "--is-ancestor", product, args.sha),
                "Fetch history and verify the combined product descends from the accepted base")
        trial["closed"][str(active)] = entry
    current(jobs, trial)
    record.update(trial)


def main():
    if sys.argv[1:2] == ["--annual"]:
        if __package__:
            from . import annual
        else:
            import annual
        return annual.cli(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prompt", metavar="N.XXX")
    mode.add_argument("--context", metavar="N.XXX", help="Print the requested job scope and working revision as JSON")
    mode.add_argument("--next", action="store_true", help="Issue unfinished work or the integration review")
    mode.add_argument("--resume", metavar="ID", help="Continue one job, preserving existing checkpoints")
    mode.add_argument("--launch", metavar="ID", help="Reserve an issued or abandoned job, then print its brief")
    parser.add_argument("--holder", help="Agent identity for --launch")
    parser.add_argument("--branch", help="Task branch for --launch")
    parser.add_argument("--session-id", help="Repeat an interrupted --launch with the session it printed")
    parser.add_argument("--live", action="store_true", help="Include reports on open GitHub PRs")
    parser.add_argument("--bundle", type=Path, help="Write next prompts and status into an empty directory")
    mode.add_argument("--template", metavar="NB", help="Print an unsigned handoff skeleton")
    mode.add_argument("--set", metavar="N", help="Print every brief in one owner-selected execution batch")
    mode.add_argument("--all", action="store_true", help="Print remaining prompts in the first unsigned set")
    parser.add_argument("--base", metavar="SHA", help="Use a working handoff commit for this dispatch only")
    mode.add_argument("--check", action="store_true",
                      help="Validate data, the published index and execution handoffs")
    mode.add_argument("--check-plan", action="store_true",
                      help="Validate plan structure and generated artifacts without checking handoffs")
    mode.add_argument("--index", action="store_true", help="Refresh the GitHub index after a plan edit")
    mode.add_argument("--accept", metavar="N.XXX", help="Owner only. Record one independent review locally")
    mode.add_argument("--close", metavar="N", help="Owner only. Record a verified receiving product locally")
    parser.add_argument("--combined-sha", help="Tested integration commit for the last review")
    parser.add_argument("--combined-evidence", help="HTTPS report for that integrated product")
    for name in ("sha", "evidence", "author", "reviewer"):
        parser.add_argument("--" + name)
    args = parser.parse_args()
    require(not args.bundle or args.next, "--bundle requires --next")
    require(not args.live or args.next or args.resume or args.set, "--live requires --next, --set or --resume")
    require(not args.live or not args.base, "Live prompts always use the issued product")
    require(args.base is None or args.prompt is not None or args.context is not None
            or args.set is not None or args.all, "--base applies only to dispatch")
    require(args.launch or not (args.holder or args.branch or args.session_id),
            "--holder, --branch and --session-id require --launch")
    require(not args.launch or (args.holder and args.branch), "--launch requires --holder and --branch")
    require(args.accept or (args.combined_sha is None and args.combined_evidence is None),
            "Combined inputs require --accept")
    jobs, record = load()
    batches = cycle.execution_batches(jobs)
    batch_labels = cycle.batch_labels(batches)
    integration_ids = cycle.batch_ids(batches)
    index = PLAN / "README.md"
    if args.accept is not None or args.close is not None:
        record_decision(jobs, record, args)
        (PLAN / "record.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    rendered = render(jobs, record)
    if args.index or args.accept is not None or args.close is not None:
        index.write_text(rendered, encoding="utf-8")
    require(index.read_text(encoding="utf-8") == rendered, "Stale index. Run scripts/plan.py --index")
    batches = cycle.execution_batches(jobs)
    cycle.sync(PLAN, jobs, batches, args.index)
    if args.check_plan:
        print(f"Verified plan structure and generated artifacts for {len(jobs)} assignments")
        return
    if args.check:
        handoffs(jobs)
        if any((ROOT / returns.path(f"{n}B.001")).exists() for n in batches if n > cycle.FIRST):
            working_products(jobs, published=False)
        worker_batches = cycle.FIRST + len(batches) - 1
        integration_batches = len(batches)
        print(f"Verified {len(jobs)} worker assignments across {worker_batches} worker batches and "
              f"{integration_batches} integration handoffs ({worker_batches + integration_batches} total sets)")
        return
    if args.template:
        require(args.template in batch_labels, "Choose an execution-batch handoff listed in the plan")
        print(json.dumps(cycle.template(batch_labels[args.template], jobs, batches), indent=2))
        return
    active, base = current(jobs, record)
    keys = available(jobs, record)
    if args.next or args.resume or args.launch or args.context or args.prompt or args.all or args.set:
        verify_checkout()
        products = working_products(jobs)
        if max(products) >= 14 and not (args.next or args.launch or (args.set and args.live)):
            confirm_previous(products, batches)
        if args.context:
            packet = context_packet(args.context, jobs, record, args.base, products=products)
            print(json.dumps(packet, indent=2, ensure_ascii=False))
            return
        manager, claimed = active_claims()
        if args.launch:
            print(launch(args, jobs, record, products, manager, claimed))
            return
        rows = {}
        warning = ownership.notice(manager.store) if manager.store.inactive else ""
        if args.next or (args.set and args.live):
            try:
                label, requested, rows = next_stage(jobs, products, live=args.live, claims=claimed,
                                                    receipts=manager.receipts)
            except PendingCleanup as exc:
                if not args.bundle:
                    raise
                # The dispatch workflow is itself a check on the receiving push.
                # Publish only a hold notice while CI or cleanup is incomplete.
                print(flow.plain(exc))
                flow.export(args.bundle, f"{max(products)}B", [], {}, None, [], flow.plain(exc))
                return
            if args.set:
                require(args.set == label, f"Set {args.set} withheld. Active stage is {label}. Resume it only.")
            if label == "57B" and 57 in products:
                print("57B integrated. Stop for outstanding qualification and owner decisions before 68.")
                if args.bundle:
                    flow.export(args.bundle, "57B", [], {}, products[57], [], "Owner signoff required")
                return
            if label is None:
                print(f"End of plan at Set {max(batches)}B. Refer to the release owner's decision.")
                if args.bundle:
                    flow.export(args.bundle, None, [], {}, products[max(products)], [])
                return
        elif args.resume:
            packet = context_packet(args.resume, jobs, record, products=products)
            if not packet["product_sha"]:
                print(f"{args.resume} is later in the sequence. Complete this active work first:")
                label, requested, rows = next_stage(jobs, products, live=args.live, claims=claimed,
                                                receipts=manager.receipts)
            else:
                requested = [args.resume]
                rows = flow.snapshot(ROOT, packet["set"], requested, packet["product_sha"], live=args.live,
                                     receipts=manager.receipts, repo=CHECKOUT)
        elif args.set:
            if args.set in batch_labels:
                requested = [args.set + ".001"]
            else:
                require(re.fullmatch("[1-9][0-9]*", args.set), "Use a listed set number or integration set")
                requested = set_keys(int(args.set), jobs)
        else:
            requested = keys if args.all else [args.prompt]
        if not requested and any(row["state"] == "claimed" for row in rows.values()):
            print(flow.waiting(label, rows))
            if args.bundle:
                flow.export(args.bundle, label, [], rows, products[max(products)], [], warning)
            return
        require(requested, "No pending reviews in the default set. Use --set N to select a set.")
        prompts = []
        for key in requested:
            mine = manager.held_here(key) if key in claimed else None
            if key in claimed and not mine:
                text = flow.owner_text(key, {"claim": claimed[key]})
                require(args.set or args.all, f"{text}. Do not start it. Ask that owner for claims.py transfer, "
                                              "or wait until the claim is released or expires.")
                prompts.append(f"{text}. Not issued.")
                continue
            path = ROOT / returns.path(key)
            if (path.is_file() and returns.validate(returns.parse(path.read_bytes()), key)["status"] == "ready"
                    and not (key == "21.001" and returns.git("hash-object", str(path)) == returns.CATALOGUE)):
                prompts.append(f"{key} · Published return on main. Verify the original merge with finish.py NUMBER. "
                               "Do not repeat implementation or create a new worker PR. Use a linked ops PR for a "
                               "regression or remaining release evidence.")
                continue
            if key in rows and rows[key]["state"] == "ready" and not returns.batch_gate(key):
                stage = int(str(context_packet(key, jobs, record, products=products)["set"]).rstrip("B"))
                instructions = delivery_instructions(key, stage) if stage >= 14 else cycle.finish_instructions(key)
                prompts.append(flow.recovery(key, rows[key]) + instructions)
                continue
            header = flow.recovery(key, rows[key]) if key in rows else ""
            if mine:
                header = f"This machine holds {key} as session {mine}. Keep it alive with claims.py heartbeat.\n" + header
            if key.endswith("B.001") and (args.next or args.live):
                header += "Reconcile the following submissions before integration. Recheck every claim.\n"
                header += "".join(flow.recovery(k, row) for k, row in rows.items() if k != key)
            if warning:
                header = f"PREVIEW ONLY. {warning}\n" + header
            prompts.append(header + prompt(key, jobs, record, args.base, products=products))
        if args.bundle:
            source = products[max(products)]
            flow.export(args.bundle, label, requested, rows, source, prompts, warning)
            print(flow.summary(label, requested, rows, source, warning))
        else:
            skipped = [flow.owner_text(key, row) + ". Not issued." for key, row in rows.items()
                       if row["state"] == "claimed" and key not in requested]
            print("\n\n-----\n\n".join([*prompts, *skipped]))
        return
    print("Use --next --live for active work, --resume ID for an existing branch. Owner reviews follow separately.")
    if active > max(cycle.execution_batches(jobs)):
        print("All sets signed off.")
    else:
        print(f"Next review · Set {active} · {len(keys)} remaining · approved product {base}")
        print("\n".join(f"{k}  {jobs[k].title}" for k in keys) or "Awaiting owner close decision.")


def render(jobs, record):
    active, base = current(jobs, record)
    groups = defaultdict(list)
    for job in jobs.values():
        groups[job.group].append(job)
    batches = cycle.execution_batches(jobs)
    remaining = available(jobs, record)
    worker_batches = cycle.FIRST + len(batches) - 1
    integration_batches = len(batches)
    total = worker_batches + integration_batches
    review = (f"Set {active} · {len(remaining)} pending review{'s' if len(remaining) != 1 else ''}" if remaining else
              f"Set {active} awaits owner signoff"
              if active <= max(batches) else "All sets signed off")
    summary = f"""# SZM Forge · One execution plan

[**2027 control center**](annual/guide.md) · [52-week calendar](annual/calendar.md) · [Engineering cases](../docs/engineering/annual/DEMOS.md) · Annual cards are previews. Run `python3 -B scripts/plan.py --annual operate` to locate the current recovery set and `python3 -B scripts/plan.py --annual verify` to check the library.

**Legacy sequence · {total} sets · {len(jobs) + integration_batches} assignments · Up to {cycle.MAX_PARALLEL} parallel workers · One dependency-safe batch at a time**

**Start or resume work.** The [live dispatcher]({URL}/actions/workflows/forge-dispatch.yml) prepares one prompt per active assignment. Current main also works directly. For an existing Arena tab, replace `11.001` with its ID and give the following instruction to the agent.

> Preserve this branch and all local changes. Run `git fetch --no-tags origin main && git show FETCH_HEAD:scripts/resume.sh | bash -s -- 11.001`. Read the returned brief and execute it here. Continue the existing checkpoint, do every available check, update the same PR and return the evidence.

**Set 11 is issued for development.** All workers use `{flow.SOURCE}`. The matching packaged application was built from `{flow.ARCHIVE}`. Use the [per-worker recovery map](../docs/engineering/reviews/SET_11.md) and the [package and laptop evidence](../docs/reports/10B.001/progress.md). Finish outstanding 10B checks within 11 and 11B. Earlier stop messages about the missing review file are obsolete.

**Start here** · [Reports and recovery](../docs/reports/README.md) · [Research and decisions](../docs/engineering/PROJECT_MEMORY.md) · [Set 10 returns and blockers](../docs/engineering/reviews/SET_10.md) · [All sets](#dependency-safe-execution-batches) · [Final checks and builds](#final-checks-and-builds)

**Oldest outstanding owner review** · {review}

[Engineering review through Set 7 and Set 8 checks](../docs/engineering/reviews/SET_7.md) · [Repair owners](../docs/engineering/DEFECTS.md#f23--mixed-unit-example-loses-its-coordinate-frame) · [Asset contract](#asset-contract) · [Study contract](#study-contract)

The review above identifies the oldest missing receipt. Use `--next` for current work. Preserve completed work.

**One link to share** · [Current plan on main]({URL}/tree/main/agent_plans) · [Demonstrations](#what-to-demonstrate) · [Skills](../.agents/skills/szm-feature-reconstruction/SKILL.md) · [Code and licenses](../docs/engineering/REUSE.md) · [How to work](#how-to-work) · [Owner decisions](#owner-decisions) · [Defects](../docs/engineering/DEFECTS.md) · [Acceptance criteria](../docs/engineering/QUALIFICATION.md)

Assignment IDs remain stable as historical task references. Use the generated execution batch number for dispatch. The ID prefix identifies the original source group. The scheduler puts only tasks whose prerequisites are already complete into a batch, caps each batch at {cycle.MAX_PARALLEL}, and advances after the reviewed integration reaches main.

The [Set 1 review](../docs/engineering/reviews/SET_1.md) links all 24 returns, proposed patches and unresolved findings. The starting record preserves {len(record['baseline'])} accepted outcomes from the original 150. This sequence contains the other 136 original jobs, 24 diagnostic jobs and {len(ADDITIONS)} added jobs. The diagnostics do not count as shipped features. The original 75 days are a target.

"""
    summary += """## Get prompts for any set

**One command from any existing Forge worktree** uses current main for the plan while keeping unfinished files intact. Replace `next` with a job ID to resume that tab, `11` for every worker in that batch or `11B` for its integrator.

```sh
git fetch --no-tags origin main && git show FETCH_HEAD:scripts/resume.sh | bash -s -- next
```

From clean current main, `python3 -B scripts/plan.py --next --live` reads open PRs and local returns. `--next` alone is offline. Use `--resume 11.001` for one job, `--context 11.001` for the exact source and `--set 11` to inspect the full batch of 24. `--next --live --bundle EMPTY_DIRECTORY` exports the current prompts and status matrix. Refresh before acting on older packets.

**Assign once.** The same agent owns the result until its merge on main is verified. Follow [the finish procedure](../docs/reports/README.md#finish-on-main) on every current and future assignment. Preserve published IDs. A new packet updates instructions on an existing PR.

1. **Work.** One writer per ID on the same issued revision. Resume existing branches. Read the task’s tests, sources, skill actions and dependencies. Use the overlap matrix in the B card for shared files. Each PR starts with `[ID]` and carries [its return](../docs/reports/README.md#record-your-work). Continue unaffected checks when hardware or a provider is unavailable.
2. **Review.** Once all workers submit ready or blocked reports, the dispatcher routes to one B integrator. The same owner fixes failures on the existing PR. The lead takes over if that agent stops. Use `--set NB` with the actual batch number if an agent stops without a report. Inspect the exact PRs and branches, recover missing work, test the combined result and obtain independent review. Instructions and negative controls are in the B card itself.
3. **Continue.** Keep the reviewed worker reports and the integrator’s regular ready return in the integration PR. Its tested commit must be in main’s history. The next batch uses that revision automatically after merge. There is no separate file to create for development dispatch. Preserve the tested commit when merging.
4. **Qualify.** Collect measured evidence in parallel. A working revision never grants owner acceptance. The strict signed evidence chain, device trials, two clean builds and final release decision remain separate. Retain unresolved checks in the report and refuse unsupported claims.

"""
    final = [cycle.batch_for_task(key, batches) for key in ("65.001", "66.001", "67.001")]
    summary += f"""## Final checks and builds

Source assignments **65.001**, **66.001** and **67.001** remain ordered, dedicated end-of-roadmap gates: independent regression; reproducible build and rollback; then frozen-artifact and release-owner review. Their execution batches are **{final[0]}**, **{final[1]}** and **{final[2]}**. No release or publication is automatic.

"""
    summary += """## Set 10 evidence to retain

| IDs | Deliverable on the combined build |
|---|---|
| [10.001](sets/10/10.001.md) and [10.002](sets/10/10.002.md) | Sole shared CAD route and packaging writers. Keep drawings, patterns, schema and CI intact. |
| 10.003–10.009 | Correct units, assistant mass, real mates, bounds, service inspector, thread section and recovery in one editor. |
| 10.010–10.014 | Connected starter, exact STEP round-trip, dependency rules, contact and BOM checks. |
| 10.015–10.022 | Eight independent provider, preview and permission components using the asset contract below. |
| 10.023–10.024 | Package identity and measured offline performance. |

**Integrator after all returns** · Retain the frozen base, compare every change to its declared parent and incorporate each fix once. Work through shared hooks in dependency order. Port helpers before registrations, then wire the store and UI, then run the tests. Keep the newest schema and retain both sides’ regression cases. Rebuild the delivered artifact from that merged SHA. Repeat the strict starter, real service, mesh fallback, package identity, offline budget, rollback and provider tests. Record each failed check and first affected ID. Hold the handoff for a broken mandatory path. Record a provider access block separately from an offline adapter result. Only the next set can consume the combined handoff.

## Asset contract

All asset workers use the current project authority. A normalized record contains provider, package ID, revision, asset path, SHA-256, dependency paths and hashes, attribution and per-use decisions. Store the source length unit, up axis, handedness, local-to-parent transform, occurrence path and prototype separately. Normalize translation and geometry to metres exactly once at the scene boundary. Display entered engineering units. Preserve native geometry for re-export.

Use the same exchange shape for independent adapter tests. Reuse existing equivalent fields via a mapper. Keep this exchange format outside the persistent project schema.

```json
{
  "provider": "owned", "package_id": "box", "revision": "r1",
  "path": "part.usda", "sha256": "REPLACE_WITH_64_LOWERCASE_HEX",
  "dependencies": [], "source": {"metres_per_unit": 0.001, "up": "Z", "hand": "right"},
  "occurrences": [{"path": "/box", "prototype": "p1", "parent": null,
    "translation_m": [0.1, 0, 0], "rotation_xyzw": [0, 0, 0, 1], "scale": [1, 1, 1]}],
  "properties": {}, "rights": {"view": "allowed", "redistribute": "unknown"},
  "eligible": {"preview": true, "collision": false, "dynamics": false, "manufacture": false},
  "diagnostics": []
}
```

The hash placeholder is deliberately invalid. Hash the actual fixture bytes before use. Reject conflicting IDs and missing units. Each dependency has its own path, digest and permission record. Use `allowed`, `denied` or `unknown` per action. Unknown actions cannot proceed. Quaternions are unit length with scalar last. Preserve non-rigid transforms or reject them explicitly.

Use separate fields for display mesh, collider, engineering solid, joint, mass in kg, center of mass in m and inertia in kg·m² with frame and origin. Every field needs a source and status. Missing properties remain unknown. Adapter inputs are read-only local files or manifest bytes with a bounded approved resolver. Return a record, diagnostics and capability flags for preview, collision, dynamics, manufacture and redistribution. Resolve nested terms before transferring payloads. Use [pinned sources](../docs/engineering/REUSE.md#asset-discovery-and-physical-models). Register the adapters together in 11.002, then demonstrate insertion in 12.004 and a real supplier pilot in 14.003.

## Study contract

Each study consumes the project and occurrence revisions, input hashes, units, coordinate frame, assumptions, stated validity domain, numerical method and immutable measurement references. The output names the actual solver and version, numeric result, tolerance and its rationale, residuals, uncertainty, evidence type and unavailable states. Expose the result in the normal study, inspection or assistant workflow. Save and reopen the same evidence. A changed input invalidates dependent results.

Use one integration path per batch. Expose validated Python studies through the existing solver and evidence registry and add their UI commands to the active workspace. The owner of a shared file handles that file. When a file is outside every brief, the release integrator owns registration after the parallel returns. Each proposed hook must identify its tested caller, input and result types, an example request and expected result, plus a minimal patch against the common base. Require a combined replay from the actual menu or assistant tool. Do not accept unused adapters.

Keep analytical verification, comparison with another implementation, synthetic data and physical validation distinct. Freeze measured validation cases and thresholds before fitting. Split by physical machine and time. Report rejected examples, failures and denominator. No data means the corresponding physical claim stays unverified. Use local CPU checks first. Optional model adaptation remains in 48.004 with its consent, data rights and budget conditions. A model must beat the deterministic baseline on sealed cases to justify promotion.

"""
    if remaining:
        summary += "## Pending in the review record\n\n"
        for key in remaining:
            job = jobs[key]
            summary += f"- [{key} · {job.title}]({job.path}) · {job.owner}\n"
        summary += "\n"
        summary += f"""## Replay a pending review

This example is for review only. Keep the current execution set separate. For new work use the selected set with its handoff SHA above.

```text
Work only on SZM Forge {remaining[0]}. Use the current main branch of {URL} for agent_plans/README.md and scripts/plan.py. Run git fetch origin main, then run python3 -B scripts/plan.py --prompt {remaining[0]} from a clean control checkout. Fetch the working revision in the brief and verify it in an isolated worktree. Check each input and preserve prior work. If the command refuses, report the reason and stop. Preserve other agents' changes. Read and apply the linked skills from main. Show the upstream code you used, the actual Forge change, a comparison with the baseline and the exact tested revision. Do not begin another set.
```

"""
    summary += """## What to demonstrate

Each row describes a future acceptance test. See the signed evidence for what works today.

| Historical source-set milestone (not the execution-batch number) | Show the owner |
|---|---|
| 2 | A mixed-unit selection with measured export widths, plus verified exact and mesh mass properties on the combined product. |
| 3–4 | [Open an example](sets/3/3.002.md), [measure a part](sets/3/3.003.md), then [ask about its mass](sets/4/4.002.md) with no model installed. |
| 5–7 | [Compare gear speeds](sets/5/5.003.md), [inspect a thread section](sets/6/6.003.md) and [replay the whole starter workflow](sets/7/7.003.md). |
| 10–14 | Open the recovered starter and insert a permission-checked scene item. Verify the real NVIDIA result separately from an offline fixture. |
| 11, 15, 28 | Reopen a drilled assembly from the installer, measure an actual thread profile, then edit and drive a constrained gearbox. |
| 30–42 | Trace an alloy state, water properties, material loss and stress cycles to a part. Inspect uncertainty and a held-out life evaluation. |
| 43, 56 | Reproduce structural, electrical, thermal and flow results. Take a requirement through an approved AI edit, solve, evidence citation and undo. |
| 45–56 | Compare stage positioning and optical response, a civil ventilation branch and instrument cooling. Inspect a manufactured deviation, service history and an AI-proposed alternative. |
| 58–60 | [Lay out four corners](sets/58/58.006.md), [check wheel reactions](sets/59/59.005.md) and [compare two chassis configurations](sets/60/60.003.md). |
| 60–62 | Replay the vehicle duty cycle and the machine history after reinstall. Challenge the assistant with missing evidence and unseen serials. |
| 62–67 | Repeat on the packaged candidate, review every defect and publish only independently demonstrated claims after owner signoff. |

"""
    summary += "## Historical assignments before the batched schedule\n\n"
    for n, items in groups.items():
        if n >= cycle.FIRST:
            continue
        status = "Closed · replay only" if n < active else "Historical assignment"
        summary += f"### Historical Set {n} · {status}\n\n"
        summary += "| Job | Assignment | Owner | State |\n| --- | --- | --- | --- |\n"
        for j in items:
            decision = record["accepted"].get(j.key)
            state = f"[Reviewed]({decision['evidence']})" if decision else "Available"
            if j.key in cycle.LOCAL and not decision:
                state = cycle.location(j.key)
            summary += f"| [{j.key}]({j.path}) | {j.title} | {j.owner} | {state} |\n"
        summary += "\n"
    summary += "## Dependency-safe execution batches\n\n"
    summary += f"The scheduler produces **{len(batches)} worker batches** from Set {cycle.FIRST} onward, with no more than {cycle.MAX_PARALLEL} workers per batch. Dependencies must be complete before a task is eligible; workers use isolated worktrees, and any same-batch scope overlaps are enumerated in the integration handoff for deliberate reconciliation. Source assignment IDs stay unchanged.\n\n"
    for n, keys in batches.items():
        status = "Completed or active review" if n < active else "Available by explicit selection"
        summary += f"### Execution batch {n} · {status}\n\n"
        summary += "| Assignment | Original source set | Owner | State |\n| --- | ---: | --- | --- |\n"
        for key in keys:
            job = jobs[key]
            decision = record["accepted"].get(key)
            location = cycle.location(key)
            state = f"[Reviewed]({decision['evidence']})" if decision else location if location != "Repository agent" else "Pending"
            summary += f"| [{key}]({job.path}) · {job.title} | {job.group} | {job.owner} | {state} |\n"
        card_key = f"{n}B.001"
        summary += f"| [{card_key}]({cycle.card_path(n)}) · {cycle.title(n, jobs, batches)} | — | Integration lead | One combined handoff |\n\n"
    return summary + f"""## How to work

1. Use a fresh checkout of `origin/main` for this plan. Run `git fetch origin main`, then `python3 -B scripts/plan.py`. Use `--set N` for your selected set, `--prompt N.XXX` for one job or `--all` for pending jobs in the first unsigned set. Explicit selection does not change the review record. A historical checkout, branch description or ZIP cannot authorize work.
2. The latest approved product is `{base}`. Use a separate worktree for product checks. For the original Linux base fetch `refs/pull/48/head`. For the reviewed Set 2 build fetch `refs/pull/49/head`. Always compare the full SHA before checkout. Check the current brief for any additional review head. Do not treat the default branch's product files as the verified Linux build.
3. Record the ID, owner, base SHA, output paths and reviewer before dispatch. One agent owns each ID and reserves it with `--launch` before editing. A ready return needs that reservation. Within the same set, only read shared inputs. Never depend on a peer's unreviewed output. Use only assigned paths. Overlaps in the batch card are proposal-only. Only the integrator applies shared edits. For Sets 2 onward use `docs/reports/N.XXX/` for review evidence or proposed diffs outside the product scope. Declare this specific directory as an additional `--scope` only when writing evidence. Keep test fixtures beside the approved tests and include the exact fixture path in the agreed scope. The historical Set 1 receipts remain unchanged. An integrator combines them after all returns.
4. In Set 1 each agent returns an isolated evidence package or proposed fix. The architecture and viewport owners keep their existing work. A reproduced defect can satisfy a diagnostic brief. It remains a product defect until its repair is independently verified. For later sets, reuse the existing submission where one exists. Do not rebuild accepted work.
5. For every job after Set 1 apply [szm-feature-reconstruction](../.agents/skills/szm-feature-reconstruction/SKILL.md) and the specialist skill linked in the brief. Read the [reviewed implementation files](../docs/engineering/REUSE.md) from main. Trace the running code, reproduce one failure or missing behavior and reuse an existing implementation where compatible. For an owned packaged artifact use the linked Reverse Engineer Anything procedure. For geometry use kernel or mesh readers.
6. In the same PR include the actual skill action, upstream file and revision, licensing decision, changed Forge path and a runnable baseline versus result comparison. A second agent should replay the negative case and check that saved state and measurements survive reopening. No research-only completion for an implementation job. When a tool is missing, use the documented local fallback and mark any outstanding qualification.
7. Follow [AGENTS.md](../AGENTS.md), [architecture](../docs/engineering/ARCHITECTURE_CONTRACT.md), [validation](../docs/engineering/VALIDATION_FRAMEWORK.md), [source reuse](../docs/engineering/SOURCES.md) and [compute limits](../docs/engineering/RESOURCE_BUDGET.md). Check the actual entry point, unit conventions, provenance and licensing. Return the smallest reproducible fixture, commands and exit codes, measured versus expected results, one failure case, proof of persistence when relevant, and unsupported cases. Checkpoint after the first reproduction.
8. A separate reviewer checks the returned revision. Resolve conflicts, run combined tests, and retain a single source of truth on integration. Do not restore legacy instructions, schedules or generators when incorporating older branches. The approved scope covers tested Linux software. Physical reference data, engineering signoff, AR and VR trials require their own evidence.

## Owner decisions

The release owner records each independent review from an isolated branch of current main. Fetch the full history of the reviewed commits. Use the ID, author, reviewer, full commit SHA and HTTPS evidence link for each passing job. Return failures to the same owner and ID. Record acceptance in order. A PR, a report or a successful isolated CI run alone cannot establish acceptance.

```sh
python3 -B scripts/plan.py --accept N.XXX --sha REVIEWED_SHA --author BUILDER --reviewer REVIEWER --evidence HTTPS_REVIEW_URL
```

**The last acceptance in execution batches 2–{max(batches)-1} records the combined tests and updates the approved product in the review ledger.** Either job in Set 2 may finish first. If the final reviewed commit already includes every accepted change and the approved base, use the same command with its combined test report. For separate branches, use this form for the last job after testing the merge.

```sh
python3 -B scripts/plan.py --accept N.XXX --sha REVIEWED_SHA --author BUILDER --reviewer REVIEWER --evidence HTTPS_REVIEW_URL --combined-sha TESTED_MERGE_SHA --combined-evidence HTTPS_COMBINED_TEST_URL
python3 -B scripts/plan.py --check
```

The dispatcher verifies ancestry against every reviewed commit and the previous product. For squashed changes, review the actual receiving commits. The reviewer must verify the evidence and combined behavior. A missing input or a rejected review leaves the last job open. Publish the [record](record.json) and this index together through the normal review process. The default review advances without a second close command. The dispatcher selects working revisions from the merged integration returns. All prompts remain available throughout. No application merge, agent launch or release happens automatically.

The diagnostic Set 1 retained its product revision. Batch {max(batches)} still requires the release owner's separate `--close {max(batches)} --sha FINAL_PRODUCT_SHA --evidence HTTPS_DECISION_URL` after final review. Only the release owner can authorize publication.

## Completed before Set 1

These outcomes are already accepted within their documented scope. They are inputs, never assignments. Historical numbers and commit links in the evidence record are for traceability only.

""" + "".join(f"- {entry['title']}\n" for entry in record["baseline"].values())


if __name__ == "__main__":
    try:
        main()
    except ownership.ClaimError as error:
        print(f"Plan withheld. {error}", file=sys.stderr)
        sys.exit(error.exit_code)
    except (ValueError, KeyError, OSError, IndexError, TypeError, AttributeError) as error:
        print(f"Plan withheld. {error}", file=sys.stderr)
        sys.exit(2)
