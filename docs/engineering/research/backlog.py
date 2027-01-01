"""Project the planner's decisions onto existing IDs. Never issue assignments."""

import ast
from collections import Counter
import csv
import io
import json

if __package__:
    from . import register as reg
else:
    import register as reg

PLANNER = "planning-interface/planner-review.json"
QUEUE = "planning-interface/remaining.csv"
TARGETS = "planning-interface/targets.json"
PREFIX = "docs/reports/ops-planning-2027/"
check = reg.check


def from_git():
    def read(path):
        return reg.catalog.git("show", reg.ANNUAL + ":" + path)

    # Data extraction only. Never execute a planner checkout.
    nodes = ast.parse(read("scripts/annual_handoff.py")).body
    definitions = [
        n.value
        for n in nodes
        if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "HELD" for t in n.targets)
    ]
    check(len(definitions) == 1, "missing or ambiguous planner holds")
    held = ast.literal_eval(definitions[0])
    check(isinstance(held, set) and len(held) == 10, "planner holds changed")

    def rows(rel):
        items = list(csv.DictReader(io.StringIO(read(PREFIX + rel))))
        index = {row["case"]: row for row in items}
        check(len(items) == len(index) == 1040, "planner review case keys")
        return index

    matrix = rows("research/current.csv")
    decisions = rows("semantic/cases.csv")
    check(matrix.keys() == decisions.keys() and held <= matrix.keys(), "missing review")
    gaps = sorted(k for k, v in matrix.items() if v["status"] == "gap")
    check(
        len(gaps) == 635 and all(v["status"] in ("partial", "gap") for v in matrix.values()),
        "planner status",
    )
    holds = {}
    for key in sorted(held):
        row = matrix[key]
        reason = decisions[key]["quarantine"]
        check(
            row["status"] == "partial" and reason and row["title"] == decisions[key]["title"], key
        )
        holds[key] = dict(
            reason=reason,
            withdrawn={
                f: row[f].split()
                for f in (
                    "implementations",
                    "experiments",
                    "prototypes",
                    "candidates",
                    "capabilities",
                )
            },
        )
    return dict(annual=reg.ANNUAL, held=holds, gaps=gaps)


def state(review, key):
    if key in review["held"]:
        return "held"
    return "gap" if key in review["gaps"] else "advisory"


def documents(records, inputs, rows):
    review = inputs["planner"]
    out = io.StringIO(newline="")
    fields = "case title first_worker last_worker architecture planner_status action implementations experiments requirement comparator negative hold_reason".split()
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    actions = Counter()
    for row in rows:
        key = row["case"]
        if row["planner_status"] == "advisory":
            check(row["status"] == "partial", key + " lost previously proposed evidence")
            continue
        wk, num = key.split("-")
        task = inputs["weeks"][wk]["cases"][int(num) - 1]
        action = (
            "independent review"
            if row["status"] == "partial"
            else ("replace rejected comparison" if key in review["held"] else "investigate")
        )
        actions[action] += 1
        item = {
            **row,
            **task,
            "action": action,
            "hold_reason": review["held"].get(key, {}).get("reason", ""),
        }
        writer.writerow(
            {k: " ".join(item[k]) if isinstance(item[k], list) else item[k] for k in fields}
        )
    kinds = Counter(k[:3] for k in records)
    sources = {k: v for k, v in records.items() if k.startswith("SRC-")}
    screens = sorted(
        (k for k, v in sources.items() if v["maturity"] in ("R0", "R1")),
        key=lambda k: (sources[k]["week"], k),
    )
    apps = {"SRC-1221": "FreeCAD", "SRC-1222": "SolveSpace"}
    for key, name in apps.items():
        check(
            sources[key]["name"] == name
            and any(k.startswith("FEA-") and key in v["links"] for k, v in records.items()),
            "application study",
        )
    targets = dict(SRC=1000, APP=100, DAT=300, MOD=200, ALG=500, SKL=100, EXP=100, PRT=50)
    counts = dict(kinds, SRC=len(sources) - len(screens), APP=len(apps))
    totals = {
        key: dict(target=n, recorded=counts[key], remaining=max(n - counts[key], 0))
        for key, n in targets.items()
    }
    record = dict(
        annual=reg.ANNUAL,
        queue=QUEUE,
        actions=dict(actions),
        queue_size=sum(actions.values()),
        studies=apps,
        screened_source_queue=screens,
        targets=totals,
        limits="Counts use distinct R2+ repositories, named applications, dataset records and model identities. Review family overlap, terms and execution separately. No physical or commercial acceptance.",
    )
    return {QUEUE: out.getvalue(), TARGETS: json.dumps(record, indent=2, ensure_ascii=False) + "\n"}
