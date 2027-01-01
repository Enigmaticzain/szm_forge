"""Stage immutable versions, request corrections and consolidate data-only advisories."""
import json
import re
from pathlib import Path

from .. import register as reg
from . import benchmarks, sources
from .ledger import HERE, actor, check, digest, encode, event, get, leased, load


def rules():
    return {name: reg.fingerprint(HERE / name)
            for name in ("review.py", "sources.py", "benchmarks.py", "ledger.py")}


def read_scope(root, key, worker, attempt):
    actor(worker)
    check(re.fullmatch(r"W\d{2}-\d{2}", key), "case")
    scope = Path(root).resolve() / key / f"v{attempt:04d}" / worker
    check(scope.resolve() == scope and [p.name for p in scope.iterdir()] == ["evidence.json"],
          "foreign scope or extra file")
    return load(scope / "evidence.json", 64000)


def validate(db, row, doc, cache):
    key = row["id"]
    spec = json.loads(row["spec"])
    check(isinstance(doc, dict), "document")
    check(doc["case"] == key and doc["assignment"] == row["claim"], "assignment changed")
    check(set(doc) == {"case", "assignment", "source", "cost", "benchmark"}, "document fields")
    cost = doc["cost"]
    check(set(cost) == {"requests", "failures", "bytes"}
          and all(type(x) is int and x >= 0 for x in cost.values())
          and cost["failures"] <= cost["requests"], "consumption counters")
    result = benchmarks.compare(key, doc["benchmark"])
    if result["mode"] == "manual":
        check(len(doc["benchmark"]["method"].strip()) >= 32 and
              len(doc["benchmark"]["control"].strip()) >= 12, "manual method and refusal record")
    src = doc["source"]
    if isinstance(src, str):
        records = reg.register()
        check(src in records and src.startswith(("SRC-", "EXP-", "DAT-", "MOD-", "ALG-", "FEA-")),
              "registered evidence")
        if src.startswith("SRC-"):
            check(records[src]["maturity"] >= "R2", "metadata alone is not an investigation")
        check(src not in sum(spec["withdrawn"].values(), []), "withdrawn reference")
        if spec["action"] == "independent review":
            check(src in spec["implementations"] + spec["experiments"], "review original recommendation")
        record = records[src]
        proof = {"id": src, "fingerprint": digest(record), "evidence_level": record.get("maturity")}
    else:
        check(spec["action"] != "independent review", "review original recommendation")
        check(isinstance(src, dict), "source record")
        reg.required(src, reg.REQUIRED + ["check", "required_inputs", "outputs"])
        allowed = set(reg.REQUIRED) | set(sources.ROLES.values()) | {
            "week", "check", "tree", "provider_license", "github_repository_id",
            "required_inputs", "outputs", "dependency_manifest"}
        check(src.keys() <= allowed, "unknown candidate fields")
        check(isinstance(src["capabilities"], list) and isinstance(src["forge"], list)
              and src["domain"] in tuple("ABCDEFGHIJKLM")
              and reg.date.fromisoformat(src["verified"]) <= reg.date.today(), "candidate metadata")
        check(src["maturity"] == "R2" and src["commercial"] == "review" and "id" not in src
              and "links" not in src and src["week"] == int(key[1:3]), "review scope")
        slug, _ = sources.identity(src)
        check(db.execute("SELECT 1 FROM sources WHERE owner=? AND slug=? AND rid=?",
                         (key, slug, src["github_repository_id"])).fetchone(), "source reservation")
        for port in ("required_inputs", "outputs"):
            for value in src[port].values():
                check(value["type"] and value["unit"] in reg.UNITS | reg.catalog.UNITS, "port units")
        check(all(reg.valid_path(p) for p in src["forge"]), "owner path")
        proof = sources.proof(src, cache)
    # This score measures evidence coverage. Neither license clearance nor technical maturity follows.
    points = {"bound_case": 15, "traceable_reference": 15, "observed_control": 10,
              "five_roles": 20 if "files" in proof else 0,
              "analytical_replay": 20 if result["automatic_agreement"] else 0}
    return dict(evidence=doc, verification=proof, result=result, points=points,
                quality=sum(points.values()), rules=rules())


def submit(db, key, worker, attempt, folder, cache):
    row = leased(db, key, worker, attempt)
    doc = None
    try:
        doc = read_scope(folder, key, worker, attempt)
        item = validate(db, row, doc, cache)
    except (KeyError, ValueError, TypeError, AttributeError, OSError, SyntaxError, OverflowError) as e:
        failure = dict(reason=str(e)[:220], evidence=digest(doc), benchmark=doc.get("benchmark") if isinstance(doc, dict) else None)
        event(db, row, worker, "failed", failure)
        return dict(status="failed", **failure)
    leased(db, key, worker, attempt)
    version = digest(item)
    event(db, row, worker, "submitted", item)
    db.execute("UPDATE jobs SET state='review', version=?, until=NULL WHERE id=?", (version, key))
    return dict(status="review", version=version, **item)


def versioned(db, row):
    entry = db.execute("SELECT body FROM events WHERE job=? AND attempt=? AND action='submitted' AND digest=?",
                       (row["id"], row["attempt"], row["version"])).fetchone()
    check(entry and digest(json.loads(entry[0])) == row["version"], "version drift")
    return json.loads(entry[0])


def verdict(db, reviewer, report):
    key = report["case"]
    row = get(db, key)
    check(row["state"] == "review" and report["version"] == row["version"], "stale decision")
    check(not db.execute("SELECT 1 FROM events WHERE job=? AND actor=? AND action='assigned'",
                         (key, actor(reviewer))).fetchone(), "independent reviewer required")
    check(report["decision"] in ("accept", "correct"), "decision")
    check(all(isinstance(report[k], str) and len(report[k].strip()) >= 12
              for k in ("provenance", "rights", "comparison", "negative", "limits")), "review notes")
    item = versioned(db, row)
    accept = report["decision"] == "accept"
    if accept:
        if item["result"]["mode"] == "manual":
            check(report.get("independent_replay") is True and report.get("negative_passed") is True,
                  "manual independent replay and control required")
        check(item["rules"] == rules(), "revalidate after checker change")
        check(encode(report["observed"]) == encode(item["evidence"]["benchmark"]["observed"])
              and report["unit"] == item["evidence"]["benchmark"]["unit"], "reviewed observation")
    event(db, row, reviewer, report["decision"], report)
    db.execute("UPDATE jobs SET state=? WHERE id=?", ("approved" if accept else "open", key))
    return dict(status="approved" if accept else "open", version=row["version"])


def consolidate(db, key, cache):
    row = get(db, key)
    check(row["state"] in ("approved", "consolidated"), "independent review pending")
    item = versioned(db, row)
    fresh = validate(db, row, item["evidence"], cache)
    check(digest(fresh) == row["version"], "rules or reference changed")
    decision = db.execute("SELECT * FROM events WHERE job=? AND attempt=? AND action='accept'",
                          (key, row["attempt"])).fetchone()
    check(decision and decision["actor"] != row["worker"] and
          digest(json.loads(decision["body"])) == decision["digest"], "review integrity")
    src = item["evidence"]["source"]
    if isinstance(src, dict):
        slug, _ = sources.identity(src)
        blob = src["blob"]
        for k, rec in reg.register().items():
            if k.startswith("SRC-") and rec.get("maturity", "R0") >= "R2":
                check(rec.get("blob") != blob, "registered module, inspect mirror")
        conflict = db.execute("SELECT slug FROM sources WHERE origin=? AND slug<>?", (blob, slug)).fetchone()
        check(not conflict, "identical module, inspect potential mirror")
        db.execute("UPDATE sources SET origin=? WHERE slug=?", (blob, slug))
    bundle = dict(case=key, version=row["version"], worker=row["worker"], attempt=row["attempt"],
                  reviewer=decision["actor"], report=json.loads(decision["body"]), submission=item,
                  quality=item["quality"]+20, scope="advisory research only")
    if row["state"] == "approved":
        db.execute("INSERT INTO accepted VALUES (?,?,?)", (key, row["version"], encode(bundle)))
        db.execute("UPDATE jobs SET state='consolidated' WHERE id=?", (key,))
        event(db, row, "coordinator", "consolidated", {"version": row["version"]})
    else:
        prior = db.execute("SELECT document FROM accepted WHERE job=?", (key,)).fetchone()
        check(prior and prior[0] == encode(bundle), "accepted evidence changed")
    return bundle


def reopen(db, key, version, reason):
    row = get(db, key)
    check(row["state"] in ("review", "approved", "consolidated") and row["version"] == version
          and reason.strip(), "revalidation reason and revision")
    event(db, row, "coordinator", "reopened", reason)
    db.execute("DELETE FROM accepted WHERE job=?", (key,))
    db.execute("UPDATE jobs SET state='open' WHERE id=?", (key,))
