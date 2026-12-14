#!/usr/bin/env python3
"""Read-only job briefs for the 14 December review. Never issues an implementation prompt."""
import argparse
from collections import Counter
import re
import subprocess
import sys

from dispatch import ROOT, disposition, needs, read_plan, require

# This point contains the exact release record from the separate decisions branch.
RECORD = "4c0b9d0ebecd404f4de0540a3bc0aec50d0c5570"
PRODUCT = "86967f4b900bfefca1635a841a4810d6dd13e23f"
TARGETS = {
    "#37": "a9474cdccfae583483ab2ee634cef691738fd8b6",
    "#48": PRODUCT,
    "#49": "90cefe8c4efdf56005e0a13f707a79502b4985d6",
    "#50": "e4df09db1e44cf8d3b82e22f50e53faf4570fec7",
    "#51": "0b4b565dff9994015572c969d137a73005969695",
}
LINK = "https://github.com/Enigmaticzain/szm_forge/blob/docs/parallel-review-2026-12-14/agent_plans/75-day-plan"


def size_graph(cards):
    """Earliest levels and widest antichain via a matching on strict ancestry."""
    levels, parents, matched = {}, {}, {}
    for key, row in cards.items():  # validated topological order from dispatch
        deps = needs(row)
        levels[key] = 1 + max((levels[d] for d in deps), default=0)
        parents[key] = set(deps).union(*(parents[d] for d in deps))

    def match(key, seen):
        for parent in sorted(parents[key]):
            if parent in seen:
                continue
            seen.add(parent)
            if parent not in matched or match(matched[parent], seen):
                matched[parent] = key
                return True
        return False

    # Dilworth's theorem. A chain cover of k chains allows at most k independent IDs.
    width = len(cards) - sum(match(key, set()) for key in cards)
    return levels, width


def parse_jobs(text, cards):
    jobs, outputs = {}, set()
    for line in text.splitlines():
        if not line.startswith("| P"):
            continue
        job, parent, pr, path, task = [s.strip() for s in line.strip("|").split("|")]
        require(job == f"P{len(jobs)+1:02}", f"Unexpected or duplicate job {job}")
        require(pr in TARGETS and (parent == "Tools" or parent in cards), f"Unknown input for {job}")
        require(re.fullmatch(r"[a-zA-Z0-9_.-]+", path) and path not in (".", "..")
                and path not in outputs and task, f"Missing or duplicate output for {job}")
        outputs.add(path)
        jobs[job] = parent, pr, path, task
    require(len(jobs) == 24, "Expected 24 review jobs")
    return jobs


def verify_snapshot(cards, release):
    require(release["approved_base"] == PRODUCT, "Product changed. Refresh the review board.")
    result = subprocess.run(["git", "merge-base", "--is-ancestor", PRODUCT, RECORD], cwd=ROOT)
    require(result.returncode == 0, "Fetch the coordination branch with history to verify its product.")
    result = subprocess.run(["git", "diff", "--quiet", RECORD, "--", "release.json", "schedule.csv",
                             "MISTAKES.md", "dispatch.py", "assignments", "evidence"], cwd=ROOT)
    require(result.returncode == 0, "Plan inputs differ from the review snapshot. Refresh the queue.")
    require(all(row["Head SHA"] == PRODUCT for row in cards.values() if row["Status"] == "Accepted"),
            "Accepted input changed. Recheck the evidence.")


def brief(job, item, cards, release, rules):
    parent, pr, path, task = item
    lines = [f"SZM Forge · {job} · independent evidence or proposed diff only",
             f"Coordination plan {LINK}/PARALLEL.md", f"Approved product {PRODUCT}",
             f"Review {pr} at {TARGETS[pr]}. Compare the current PR head before starting."]
    if parent in cards:
        row = cards[parent]
        state, missing = disposition(row, cards, release)
        lines += [f"Parent {parent} · {row['Title']} · {state}",
                  f"Missing approvals {', '.join(missing) or 'none'}. No status changes.",
                  f"Brief {LINK}/{row['File']}", f"Defects {row['Defect IDs'] or 'see integration review'}"]
        for key in needs(row):
            dep = cards[key]
            lines.append(f"Input {key} · {dep['Status']} · {dep['Head SHA'] or 'no head'}")
    return "\n".join([*lines, "", task, f"Return {job}/{path} with {job}/report.md.",
                      f"Read {LINK}/INTEGRATION_REVIEW.md for the review inputs.", "", rules])


def review_jobs(cards, release):
    verify_snapshot(cards, release)
    text = (ROOT / "PARALLEL.md").read_text(encoding="utf-8")
    jobs = parse_jobs(text, cards)
    rules = text.partition("## Common rules for every job")[2].partition("## Jobs")[0].strip()
    require(rules.startswith("1.") and "\n4. " in rules, "Missing common rules")
    return jobs, rules


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--brief", metavar="P01", help="Print one review job")
    mode.add_argument("--all", action="store_true", help="Print all 24 jobs separately")
    args = parser.parse_args()
    cards, release = read_plan()
    jobs, rules = review_jobs(cards, release)
    if args.brief is not None or args.all:
        require(args.all or args.brief in jobs, "Choose one job from P01 to P24")
        print("\n\n-----\n\n".join(brief(k, v, cards, release, rules) for k, v in jobs.items()
                                if args.all or k == args.brief))
        return
    levels, width = size_graph(cards)
    sizes = Counter(levels.values())
    states = Counter(disposition(row, cards, release)[0] for row in cards.values())
    print("Local snapshot only. Verify current remote heads separately.")
    print(" · ".join(f"{states[s]} {s}" for s in ("Accepted", "In review", "Blocked", "Waiting", "Ready")))
    print(f"{len(sizes)} dependency levels · largest level {max(sizes.values())} · graph width {width}")
    print("24 review jobs. Use --brief P01 or --all. New implementation uses dispatch.py --prompt NNN.")
    for key, (parent, pr, path, _) in jobs.items():
        print(f"{key}  {pr}  {parent:<5}  {path}")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, TypeError, ValueError) as error:
        sys.exit(f"Review job withheld. {error}")
