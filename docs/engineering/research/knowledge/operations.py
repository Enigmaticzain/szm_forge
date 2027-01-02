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
    if cmd == "abandon":
        return abandon(db, args.case, args.worker, args.attempt, args.slug, args.reason)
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


def sync(path):
    """Reconcile the same planner decision set. Keep history, quarantine changed inputs."""
    records = reg.register()
    specs = {spec["case"]: ledger.encode(spec) for spec in ledger.jobs(records)}
    fresh = ledger.inputs()
    with ledger.transaction(path, sync=True) as db:
        old = dict(db.execute("SELECT * FROM inputs"))
        prior = {r["id"]: r for r in db.execute("SELECT * FROM jobs")}
        reg.check(specs.keys() == prior.keys(), "different planner decision set, start a fresh campaign")
        changed = {k for k, r in prior.items() if r["spec"] != specs[k]}
        for slug, (key, rid) in ledger.repositories(records).items():
            present = db.execute("SELECT * FROM sources WHERE slug=?", (slug,)).fetchone()
            rid = ledger.repository_id(db, slug, key, rid or (present["rid"] if present else None))
            if present:
                reg.check(present["record"] in (None, key) and
                          (rid is None or present["rid"] in (None, rid)), "repository identity changed")
                if present["owner"] and records[key]["maturity"] >= "R2":
                    changed.add(present["owner"])
                    db.execute("UPDATE sources SET owner=NULL WHERE slug=?", (slug,))
                db.execute("UPDATE sources SET record=?, rid=? WHERE slug=?", (key, rid, slug))
            else:
                db.execute("INSERT INTO sources(slug,rid,record) VALUES (?,?,?)", (slug, rid, key))
        for k, row in prior.items():
            if row["state"] in ("approved", "review", "consolidated"):
                item = review.versioned(db, row)
                ref = item["evidence"]["source"]
                if item["rules"] != review.rules() or (
                    isinstance(ref, str) and item["verification"]["fingerprint"] != ledger.digest(records.get(ref))
                ):
                    changed.add(k)
        for key in sorted(changed):
            ledger.event(db, prior[key], "coordinator", "invalidated",
                         {"old": ledger.digest(json.loads(prior[key]["spec"])),
                          "new": ledger.digest(json.loads(specs[key])), "version": prior[key]["version"]})
            db.execute("DELETE FROM accepted WHERE job=?", (key,))
            db.execute("UPDATE jobs SET state='open',spec=?,worker=NULL,claim=NULL,until=NULL WHERE id=?",
                       (specs[key], key))
        reg.check(fresh == ledger.inputs(), "unstable input snapshot")
        db.execute("DELETE FROM inputs")
        db.executemany("INSERT INTO inputs VALUES (?,?)", fresh.items())
        return dict(prior=ledger.digest(old), current=ledger.digest(fresh), invalidated=sorted(changed))


def abandon(db, key, worker, attempt, slug, reason):
    """Release a mistaken reservation before submitting any work on it."""
    row = ledger.leased(db, key, worker, attempt)
    reg.check(reason.strip(), "reason")
    src = db.execute("SELECT * FROM sources WHERE owner=? AND slug=?", (key, slug)).fetchone()
    reg.check(src and not src["origin"], "source not reserved here or already consolidated")
    if src["record"]:
        db.execute("UPDATE sources SET owner=NULL WHERE slug=?", (slug,))
    else:
        db.execute("DELETE FROM sources WHERE slug=?", (slug,))
    ledger.event(db, row, "coordinator", "unreserved", dict(slug=slug, reason=reason))
    ledger.release(db, row, "coordinator", reason)
    return {"status": "open"}


def mapping():
    """Use direct feature links and experiment edges, never a transitive capability claim."""
    from .sources import classify
    records = reg.register()
    targets = reg.read(backlog.TARGETS)
    cases = {k: [] for k in records}
    for wk, value in reg.read("registry/annual.json").items():
        for index, refs in value["cases"].items():
            for ref in refs:
                cases[ref].append(wk + "-" + index)
    algorithms = {}
    for k, row in records.items():
        if k.startswith("ALG-"):
            exp = row["experiment"]
            algorithms[k] = dict(name=row["name"], domain=row["domain"], units=row["units"],
                                 topics=classify(row["name"] + " " + row["formula"]),
                                 experiment=exp, cases=cases[exp])
    apps = {}
    for k, name in targets["studies"].items():
        features = {f: item["name"] for f, item in records.items()
                    if f.startswith("FEA-") and k in item["links"]}
        apps[k] = dict(name=name, features=features, cases=cases[k],
                       capabilities=records[k]["capabilities"])
    return dict(algorithms=algorithms, applications=apps,
                scope="Direct advisory edges. Topics are search hints. No acceptance implied.")
