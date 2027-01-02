"""Compare proposed bundles with local Git. Observations expire after one read."""
from collections import Counter
import re
from types import SimpleNamespace

from scripts import annual, annual_index, annual_runtime as runtime, annual_schedule
from scripts import finish, returns
from .lab import command, git

require = returns.require


def read_many(root, specs, fast, cost):
    """No persistent memo. Bound object sizes before reading proposed records."""
    unique = list(dict.fromkeys(specs)) if fast else specs
    chunks = [unique] if fast else [[item] for item in unique]
    found = {}
    for chunk in chunks:
        query = "".join(spec + "\n" for spec in chunk).encode()
        cost["metadata"] += 1
        rows = git(root, "cat-file", "--batch-check", data=query).splitlines()
        for spec, line in zip(chunk, rows, strict=True):
            fields = line.split()
            require(len(fields) == 3 and fields[1] == "blob" and 0 < int(fields[2]) <= 1024**2,
                    f"Missing or invalid evidence {spec}")
        cost["content"] += 1
        raw = command(root, "git", "cat-file", "--batch", data=query)
        start = 0
        for spec, row in zip(chunk, rows, strict=True):
            end = raw.index(b"\n", start)
            require(raw[start:end] == row.encode(), "Changed object during read")
            start = end + 1
            end = start + int(row.split()[2])
            require(raw[end:end+1] == b"\n", "Truncated object")
            found[spec] = raw[start:end]
            start = end + 1
        require(start == len(raw), "Unexpected trailing object")
    return [found[spec] for spec in specs]


def validate_return(root, group, row, base, head, raw):
    key = row["id"]
    data = returns.validate(returns.parse(raw), key, ready=True)
    require(data["base"] == base, "stale return base")
    returns.verify_git(data, head, cwd=root)
    expected = runtime.criteria(group, row)
    returns.coverage(data, expected)
    annual.tools.verify_result(data, expected, lambda *args: git(root, *args))
    return data


def inspect_workers(root, group, bundle, fast=True, cost=None, *, candidate=None):
    """Accept only annual_runtime.bundle data and exact local commits. No PR code."""
    if cost is None:
        cost = Counter()
    annual_schedule.shared_paths(group)
    gate = group[-1]["id"]
    require(set(bundle) == {"gate", "number", "base", "workers"} and bundle["gate"] == gate,
            "Wrong receiving gate")
    base, workers = bundle["base"], bundle["workers"]
    require(type(workers) is dict, "Expected a worker map")
    for key in group[-1]["inputs"]:
        require(key in workers, f"Missing {key}, unverified. {gate} integrator must locate its original PR. "
                f"Check python3 -B scripts/plan.py --annual inspect {key}")
    require(len(workers) == len(group)-1, "Reconcile extra workers with " + gate)
    numbers = [bundle["number"]]
    heads, specs = [], []
    for row in group[:-1]:
        key = row["id"]
        require(type(workers[key]) is list and len(workers[key]) == 2,
                f"{key} needs a PR number and head")
        number, head = workers[key]
        numbers.append(number)
        heads.append(head)
        specs.append(f"{head}:{returns.path(key)}")
    require(all(type(n) is int and n > 0 for n in numbers)
            and len(set(numbers)) == len(numbers), "Duplicate or invalid PR")
    require(all(type(h) is str and returns.SHA.fullmatch(h)
                for h in [base, *heads] + ([candidate] if candidate is not None else [])),
            "Require full commit IDs")
    require(len(heads) == len(set(heads)), "Duplicate return head")
    if candidate:
        check_scope(root, group, group[-1], base, candidate)
        carried, = read_many(root, [f"{candidate}:{runtime.bundle_path(gate)}"], fast, cost)
        require(returns.parse(carried) == bundle,
                "Candidate does not carry the proposed bundle")
        specs.extend(f"{candidate}:{returns.path(r['id'])}" for r in group[:-1])
    records = read_many(root, specs, fast, cost)
    results = {}
    for i, row in enumerate(group[:-1]):
        key, head = row["id"], heads[i]
        try:
            report = validate_return(root, group, row, base, head, records[i])
            check_scope(root, group, row, base, head)
            if candidate:
                require(records[i] == records[i + len(heads)], "Rewritten return")
                require(returns.contains(head, candidate, cwd=root), "Missing worker ancestry")
                require(not git(root, "diff", "--name-only", head, candidate, "--", *row["scope"]),
                        "Worker paths changed")
            results[key] = report["owner"]
        except ValueError as exc:
            raise ValueError(f"{key} preserve original PR #{numbers[i+1]} and retest: {exc}") from exc
    return results


def check_scope(root, group, row, base, head):
    # Route the existing scope reader only to the disposable/local object store.
    from unittest.mock import patch
    with patch.object(runtime, "git", lambda *args: git(root, *args)):
        runtime.check_scope(group, row, base, head)


def observe(entries, base, fast, cost, permission, partial):
    """Fixture for annual_index.fresh. Never memoize reviews, rights or decisions."""
    by_number = {e["number"]: e for e in entries}
    empty = dict(pageInfo=dict(hasNextPage=False), nodes=[])

    def api(path, *args):
        if path != "graphql":
            cost["roles"] += 1
            return {"permission": permission}
        cost["pages"] += 1
        repo = dict(ref=dict(target=dict(oid=base)))
        for number in map(int, re.findall(r"p(\d+):pullRequest", args[-1])):
            entry = by_number[number]
            head = entry["head"]
            tip = dict(oid=head, statusCheckRollup={"contexts": empty})
            review = entry["review"]
            proof = dict(state="APPROVED" if review["verdict"] == "pass" else "DISMISSED",
                         author={"login": review["reviewer"]}, commit={"oid": review["head"]})
            repo[f"p{number}"] = dict(number=number, baseRefName="main", headRefOid=head,
                                        headRef=dict(target=tip), commits={"nodes": [{"commit": tip}]},
                                        mergeCommit=None, reviewThreads=empty,
                                        latestOpinionatedReviews=empty | {"nodes": [proof]})
        return dict(data=dict(repository=repo, rateLimit={"cost": 1}), errors=["partial"] if partial else [])

    require(len(entries) == len(by_number), "Duplicate submissions")
    for window in ([list(by_number)] if fast else [[n] for n in by_number]):
        for pr, roles in annual_index.fresh(returns.REPO, base, window, api, {}):
            review = pr["latestOpinionatedReviews"]["nodes"][0]
            require(roles.get(review["author"]["login"]) in ("write", "maintain", "admin"),
                    "Reconfirm independent reviewer permission")
            require(review["commit"]["oid"] == pr["headRefOid"], "Replay changed candidate")


def rehearsal(root, group, snapshot, fast=True, *, permission="write", partial=False, cost=None):
    if cost is None:
        cost = Counter()
    entries, base = snapshot["entries"], snapshot["base"]
    gate = group[-1]["id"]
    key, branch = gate, "fixture/" + gate
    try:
        require(snapshot["schema"] == "synthetic-rehearsal-v1", "Wrong fixture")
        require([e["id"] for e in entries] == [r["id"] for r in group], "Reconcile incomplete group")
        annual_schedule.shared_paths(group)
        pulls = {}
        for row, entry in zip(group, entries, strict=True):
            key, branch = row["id"], entry["branch"]
            require(branch == "fixture/" + key and len(entry["writers"]) == 1, "Resolve competing writers")
            require(entry["rights"] is True, "Obtain rights from source owner")
            require(entry["checks"] is True, "Repair failed check and retest")
            require(entry["environment"] == row["environment"], "Replay on the required device")
            require(entry["scope"] == row["scope"] and entry["inputs"] == row["inputs"],
                    "Restore canonical dependencies and scope")
            require(returns.SHA.fullmatch(entry["head"]), "Verify source head")
            if key != gate:
                require(snapshot["bundle"]["workers"].get(key) == [entry["number"], entry["head"]],
                        "Reconcile changed source on the original branch")
            pulls[key] = [SimpleNamespace(**entry)]
        require(runtime.bundle(group, base, pulls) == snapshot["bundle"], "Reconcile changed source or package")
        head = entries[-1]["head"]
        raw, = read_many(root, [f"{head}:{returns.path(gate)}"], fast, cost)
        data = validate_return(root, group, group[-1], base, head, raw)
        check_scope(root, group, group[-1], base, head)
        candidate = data["tested"]
        owners = inspect_workers(root, group, snapshot["bundle"], fast, cost, candidate=candidate)
        owners[gate] = data["owner"]
        for entry in entries:
            key, branch = entry["id"], entry["branch"]
            require(entry["writers"] == [owners[key]], "Check writer identity")
            review = entry["review"]
            require(review["reviewer"].strip().casefold() not in
                    {owner.strip().casefold() for owner in owners.values()}, "Request independent replay")
            finish.replay_record(review, key, entry["head"], owners[key])
        observe(entries, base, fast, cost, permission, partial)
        return dict(synthetic=True, result="consistent fixture", checked=list(owners), candidate=candidate)
    except ValueError as exc:
        repair = str(exc)
        if "Partial GitHub" in repair:
            repair = "Repeat the entire observation after restoring access"
        elif "Review evidence" in repair:
            repair = "Obtain independent replay of the exact current head"
        elif "Missing or invalid evidence" in repair:
            repair = "Restore complete local evidence and recheck the exact head"
        return dict(synthetic=True, result="hold", id=key, branch=branch, repair=repair)
