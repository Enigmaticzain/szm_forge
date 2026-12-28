"""Operator views over the authoritative queue and register. No second plan."""
import json
from pathlib import Path
import sqlite3
import time

from .. import annual, backlog, library, register as reg
from . import ledger, benchmarks, review


def plan_check():
    """Read planner data without importing or executing a planner checkout."""
    planner = "docs/reports/ops-planning-2027/research/"
    shared = ["agent_plans/annual/" + x for x in
              ("registry.jsonl", "routes.txt", "first.txt", "middle.txt", "last.txt")]
    shared += [planner + "current.csv", planner + "verified.json",
               "docs/reports/ops-planning-2027/semantic/cases.csv"]
    for path in shared:
        hashes = {reg.catalog.git("rev-parse", rev + ":" + path)
                  for rev in (ledger.PLAN, reg.ANNUAL)}
        reg.check(len(hashes) == 1, "changed planner input " + path)
    proposals = json.loads(reg.catalog.git("show", ledger.PLAN + ":" + planner + "candidates.json"))
    baseline = reg.ANNUAL
    try:
        reg.ANNUAL = ledger.PLAN
        latest = backlog.from_git()
    finally:
        reg.ANNUAL = baseline
    reg.check(dict(latest, annual=baseline) == reg.read(backlog.PLANNER), "planner holds or gaps")
    rows = {s["case"]: s for s in ledger.jobs(reg.register())}
    for key, item in proposals.items():
        job = rows[key]
        reg.check(job["action"] == "independent review" and
                  [item[k] for k in ("method", "target", "negative")] ==
                  [job[k] for k in ("requirement", "comparator", "negative")], key)
    return dict(verified=ledger.PLAN, unchanged_inputs=len(shared), proposals=len(proposals),
                decisions=len(rows), withdrawn=len(latest["held"]))


def distribution(count):
    """Capacity view. Target work is shared across cases and never creates records."""
    reg.check(1 <= count <= 50, "1 to 50 workers")
    target = reg.read(backlog.TARGETS)
    queue = [s["case"] for s in ledger.jobs(reg.register())]
    leads = target["screened_source_queue"]
    return [dict(lane=i+1, cases=queue[i::count], screens=leads[i::count],
                 capacity={k: len(range(i, t["remaining"], count))
                           for k, t in target["targets"].items()})
            for i in range(count)]


def template(packet):
    key = packet["case"]
    target = benchmarks.RULES.get(key)
    return dict(case=key, comparator=packet["comparator"], reject=packet["negative"],
                tolerance=target[1] if target else None,
                mode="analytical" if target else "independent manual replay required",
                result=dict(case=key, assignment=packet["assignment"], source=None,
                            benchmark=dict(observed=None, unit=target[2] if target else None,
                                           control=None, method=None),
                            cost=dict(requests=0, failures=0, bytes=0)))


def match(key):
    records = reg.register()
    case = annual.lookup(records, key)
    reg.check(case, "annual requirement")
    db = sqlite3.connect(":memory:")
    try:
        library.index(db, records)
        terms = case["title"] + " " + case["requirement"]
        blocked = reg.read(backlog.PLANNER)["held"].get(case["case"], {}).get("withdrawn", {})
        exclude = sum(blocked.values(), [])
        suggestions = {}
        for kind in ("ALG", "FEA", "SRC", "DAT", "MOD", "SKL"):
            found = library.search(db, records, terms, kind=kind)
            suggestions[kind] = [dict(id=k, name=records[k]["name"]) for k in found if k not in exclude][:4]
        return dict(case=case["case"], title=case["title"], owner=case["boundary"],
                    reviewed_edges=case["implementations"], search_only=suggestions,
                    warning="Lexical suggestions only. Inspect applicability, assumptions and terms.")
    finally:
        db.close()


def history(db, key):
    ledger.get(db, key)
    out = []
    for row in db.execute("SELECT * FROM events WHERE job=? ORDER BY seq", (key,)):
        body = json.loads(row["body"])
        reg.check(ledger.digest(body) == row["digest"], "history digest")
        out.append(dict(dict(row), body=body))
    return out


def status(db):
    return dict(states=dict(db.execute("SELECT state,count(*) FROM jobs GROUP BY state")),
                expired=db.execute("SELECT count(*) FROM jobs WHERE state='leased' AND until<=?",
                                   (time.time(),)).fetchone()[0],
                events=dict(db.execute("SELECT action,count(*) FROM events GROUP BY action")),
                pending=[dict(r) for r in db.execute(
                    "SELECT id,state,attempt,worker,version,until FROM jobs WHERE state!='open' ORDER BY id")])


def process(db, args):
    cmd = args.command
    if cmd == "status":
        return status(db)
    if cmd == "next":
        return ledger.claim(db, args.worker, args.case, args.seconds)
    if cmd == "batch":
        reg.check(1 <= len(args.workers) <= 50, "batch size")
        return [ledger.claim(db, worker, seconds=args.seconds) for worker in sorted(args.workers)]
    if cmd == "reserve":
        return ledger.reserve(db, args.case, args.worker, args.attempt, ledger.load(args.metadata))
    if cmd == "release":
        row = ledger.leased(db, args.case, args.worker, args.attempt)
        ledger.release(db, row, "coordinator", args.reason)
    if cmd == "history":
        return history(db, args.case)
    if cmd == "resume":
        row = ledger.leased(db, args.case, args.worker, args.attempt)
        return next(x["body"] for x in reversed(history(db, args.case))
                    if x["attempt"] == row["attempt"] and x["action"] == "assigned")
    if cmd == "submit":
        return review.submit(db, args.case, args.worker, args.attempt, args.folder, Path(args.cache))
    if cmd == "review":
        return review.verdict(db, args.reviewer, ledger.load(args.report, 16000))
    if cmd == "consolidate":
        return review.consolidate(db, args.case, Path(args.cache))
    if cmd == "reopen":
        review.reopen(db, args.case, args.version, args.reason)
    return status(db)
