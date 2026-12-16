#!/usr/bin/env python3
"""Issue work from exactly one SZM Forge set. Only the release owner records reviewed decisions."""
import argparse
from collections import defaultdict
from dataclasses import dataclass
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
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


# Keep the historical 150 outcomes and P01–P24 traceable separately.
ADDITIONS = {"EXAMPLE", "INSPECT", "ANSWER", "COMPARE", "SECTION", "WALKTHROUGH",
             "VEHICLE", "REACTIONS", "STUDY"}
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


def check_reuse(job, sources):
    """Validate the issuing instructions, independently of the product checkout."""
    key = job.key
    block = re.findall(r"^## Reuse and proof\n(.*?)^## Implementation$", job.text, re.S | re.M)
    require(len(block) == 1, f"{key} needs one reuse and proof section")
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
                            and (PLAN / job.path).parent.joinpath(link).is_file(), f"{key} missing skill {link}")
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
    total = max(job.group for job in jobs.values())
    active = len(closed) + 1
    require(set(closed) == {str(i) for i in range(1, active)} and active <= total + 1,
            "Set decisions must be consecutive")
    for k, item in closed.items():
        evidence(item, f"Set {k}")
        if 1 < int(k) < total:
            final = item.get("final_job")
            require(final in accepted and final in jobs and jobs[final].group == int(k),
                    f"Set {k} needs the receipt that completed it")
    for k, item in accepted.items():
        require(k in jobs and jobs[k].group <= active, f"Premature or unknown acceptance {k}")
        evidence(item, k)
        author, reviewer = item["author"].strip(), item["reviewer"].strip()
        require(author and reviewer and author.casefold() != reviewer.casefold(),
                f"{k} requires independent review")
    for k, job in jobs.items():
        require(job.group >= active or k in accepted, f"Cannot skip {k} when closing its set")
    if 1 < active < total:
        require(any(job.group == active and k not in accepted for k, job in jobs.items()),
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
            require(rel in {"README.md", "record.json"} or (rel.startswith("sets/") and rel.endswith(".md")),
                    f"Unexpected file beside the single plan: {rel}")
    jobs = read_jobs()
    record = json.loads((PLAN / "record.json").read_text(encoding="utf-8"), object_pairs_hook=unique)
    check_jobs(jobs, record["baseline"])
    current(jobs, record)
    return jobs, record


def available(jobs, record):
    active, _ = current(jobs, record)
    return [k for k, job in jobs.items() if job.group == active and k not in record["accepted"]]


def context_packet(key, jobs, record):
    """Compact routing data from the same validated plan, never a second planner."""
    active, product = current(jobs, record)
    require(key in jobs, "Choose a dotted ID listed in the single plan, for example 1.001")
    require(jobs[key].group == active, f"{key} locked. Only set {active} can run.")
    require(key not in record["accepted"], f"{key} is already accepted")
    job = jobs[key]
    return {
        "task": key, "set": active, "title": job.title, "owner": job.owner,
        "product_sha": product, "brief": "agent_plans/" + job.path,
        "scope": list(job.scope), "inputs": list(job.inputs),
        "rules": "AGENTS.md",
        "next": f"python3 -B scripts/plan.py --prompt {key}",
        "note": "Routing only. Read the full issued brief before editing. Use the exact product in an isolated worktree; no later-set dispatch."
    }


def prompt(key, jobs, record):
    active, product = current(jobs, record)
    require(key in jobs, "Choose a dotted ID listed in the single plan, for example 1.001")
    require(jobs[key].group == active, f"{key} locked. Only set {active} can run.")
    require(key not in record["accepted"], f"{key} is already accepted")
    job = jobs[key]
    return (f"Work only on SZM Forge {key} in set {active}. No other set may run concurrently.\n"
            f"Read {URL}/blob/main/agent_plans/README.md and {URL}/blob/main/AGENTS.md first.\n"
            f"Your brief is {URL}/blob/main/agent_plans/{job.path}\n"
            f"Verify product commit {product} in an isolated worktree. "
            "Keep the current main checkout for plan commands. "
            "Ignore retired assignment instructions present on historical product branches. "
            "Read each relevant defect, use licensed sources, and check prior submissions first. "
            "Declare the job ID and files before editing. Keep proposed shared edits in your own handoff. "
            "If the plan or review head changes, report the delta before proceeding. "
            "Checkpoint after reproduction. Never self-approve, merge, delete branches or change owner records.\n\n"
            + (f"Open skills from the CONTROL checkout ({URL}/tree/main). Use the named skills in the brief. "
               f"Check {URL}/blob/main/{REFERENCES} for exact source blobs. "
               "Reproduce the baseline, reuse the smallest compatible implementation and test the actual product path. "
               "If a graph tool is missing, trace callers with git grep. For REA use only owned local artifacts. "
               "Return skill action, source revision and terms, reuse decision, changed paths, runnable comparison, "
               "actual versus expected values and a failing control in the PR. Leave unverified claims open.\n\n"
               if job.group > 1 else "")
            + job.text)


def git_ok(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True).returncode == 0


def verify_checkout():
    require(git_ok("rev-parse", "--verify", "origin/main"), "Fetch origin/main in the control checkout")
    require(git_ok("diff", "--quiet", "origin/main", "--", "agent_plans", "scripts/plan.py",
                   REFERENCES, ".agents/skills", ".claude/skills"),
            "Plan differs from origin/main. Fetch and use the current control checkout.")


def record_decision(jobs, record, args):
    """Check a proposed update in memory. A failed last review cannot leave partial receipts."""
    active, product = current(jobs, record)
    remaining = available(jobs, record)
    automatic = 1 < active < max(job.group for job in jobs.values())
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
                if job.group == active:
                    reviewed = trial["accepted"][key]["sha"]
                    require(git_ok("merge-base", "--is-ancestor", reviewed, sha),
                            f"Combined product must include {key} at {reviewed}. Fetch full history "
                            "and pass --combined-sha and --combined-evidence on the last review.")
            trial["closed"][str(active)] = decision
    else:
        require(not automatic, "Implementation sets close automatically on the last accepted job")
        require(args.close == str(active) and any(j.group == active for j in jobs.values()),
                "Only the active set can close")
        require(not remaining, "Every job in this set needs acceptance first")
        require(git_ok("merge-base", "--is-ancestor", product, args.sha),
                "Fetch history and verify the combined product descends from the accepted base")
        trial["closed"][str(active)] = entry
    current(jobs, trial)
    record.update(trial)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prompt", metavar="N.XXX")
    mode.add_argument("--context", metavar="N.XXX", help="Print only the validated current task routing packet as JSON")
    mode.add_argument("--all", action="store_true", help="Print only remaining prompts in the open set")
    mode.add_argument("--check", action="store_true", help="Validate data and the published index")
    mode.add_argument("--index", action="store_true", help="Refresh the GitHub index after a plan edit")
    mode.add_argument("--accept", metavar="N.XXX", help="Owner only. Record one independent review locally")
    mode.add_argument("--close", metavar="N", help="Owner only. Record a verified receiving product locally")
    parser.add_argument("--combined-sha", help="Tested integration commit for the last review")
    parser.add_argument("--combined-evidence", help="HTTPS report for that integrated product")
    for name in ("sha", "evidence", "author", "reviewer"):
        parser.add_argument("--" + name)
    args = parser.parse_args()
    require(args.accept or (args.combined_sha is None and args.combined_evidence is None),
            "Combined inputs require --accept")
    jobs, record = load()
    index = PLAN / "README.md"
    if args.accept is not None or args.close is not None:
        record_decision(jobs, record, args)
        (PLAN / "record.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    rendered = render(jobs, record)
    if args.index or args.accept is not None or args.close is not None:
        index.write_text(rendered, encoding="utf-8")
    require(index.read_text(encoding="utf-8") == rendered, "Stale index. Run scripts/plan.py --index")
    if args.check:
        print(f"Verified {len(jobs)} jobs in {max(j.group for j in jobs.values())} sequential sets")
        return
    active, base = current(jobs, record)
    keys = available(jobs, record)
    if args.context is not None:
        packet = context_packet(args.context, jobs, record)
        verify_checkout()
        if active > 1:
            require(git_ok("cat-file", "-e", base + "^{commit}"),
                    f"Fetch the approved product with git fetch origin {base}, then retry")
        print(json.dumps(packet, indent=2, ensure_ascii=False))
        return
    if args.prompt is not None or args.all:
        requested = keys if args.all else [args.prompt]
        require(requested, "No open jobs. Check set review or final signoff.")
        packets = [prompt(k, jobs, record) for k in requested]
        verify_checkout()
        if active > 1:
            require(git_ok("cat-file", "-e", base + "^{commit}"),
                    f"Fetch the approved product with git fetch origin {base}, then retry")
        print("\n\n-----\n\n".join(packets))
        return
    if active > max(j.group for j in jobs.values()):
        print("All sets signed off.")
    else:
        print(f"Set {active} · {len(keys)} remaining · product {base}")
        print("\n".join(f"{k}  {jobs[k].title}" for k in keys) or "Awaiting owner close decision.")


def render(jobs, record):
    active, base = current(jobs, record)
    groups = defaultdict(list)
    for job in jobs.values():
        groups[job.group].append(job)
    remaining = available(jobs, record)
    headline = (f"Set {active} is open · {len(remaining)} jobs available" if remaining else
                f"Set {active} awaits the owner's close decision" if active in groups else
                "All sets signed off")
    summary = f"""# SZM Forge · One execution plan

**{headline}**

Give each agent one different ID from the open set. All jobs in that set may run together. Finish the entire set, independently review every return and verify the combined result before starting any job in the next set. A failed or missing result keeps every later set locked. From Set 2, the final accepted job opens the next set using the verified combined product.

**One link to share** · [Current plan on main]({URL}/tree/main/agent_plans) · [Demonstrations](#what-to-demonstrate) · [Skills](../.agents/skills/szm-feature-reconstruction/SKILL.md) · [Code and licenses](../docs/engineering/REUSE.md) · [How to work](#how-to-work) · [Owner decisions](#owner-decisions) · [Defects](../docs/engineering/DEFECTS.md) · [Acceptance criteria](../docs/engineering/QUALIFICATION.md)

Use the part before the dot for the set and the three digits after it for one agent. Treat IDs as text. For example, `1.001` and `1.002` can run together. `2.001` must wait for all of Set 1. A single-job set runs alone.

The [Set 1 review](../docs/engineering/reviews/SET_1.md) links all 24 returns, proposed patches and unresolved findings. The starting record preserves {len(record['baseline'])} accepted outcomes from the original 150. This sequence contains the other 136 original jobs, 24 diagnostic jobs and {len(ADDITIONS)} added jobs. The diagnostics do not count as shipped features. The original 75 days are a target. Dates cannot unlock a set.

"""
    if remaining:
        summary += "## Available now\n\n"
        for key in remaining:
            job = jobs[key]
            summary += f"- [{key} · {job.title}]({job.path}) · {job.owner}\n"
        summary += "\n"
        summary += f"""## Give an agent this prompt

Replace `{remaining[0]}` with one available ID. Keep an existing owner on work already underway.

```text
Work only on SZM Forge {remaining[0]}. Use the current main branch of {URL} for agent_plans/README.md and scripts/plan.py. Run git fetch origin main and git fetch origin {base}, then run python3 -B scripts/plan.py --prompt {remaining[0]} from a clean control checkout. Follow that brief on its specified product revision in an isolated worktree. If the command refuses, report the reason and stop. Preserve other agents' changes. Read and apply the linked skills from main. Show the upstream code you used, the actual Forge change, a comparison with the baseline and the exact tested revision. Do not begin another set.
```

"""
    summary += """## What to demonstrate

Each row describes a future acceptance test. See the signed evidence for what works today.

| After set | Show the owner |
|---|---|
| 2 | A mixed-unit selection with measured export widths, plus verified exact and mesh mass properties on the combined product. |
| 3–4 | [Open an example](sets/3/3.002.md), [measure a part](sets/3/3.003.md), then [ask about its mass](sets/4/4.002.md) with no model installed. |
| 5–7 | [Compare gear speeds](sets/5/5.003.md), [inspect a thread section](sets/6/6.003.md) and [replay the whole starter workflow](sets/7/7.003.md). |
| 11, 15, 28 | Reopen a drilled assembly from the installer, measure an actual thread profile, then edit and drive a constrained gearbox. |
| 43, 56 | Reproduce structural, electrical, thermal and flow results. Take a requirement through an approved AI edit, solve, evidence citation and undo. |
| 58–60 | [Lay out four corners](sets/58/58.006.md), [check wheel reactions](sets/59/59.005.md) and [compare two chassis configurations](sets/60/60.003.md). |
| 62–67 | Repeat on the packaged candidate, review every defect and publish only independently demonstrated claims after owner signoff. |

"""
    summary += "## Sets\n\n"
    for n, items in groups.items():
        status = "Signed off" if n < active else ("Open" if remaining else "Awaiting signoff") if n == active else "Locked"
        summary += f"### Set {n} · {status}\n\n"
        summary += "| Job | Assignment | Owner | State |\n| --- | --- | --- | --- |\n"
        for j in items:
            decision = record["accepted"].get(j.key)
            state = f"[Reviewed]({decision['evidence']})" if decision else "Available" if n == active else "Locked"
            summary += f"| [{j.key}]({j.path}) | {j.title} | {j.owner} | {state} |\n"
        summary += "\n"
    return summary + f"""## How to work

1. Use a fresh checkout of `origin/main` for this plan. Run `git fetch origin main`, then `python3 -B scripts/plan.py`. Use `--prompt N.XXX` for one current job or `--all` to print the remaining briefs in this set. A historical checkout, branch description or ZIP cannot authorize work.
2. Product for this set is `{base}`. Use a separate worktree for product checks. For the original Linux base, fetch `refs/pull/48/head` from origin and compare the full SHA before checkout. Check the current brief for any additional review head. Do not treat the default branch's product files as the verified Linux build.
3. Record the ID, owner, base SHA, output paths and reviewer before dispatch. One agent owns each ID. Within the same set, only read shared inputs. Never depend on a peer's unreviewed output. The `Scope` line reserves exclusive paths. Submit proposed edits to other paths as diffs under `handoff/N.XXX/`. An integrator combines them after all returns.
4. In Set 1 each agent returns an isolated evidence package or proposed fix. The architecture and viewport owners keep their existing work. A reproduced defect can satisfy a diagnostic brief. It remains a product defect until its repair is independently verified. For later sets, reuse the existing submission where one exists. Do not rebuild accepted work.
5. For every job after Set 1 apply [szm-feature-reconstruction](../.agents/skills/szm-feature-reconstruction/SKILL.md) and the specialist skill linked in the brief. Read the [reviewed implementation files](../docs/engineering/REUSE.md) from main. Trace the running code, reproduce one failure or missing behavior and reuse an existing implementation where compatible. For an owned packaged artifact use the linked Reverse Engineer Anything procedure. For geometry use kernel or mesh readers.
6. In the same PR include the actual skill action, upstream file and revision, licensing decision, changed Forge path and a runnable baseline versus result comparison. A second agent should replay the negative case and check that saved state and measurements survive reopening. No research-only completion for an implementation job. When a tool is missing, use the documented local fallback and mark any outstanding qualification.
7. Follow [AGENTS.md](../AGENTS.md), [architecture](../docs/engineering/ARCHITECTURE_CONTRACT.md), [validation](../docs/engineering/VALIDATION_FRAMEWORK.md), [source reuse](../docs/engineering/SOURCES.md) and [compute limits](../docs/engineering/RESOURCE_BUDGET.md). Check the actual entry point, unit conventions, provenance and licensing. Return the smallest reproducible fixture, commands and exit codes, measured versus expected results, one failure case, proof of persistence when relevant, and unsupported cases. Checkpoint after the first reproduction.
8. A separate reviewer checks the returned revision. Resolve conflicts, run combined tests, and retain a single source of truth on integration. Do not restore legacy instructions, schedules or generators when incorporating older branches. The approved scope covers tested Linux software. Physical reference data, engineering signoff, AR and VR trials require their own evidence.

## Owner decisions

The release owner records each independent review from an isolated branch of current main. Fetch the full history of the reviewed commits. Use the ID, author, reviewer, full commit SHA and HTTPS evidence link for each passing job. Return failures to the same owner and ID. A PR, a report or a successful isolated CI run alone cannot advance a set.

```sh
python3 -B scripts/plan.py --accept N.XXX --sha REVIEWED_SHA --author BUILDER --reviewer REVIEWER --evidence HTTPS_REVIEW_URL
```

**The last acceptance in Sets 2–66 also signs off the combined tests and opens the next set.** Either job in Set 2 may finish first. If the final reviewed commit already includes every accepted change and the approved base, use the same command with its combined test report. For separate branches, use this form for the last job after testing the merge.

```sh
python3 -B scripts/plan.py --accept N.XXX --sha REVIEWED_SHA --author BUILDER --reviewer REVIEWER --evidence HTTPS_REVIEW_URL --combined-sha TESTED_MERGE_SHA --combined-evidence HTTPS_COMBINED_TEST_URL
python3 -B scripts/plan.py --check
```

The dispatcher verifies ancestry against every reviewed commit and the previous product. For squashed changes, review the actual receiving commits. The reviewer must verify the evidence and combined behavior. A missing input or a rejected review leaves the last job open. Publish the [record](record.json) and this index together through the normal review process. The new prompts become available from updated main without a second close command. No application merge, agent launch or release happens automatically.

The diagnostic Set 1 retained its product revision. Set 67 still requires the release owner's separate `--close 67 --sha FINAL_PRODUCT_SHA --evidence HTTPS_DECISION_URL` after final review. Only the release owner can authorize publication.

## Completed before Set 1

These outcomes are already accepted within their documented scope. They are inputs, never assignments. Historical numbers and commit links in the evidence record are for traceability only.

""" + "".join(f"- {entry['title']}\n" for entry in record["baseline"].values())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, IndexError, TypeError, AttributeError) as error:
        print(f"Plan withheld. {error}", file=sys.stderr)
        sys.exit(2)
