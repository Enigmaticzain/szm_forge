"""Run from the repository root. Coordinator keeps the only writable ledger and proof cache."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

from . import acquire, ledger, operations, sources


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    root.add_argument("--db", type=Path)
    sub = root.add_subparsers(dest="command", required=True)

    def add(name, *fields):
        p = sub.add_parser(name)
        for f in fields:
            p.add_argument(f, type=int if f in ("count", "attempt") else str)
        return p

    for name in ("init", "status", "check-plan", "map"):
        add(name)
    add("distribution", "count")
    add("match", "case")
    add("repository", "slug")
    add("inspect", "slug", "revision").add_argument("files", nargs="+")
    add("template", "packet")
    add("next", "worker").add_argument("--case")
    add("batch").add_argument("workers", nargs="+")
    for cmd in ("next", "batch"):
        sub.choices[cmd].add_argument("--seconds", type=int, default=3600)
    lease = ("case", "worker", "attempt")
    add("resume", *lease)
    add("reserve", *lease, "metadata")
    add("abandon", *lease, "slug", "reason")
    add("sync")
    add("release", *lease, "reason")
    add("history", "case")
    add("submit", *lease, "folder", "cache")
    add("review", "reviewer", "report")
    add("consolidate", "case", "cache")
    add("reopen", "case", "version", "reason")
    add("verify", "document", "cache").add_argument("--online", action="store_true")
    find = add("discover")
    find.add_argument("provider", choices=sources.APIS)
    mode = find.add_mutually_exclusive_group(required=True)
    mode.add_argument("--file")
    mode.add_argument("--topic")
    find.add_argument("--prior")
    return root


def run(a):
    if a.command == "repository":
        return acquire.repository(a.slug)
    if a.command == "inspect":
        return acquire.inspect(a.slug, a.revision, a.files)
    if a.command == "map":
        return operations.mapping()
    if a.command == "check-plan":
        return operations.plan_check()
    if a.command == "distribution":
        return operations.distribution(a.count)
    if a.command == "match":
        return operations.match(a.case)
    if a.command == "template":
        return operations.template(ledger.load(a.packet))
    if a.command == "discover":
        rows = ledger.load(a.file) if a.file else sources.search(a.provider, a.topic)
        prior = [x["item"] for x in ledger.load(a.prior)] if a.prior else []
        return list(sources.changes(sources.leads(a.provider, rows, ledger.reg.register()), prior))
    if a.command == "verify":
        doc = ledger.load(a.document)
        cache = Path(a.cache).resolve()
        ledger.check(not cache.is_relative_to(ledger.reg.ROOT), "use external cache")
        return sources.proof(doc["source"], cache, a.online)
    ledger.check(a.db, "--db PATH is required for coordinator commands")
    if a.command == "sync":
        return operations.sync(a.db)
    if a.command == "init":
        return ledger.init(a.db)
    with ledger.transaction(a.db) as db:
        return operations.process(db, a)


if __name__ == "__main__":
    try:
        result = run(parser().parse_args())
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2))
        if isinstance(result, dict) and result.get("status") == "failed":
            sys.exit(1)
    except (ValueError, OSError, LookupError, TypeError, AttributeError, sqlite3.Error,
            SyntaxError, OverflowError, RecursionError) as error:
        sys.exit(f"Research command refused: {error}")
