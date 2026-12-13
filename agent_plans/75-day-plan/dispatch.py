#!/usr/bin/env python3
"""Read-only readiness and prompt builder. No network traffic or repository writes."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
STATES = ("Planned", "Assigned", "In review", "Accepted", "Returned", "Blocked")
SHA = re.compile(r"[0-9a-f]{40}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def needs(row):
    return [part.strip() for part in row["Prerequisite IDs"].split(",")] if row["Prerequisite IDs"] else []


def validate(rows, release):
    require(len(rows) == 150, "Expected 150 cards")
    require(SHA.fullmatch(release["review_base"]), "Invalid review revision")
    base = release["approved_base"]
    if base is not None:
        require(SHA.fullmatch(base) and (release["approval_evidence"] or "").strip(),
                "Approval needs a full receiving commit and review evidence")
    else:
        require(release["reason"].strip(), "State the reason for the hold")
    earlier = {}
    for ordinal, row in enumerate(rows, 1):
        n = row["Assignment"]
        require(n == f"{ordinal:03}", f"Missing or out-of-order card at {ordinal}")
        require(row["Day"] == str((ordinal + 1) // 2), f"{n} wrong day")
        require(row["Wave"] == str(1 + (ordinal - 1) // 30), f"{n} wrong wave")
        require(row["Status"] in STATES, f"{n} unknown state")
        require(re.fullmatch(rf"assignments/{n}-[a-z0-9-]+\.md", row["File"]), f"{n} invalid file")
        deps = needs(row)
        require(len(set(deps)) == len(deps) and all(x in earlier for x in deps),
                f"{n} duplicate, unknown, cyclic or forward prerequisite")
        if row["Status"] == "Accepted":
            require(SHA.fullmatch(row["Head SHA"]) and row["Review evidence"].strip(),
                    f"{n} acceptance requires receiving SHA and review evidence")
            require(all(earlier[x]["Status"] == "Accepted" for x in deps),
                    f"{n} accepted before prerequisites")
        earlier[n] = row
    return earlier


def read_plan():
    release = json.loads((ROOT / "release.json").read_text(encoding="utf-8"))
    with (ROOT / "schedule.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    cards = validate(rows, release)
    for n, row in cards.items():
        text = (ROOT / row["File"]).read_text(encoding="utf-8")
        require(text.startswith(f'# SZM Forge · Assignment {n} · {row["Title"]}\n'), f"{n} title mismatch")
        require(re.findall(r"^- (\d{3}) · ", text, re.M) == needs(row), f"{n} prerequisite mismatch")
    return cards, release


def disposition(row, cards, release):
    pending = [n for n in needs(row) if cards[n]["Status"] != "Accepted"]
    if row["Status"] not in ("Planned", "Returned"):
        return row["Status"], pending
    if pending:
        return "Waiting", pending
    if not release["approved_base"]:
        return "Hold", pending
    return "Ready", pending


def prompt(n, cards, release):
    require(n in cards, "Choose a three-digit ID from 001 to 150")
    row = cards[n]
    status, pending = disposition(row, cards, release)
    require(status == "Ready", f"{n} is {status}. Unaccepted inputs: {', '.join(pending) or 'none'}. "
            f"{release['reason'] if not release['approved_base'] else 'Check the schedule.'}")
    base = release["approved_base"]
    evidence = []
    for key in needs(row):
        dep = cards[key]
        evidence.append(f"- {key} at {dep['Head SHA']} — {dep['Review evidence']}")
    # A locally edited status or an old ZIP cannot establish branch ancestry.
    for rev in [base] + [cards[key]["Head SHA"] for key in needs(row)]:
        check = subprocess.run(["git", "merge-base", "--is-ancestor", rev, base],
                               cwd=ROOT, capture_output=True)
        require(check.returncode == 0, f"Cannot verify {rev} in {base}. Fetch the approved refs first.")
    text = (ROOT / row["File"]).read_text(encoding="utf-8")
    return "\n".join([f"Work from approved receiving commit {base}.",
                      f"Owner decision — {release['approval_evidence']}", *evidence, "", text])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--card", help="Explain the state of one ID, for example 021")
    group.add_argument("--prompt", help="Print a checked implementation brief for a ready ID")
    args = parser.parse_args()
    cards, release = read_plan()
    if args.prompt:
        print(prompt(args.prompt, cards, release))
        return
    states = {key: disposition(row, cards, release) for key, row in cards.items()}
    print("Approved base:", release["approved_base"] or "HOLD")
    if not release["approved_base"]:
        print(release["reason"])
    if args.card:
        require(args.card in cards, "Choose a three-digit ID from 001 to 150")
        row = cards[args.card]
        state, pending = states[args.card]
        print(args.card, row["Title"], "—", state)
        print("Missing approvals:", ", ".join(pending) or "none")
        print(row["Review evidence"] or "No review recorded")
        return
    print(" · ".join(f"{v} {k}" for k, v in Counter(s[0] for s in states.values()).items()))
    for label in ("Ready", "Blocked"):
        print(label + ":", ", ".join(n for n, (state, _) in states.items() if state == label) or "none")
    if not release["approved_base"]:
        print("Use REPAIR.md first, then REVIEW.md on the submitted SHA.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as error:
        print("Dispatch withheld:", error, file=sys.stderr)
        sys.exit(2)
