"""Single coordinator, independent worker folders. All mutations use a write transaction."""
import csv
import hashlib
import json
import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from .. import annual, backlog, discover, register as reg

check = reg.check
HERE = Path(__file__).parent
PLAN = "3d7129215ed6e8af57c7f523fdf0838138e2771f"
FIELDS = "case title first_worker last_worker action requirement comparator negative hold_reason".split()
SCHEMA = [
    """CREATE TABLE jobs (
      id TEXT PRIMARY KEY, spec TEXT NOT NULL, state TEXT DEFAULT 'open',
      attempt INTEGER DEFAULT 0, worker TEXT, until INTEGER, claim TEXT, version TEXT)""",
    "CREATE UNIQUE INDEX active ON jobs(worker) WHERE state='leased'",
    """CREATE TABLE sources (slug TEXT PRIMARY KEY, rid INTEGER UNIQUE, owner TEXT,
       record TEXT, origin TEXT)""",
    """CREATE TABLE events(seq INTEGER PRIMARY KEY, at INTEGER, job TEXT, attempt INTEGER,
       actor TEXT, action TEXT, digest TEXT, body TEXT)""",
    "CREATE TABLE inputs(path TEXT PRIMARY KEY, digest TEXT)",
    "CREATE TABLE accepted(job TEXT PRIMARY KEY, version TEXT, document TEXT)",
]


def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return hashlib.sha256(encode(obj).encode()).hexdigest()


def load(path, cap=512000):
    path = Path(path)
    check(path.is_file() and not path.is_symlink() and path.stat().st_size <= cap, "bounded file")
    with path.open("rb") as f:
        raw = f.read(cap + 1)
    check(len(raw) <= cap, "oversize input")
    obj = json.loads(raw, object_pairs_hook=reg.catalog.unique)
    encode(obj)
    return obj


def actor(name):
    check(isinstance(name, str) and re.fullmatch("[a-z][a-z0-9_-]{1,47}", name), "operator ID")
    return name


def jobs(records):
    ctx = annual.context(records)
    target = reg.read(backlog.TARGETS)
    with (reg.HERE / backlog.QUEUE).open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    keys = [r["case"] for r in rows]
    planner = ctx[0]["planner"]
    check(keys == sorted(set(planner["gaps"]) | set(planner["held"])), "planner queue")
    check(len(keys) == target["queue_size"], "queue size")
    for row in rows:
        key = row["case"]
        case = annual.lookup(records, key, ctx)
        for field in FIELDS:
            if field != "action":
                check(row[field] == (case[field] or ""), key + " " + field)
        skills = set(case["skills"]) | {"SKL-0008"}
        if case["architecture"] == "ARC-MATERIAL-001":
            skills.update(["SKL-0006", "SKL-0016"])
        for pattern, skill in [("thermal|heat", "0010"), ("stress|strength", "0013"),
                               ("gear", "0001"), ("assembly|constraint", "0012"),
                               ("pipe|flow", "0014"), ("asset|mesh", "0011")]:
            if re.search(pattern, row["title"] + " " + case["topic"], re.I):
                skills.add("SKL-" + skill)
        related = case["implementations"] + case["experiments"]
        yield dict(
            reference_digests={k: digest(records[k]) for k in related},
            skill_digests={k: reg.fingerprint(reg.ROOT / records[k]["path"]) for k in skills},
            **{k: row[k] for k in FIELDS}, planner=PLAN,
            **{k: case[k] for k in ("annual_revision", "architecture_revision", "architecture",
               "boundary", "planning_references", "implementations", "experiments", "check")},
            withdrawn=planner["held"].get(key, {}).get("withdrawn", {}),
            skills={k: records[k]["path"] for k in sorted(skills)},
            discover="Search library.py by title and units first. Inspect pins and primary upstream "
                     "methods, tests, terms and build files as data. Reserve a new repository "
                     "before further research. Do not run downloaded code.",
            acceptance="Return the exact benchmark and control, typed boundary, method, rights, "
                       "dependencies, limitations and file proofs per knowledge/README.md. "
                       "Require independent source and numerical replay. Hold product adoption.",
        )


def inputs():
    paths = [reg.HERE / p for p in (backlog.QUEUE, backlog.PLANNER, annual.SNAPSHOT,
                                    "registry/annual.json", annual.MATRIX)]
    paths.extend([HERE / "ledger.py", reg.HERE / "planning-interface/EXPANDED_RESEARCH_MANIFEST.json",
                  reg.HERE / backlog.TARGETS])
    paths.extend(sorted((reg.HERE / "skills").glob("*/SKILL.md")))
    return {str(p.relative_to(reg.ROOT)): reg.fingerprint(p) for p in paths}


@contextmanager
def transaction(path, new=False, sync=False):
    path = Path(path).resolve()
    check(not path.is_relative_to(reg.ROOT), "keep ledger outside checkout")
    if new:
        path.touch(mode=0o600, exist_ok=False)
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=30)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN IMMEDIATE")
            if not new and not sync:
                check(dict(db.execute("SELECT * FROM inputs")) == inputs(),
                      "coordinator or plan changed. Preserve ledger and reconcile against a fresh queue")
            yield db
    finally:
        db.close()


def repositories(records):
    known = {}
    for key, item in records.items():
        if key.startswith("SRC-"):
            for value in [item, item.get("prior_inventory"), item.get("redirected_inventory")]:
                if value:
                    slug = discover.normalize(value["repository"].removeprefix("https://github.com/"))
                    rid = value.get("github_repository_id") or item.get("github_repository_id")
                    known[slug] = (key, rid or known.get(slug, (None, None))[1])
    return known


def repository_id(db, slug, key, rid):
    """Represent a reviewed numeric identity once across all names of one source."""
    existing = db.execute("SELECT slug,rid,record FROM sources WHERE rid=? OR "
                          "(record=? AND rid IS NOT NULL)", (rid, key)).fetchall()
    if not existing:
        return rid
    check(len(existing) == 1, "repository identity conflict")
    row = existing[0]
    check(row["record"] == key or (row["slug"] == slug and row["record"] is None),
          "repository ID belongs to another source")
    check(rid is None or row["rid"] == rid, "repository identity changed")
    return row["rid"] if row["slug"] == slug else None


def init(path):
    records = reg.register()
    specs = list(jobs(records))
    known = repositories(records)
    with transaction(path, new=True) as db:
        for statement in SCHEMA:
            db.execute(statement)
        db.executemany("INSERT INTO inputs VALUES (?,?)", inputs().items())
        db.executemany("INSERT INTO jobs(id,spec) VALUES (?,?)", ((s["case"], encode(s)) for s in specs))
        # A historical alias can share a numeric ID with its canonical slug.
        for slug, (key, rid) in known.items():
            db.execute("INSERT INTO sources(slug,rid,record) VALUES (?,?,?)",
                       (slug, repository_id(db, slug, key, rid), key))
    return {"jobs": len(specs), "known_names": len(known)}


def event(db, row, who, op, body):
    db.execute("INSERT INTO events(at,job,attempt,actor,action,digest,body) VALUES (?,?,?,?,?,?,?)",
               (int(time.time()), row["id"], row["attempt"], actor(who), op, digest(body), encode(body)))


def get(db, key):
    row = db.execute("SELECT * FROM jobs WHERE id=?", (key,)).fetchone()
    check(row, "unknown research case")
    return row


def leased(db, key, worker, attempt):
    row = get(db, key)
    check(row["state"] == "leased" and row["worker"] == worker and row["attempt"] == attempt
          and row["until"] > time.time(), "stale or foreign lease")
    return row


def release(db, row, who, reason):
    check(row["state"] == "leased" and reason.strip(), "active lease and reason")
    event(db, row, who, "released", reason)
    db.execute("UPDATE jobs SET state='open',worker=NULL,claim=NULL,until=NULL WHERE id=?", (row["id"],))


def claim(db, worker, key=None, seconds=3600):
    actor(worker)
    check(1 <= seconds <= 86400, "lease duration")
    now = int(time.time())
    for old in db.execute("SELECT * FROM jobs WHERE state='leased' AND until<=?", (now,)).fetchall():
        release(db, old, "coordinator", "lease expired")
    row = db.execute("SELECT * FROM jobs WHERE state='open' AND (? IS NULL OR id=?) ORDER BY id LIMIT 1",
                     (key, key)).fetchone()
    check(row, "no eligible case")
    key = row["id"]
    db.execute("UPDATE jobs SET worker=?,state='leased',attempt=attempt+1,until=? WHERE id=?",
               (worker, now + seconds, key))
    row = get(db, key)
    spec = json.loads(row["spec"])
    counters = db.execute("SELECT actor,body FROM events WHERE job=? AND action='correct' "
                          "ORDER BY seq DESC LIMIT 1", (key,)).fetchone()
    packet = dict(spec, correction=json.loads(counters["body"]) if counters else None,
                  worker=worker, attempt=row["attempt"], expires=row["until"],
                  scope=f"{key}/v{row['attempt']:04d}/{worker}/evidence.json",
                  reserved=[s[0] for s in db.execute("SELECT slug FROM sources WHERE owner=?", (key,))],
                  prior=row["version"])
    packet["assignment"] = digest(packet)
    db.execute("UPDATE jobs SET claim=? WHERE id=?", (packet["assignment"], key))
    event(db, row, worker, "assigned", packet)
    return packet


def reserve(db, key, worker, attempt, metadata):
    row = leased(db, key, worker, attempt)
    result = next(discover.classify({}, [metadata]))
    check(metadata.get("visibility", "public") == "public", "public repository")
    check(result["decision"] == "unreviewed lead", "inactive, fork or mirror")
    slug, rid = result["repository"], result["github_repository_id"]
    previous = db.execute("SELECT * FROM sources WHERE slug=? OR rid=?", (slug, rid)).fetchall()
    if len(previous) == 1 and previous[0]["record"] and not previous[0]["owner"]:
        record = reg.register()[previous[0]["record"]]
        check(record["maturity"] == "R1" and previous[0]["slug"] == slug
              and previous[0]["rid"] in (None, rid), "already investigated or renamed")
        db.execute("UPDATE sources SET owner=?,rid=? WHERE slug=?", (key, rid, slug))
    elif previous:
        check(len(previous) == 1 and previous[0]["owner"] == key and previous[0]["slug"] == slug
              and previous[0]["rid"] == rid, "reserved, registered or renamed repository")
    else:
        db.execute("INSERT INTO sources(slug,rid,owner) VALUES (?,?,?)", (slug, rid, key))
    event(db, row, worker, "reserved", result)
    return result
