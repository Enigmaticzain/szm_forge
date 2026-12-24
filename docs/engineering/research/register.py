"""Read canonical JSON, join prior evidence by repository and validate research relationships."""

from collections import Counter
from datetime import date
from urllib.parse import unquote
import ast
from hashlib import sha256
import json
import math
from pathlib import Path
import re

if __package__:
    from . import catalog
else:
    import catalog

ROOT, HERE = catalog.ROOT, catalog.HERE
PREFIX = HERE.relative_to(ROOT).as_posix()
ANNUAL = "ce7f4c73d78016b098160933a731eeb0299b0002"
BRANCH = "research/engineering-intelligence"
TYPES = "SRC ALG DAT MOD MAT FEA EXP SKL PRT REF LIC CAP".split()
COMMERCIAL = {
    "review": "REQUIRES REVIEW",
    "conditional": "CONDITIONAL USE",
    "research": "RESEARCH ONLY",
    "incompatible": "INCOMPATIBLE WITH THE PROPOSED USE",
}
REQUIRED = """name domain source version blob symbol docs tests capabilities limits method hardware
install dependencies maintenance license terms obligations commercial integration forge benefit
risks alternatives next verified maturity""".split()
SHA = re.compile("[a-f0-9]{40}")
UNITS = {
    "mm",
    "m",
    "mm^3",
    "N",
    "Pa",
    "1",
    "rad",
    "rpm",
    "N*m",
    "W",
    "m^3/s",
    "K",
    "s",
    "Hz",
    "um",
    "J",
}
check = catalog.require


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"), object_pairs_hook=catalog.unique)


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def valid_path(name):
    path = (ROOT / name).resolve()
    return path.is_relative_to(ROOT) and path.is_file() and not Path(name).is_absolute()


def required(row, fields):
    for field in fields:
        value = row.get(field)
        check(
            value
            and (
                not isinstance(value, str)
                or value.strip().lower() not in {"", "todo", "tbd", "...", "fixme", "placeholder"}
            ),
            f"{row.get('id')}.{field}",
        )


def check_result(case, receipt, machine=False):
    key = case["id"]
    required(case, ["negative", "expected", "command", "reference", "limits"])
    actual, expected = receipt["actual"], case["expected"]
    check(receipt["status"] == "pass" and receipt["duration_ns"] > 0, key)
    check(
        receipt["rejection"] == case["negative"] if machine else receipt["negative_passed"] is True,
        f"{key} negative",
    )
    check(actual.keys() == expected.keys(), f"{key} outputs")
    tol = case["tolerance"]
    check(type(tol) in (int, float) and 0 <= tol <= 0.001, f"{key} tolerance")
    if machine:
        check(
            case["units"].keys() == expected.keys() and set(case["units"].values()) <= UNITS,
            f"{key} units",
        )
        required(case, ["inputs", "scope", "formula", "reject", "complexity"])
    if "prototype" in receipt:
        wired = receipt["prototype"]
        check(wired.keys() == expected.keys() - {"intermediate_rpm"}, key + " prototype outputs")
        check(
            all(
                math.isclose(value, expected[name], rel_tol=tol, abs_tol=1e-12)
                for name, value in wired.items()
            ),
            key + " prototype",
        )
    for name, target in expected.items():
        value = actual[name]
        if isinstance(target, str):
            ok = target == value
        else:
            ok = (
                type(value) in (float, int)
                and type(target) in (float, int)
                and math.isfinite(value)
                and math.isclose(
                    value, target, rel_tol=tol if machine else 0, abs_tol=1e-12 if machine else tol
                )
            )
        check(ok, f"{key} observation {name}")


def legacy_sources(manifest, experiments):
    for add in read("registry/legacy.json"):
        rec = manifest["records"][add["legacy"]]
        src, terms = rec["source"], rec["license"]
        experiment = experiments[add["experiment"]]
        yield dict(
            add,
            name=rec["technology"],
            source=src["url"],
            symbol=src["symbol"],
            version=src["url"].split("/blob/")[1].split("/")[0],
            blob=src["git_blob"],
            license=terms["id"],
            terms=terms["url"],
            obligations=terms["conditions"],
            capabilities=rec["capabilities"],
            limits=rec["limits"],
            dependencies=rec["dependencies"],
            hardware="CPU, Python 3.12 on Linux x86-64",
            install="Use the research requirements.txt",
            tests=PREFIX + "/checks.py",
            maintenance="Frozen reference. Recheck release before adoption.",
            forge=experiment["forge"],
            method=experiment["reference"],
            integration=rec["example_boundary"],
            risks=rec["limits"],
            benefit=experiment["name"],
            required_inputs=rec["required_inputs"],
            outputs=rec["outputs"],
            links=[add["experiment"]],
        )


def license_record(source):
    """Decision scope is a proposed use. No rights flow from an adjacent package."""
    code = source["commercial"]
    status = COMMERCIAL[code]
    return dict(
        id=source["id"].replace("SRC-", "LIC-"),
        name=source["name"] + " use conditions",
        domain=source["domain"],
        license=source["license"],
        evidence=source["terms"],
        commercial=code,
        commercial_distribution=status,
        attribution=source["obligations"],
        development="RESEARCH ONLY",
        internal="RESEARCH ONLY",
        local_execution="Review package and transitive terms before installing.",
        modification=source["obligations"],
        extraction="REQUIRES REVIEW",
        static_linking="REQUIRES REVIEW",
        dynamic_linking="REQUIRES REVIEW",
        external_service="REQUIRES REVIEW",
        redistribution=source["obligations"],
        patent="Review explicit grant, exclusions and termination before shipping.",
        weights="REQUIRES REVIEW",
        data="REQUIRES REVIEW",
        training="REQUIRES REVIEW",
        derived_distribution="REQUIRES REVIEW",
        links=[source["id"]],
    )


def register():
    records, owners = {}, {}

    def insert(item):
        key = item["id"]
        check(key not in records, f"duplicate {key}")
        records[key] = item

    manifest = read("manifest.json")
    catalog.check(manifest)
    receipts = read("registry/receipts.json")
    fixtures = {
        n.name
        for n in ast.parse((HERE / "pilots.py").read_text()).body
        if isinstance(n, ast.FunctionDef)
    }
    check(
        set(receipts["hashes"])
        == {
            "pilots.py",
            "replay.py",
            "inspect_assets.py",
            "fixtures.json",
            "registry/experiments.json",
            "requirements.txt",
        },
        "receipt hashes",
    )
    for name, digest in receipts["hashes"].items():
        check(fingerprint(HERE / name) == digest, f"stale pilot evidence for {name}")
    for case in read("registry/experiments.json"):
        check(case["fixture"] in fixtures, "missing fixture")
        receipt = receipts["results"][case["id"]]
        check_result(case, receipt)
        insert(dict(case, receipt=receipt, kind="offline control", path=PREFIX + "/pilots.py"))
    check(set(records) == receipts["results"].keys(), "pilot receipts")
    lab = read("lab/receipts.json")
    for field, path in (
        ("fixture", HERE / "lab/machines.json"),
        ("runner", HERE / "lab/run.py"),
        ("solver", ROOT / "ai_service/solvers/mechanics.py"),
    ):
        check(fingerprint(path) == lab[field + "_sha256"], f"stale machine {field}")
    for case, receipt in zip(read("lab/machines.json"), lab["results"], strict=True):
        check(case["experiment"] == receipt["experiment"], case["id"])
        check_result(case, receipt, True)
        check(bool(case.get("prototype")) == ("prototype" in receipt), "prototype result")
        for variant in case.get("variants", []):
            outcome = receipt["variants"][variant["name"]]
            check_result(dict(case, expected=variant["expected"]), dict(receipt, **outcome), True)
        insert(dict(case, links=[case["experiment"]], path=PREFIX + "/lab/run.py"))
        exp = dict(
            case,
            id=case["experiment"],
            links=[case["id"]],
            receipt=receipt,
            path=PREFIX + "/lab/run.py",
            kind="machine reference",
        )
        if "prototype" in receipt:
            exp["prototype"] = "PRT-0108"
        insert(exp)
    for row in list(records.values()):
        if row["id"].startswith("EXP-") and row.get("prototype"):
            insert(
                dict(
                    id=row["prototype"],
                    name=row["name"] + " comparison",
                    domain=row["domain"],
                    links=[row["id"]],
                    path=row["path"],
                    forge=row["forge"],
                    command=row["command"],
                    limits=row["limits"],
                    evidence=row["id"],
                )
            )
            row["links"].append(row["prototype"])
    for item in legacy_sources(manifest, records):
        insert(item)
    for name in ["design", "numerics", "tooling", "resources", "features", "capabilities"]:
        for item in read(f"registry/{name}.json"):
            insert(item)
    for row in list(records.values()):
        if not row["id"].startswith("SRC-"):
            continue
        required(row, REQUIRED)
        repo = row["source"].split("/blob/")[0]
        check(repo.lower() not in owners, f"duplicate repository {repo}")
        owners[repo.lower()] = row
        row["repository"] = repo
        row["platform"] = row["hardware"]
        row["official"] = repo
        row["attribution"] = row.get("attribution") or row["obligations"]
        check(row["commercial"] in COMMERCIAL, row["id"])
        lic = license_record(row)
        insert(lic)
        row.setdefault("links", []).append(lic["id"])
    # Older file pins remain provenance. A prior inventory does not upgrade maturity.
    for item in read("registry/leads.json"):
        if item.get("repository", "").lower() in owners:
            owners[item["repository"].lower()]["prior_inventory"] = item
        else:
            insert(item)
    validate(records)
    return records


def validate(records):
    repos = set()
    for key, row in records.items():
        kind = key.split("-")[0]
        check(kind in TYPES and re.fullmatch(r"[A-Z]{3}-[0-9]{4}", key) and key == row["id"], key)
        required(row, ["name", "domain"])
        if "experiment" in row:
            check(
                row["experiment"] in records and row["experiment"].startswith("EXP-"),
                key + " experiment",
            )
        check(row["domain"] in list("ABCDEFGHIJKLM"), f"{key} domain")
        links = row.get("links", [])
        check(len(links) == len(set(links)) and set(links) <= records.keys(), f"{key} links")
        for path in row.get("forge", []) + ([row["path"]] if "path" in row else []):
            check(valid_path(path), f"{key} path {path}")
        if "verified" in row:
            check(date.fromisoformat(row["verified"]) <= date.today(), key)
        if "commercial" in row:
            check(row["commercial"] in COMMERCIAL, f"{key} permission")
        if kind == "SRC":
            repo = row["repository"].lower().removesuffix(".git").rstrip("/")
            check(repo not in repos, f"duplicate repository {repo}")
            repos.add(repo)
            level = row["maturity"]
            check(level in {"R0", "R1", "R2", "R3", "R4", "R5"}, f"{key} maturity")
            if level != "R0":
                required(row, REQUIRED + ["attribution"])
                check(SHA.fullmatch(row["blob"]) and SHA.fullmatch(row["version"]), f"{key} hash")
                pin = row["repository"] + "/blob/" + row["version"] + "/"
                check(
                    re.fullmatch(r"https://github.com/[^/]+/[^/]+", row["repository"]),
                    key + " repository",
                )
                check(row["source"].startswith(pin) and row["terms"].startswith(pin), f"{key} pin")
                check(row["capabilities"] and isinstance(row["capabilities"], list), key)
                check(row["id"].replace("SRC-", "LIC-") in links, key + " license link")
                for field in ["required_inputs", "outputs"]:
                    check(row.get(field) and isinstance(row[field], dict), key + " " + field)
                    for spec in row[field].values():
                        check(
                            spec.get("type")
                            and spec["unit"]
                            in UNITS | catalog.UNITS | {"deg", "K/s", "rad/s", "byte"},
                            key + " port units",
                        )
                if level >= "R3":
                    check(
                        row.get("experiment") in links and row["experiment"].startswith("EXP-"), key
                    )
                if level >= "R4":
                    check(any(ref.startswith("PRT-") for ref in links), key)
                if level == "R5":
                    required(row, ["independent_review", "validity"])
        if kind == "MOD" or row.get("maturity") == "R0":
            check(
                row.get("commercial") in {"review", "incompatible", "research"},
                key + " unassessed rights",
            )
            check(SHA.fullmatch(row["revision"]) and row["origin"], f"{key} lead")
        if kind == "ALG":
            required(row, ["formula", "units", "limits", "complexity", "experiment"])
            check(key in records[row["experiment"]]["links"], key + " reverse link")
        if kind == "FEA":
            required(
                row,
                [
                    "evidence",
                    "blob",
                    "forge",
                    "inputs",
                    "outputs",
                    "acceptance",
                    "limits",
                    "verified",
                ],
            )
            check(
                SHA.fullmatch(row["blob"]) and re.search(r"/blob/[a-f0-9]{40}/", row["evidence"]),
                key,
            )
        if kind == "DAT":
            required(row, ["rights", "limits"])
            check(row.get("url") or row.get("path") or row.get("source"), key)
            if "source" in row:
                required(row, ["terms", "license", "blob", "verified", "method"])
                check(
                    SHA.fullmatch(row["blob"]) and re.search(r"/blob/[a-f0-9]{40}/", row["source"]),
                    key,
                )
        if kind == "EXP":
            check_result(row, row["receipt"], "machine" in row)
        if kind == "SKL":
            data = (ROOT / row["path"]).read_text()
            check(
                data.startswith("---\nname: " + Path(row["path"]).parent.name + "\n")
                and "description: " in data.split("---")[1]
                and key in data
                and len(data) > 700,
                f"{key} skill",
            )
        if kind == "LIC":
            required(row, ["evidence", "attribution", "commercial_distribution"])
            check(row == license_record(records[key.replace("LIC-", "SRC-")]), key + " decision")
        if kind == "PRT":
            required(row, ["path", "evidence", "limits", "command"])
            check(row["evidence"] in links and row["evidence"].startswith("EXP-"), key)
            check(records[row["evidence"]].get("prototype") == key, key + " prototype link")
        if kind == "CAP":
            required(row, ["approach", "gaps", "alternative", "complexity", "assignments", "links"])
            check(any(i.startswith("SRC-") for i in links), key)
            check(len(set(row["assignments"])) == len(row["assignments"]), key + " duplicate task")
            check(all(re.fullmatch(r"[1-9]\d*B?\.\d{3}", t) for t in row["assignments"]), key)


def resolve(records, cap):
    """Expand only outbound evidence edges. Keep the packet scoped to this capability."""
    seen, queue = set(), [cap]
    while queue:
        key = queue.pop()
        if key in seen:
            continue
        seen.add(key)
        queue.extend(records[key].get("links", []))
    return sorted(seen - {cap})


def stats(records):
    counts = Counter(k.split("-")[0] for k in records)
    levels = Counter(v["maturity"] for k, v in records.items() if k.startswith("SRC-"))
    return {
        "kinds": dict(sorted(counts.items())),
        "repositories": {f"R{i}": levels[f"R{i}"] for i in range(6)},
    }


def audit(directory=HERE):
    """Bound text artifacts and catch common mistakes in local evidence links."""
    secret = re.compile(
        r"(?:gh[pousr]_|github_pat_|hf_)[A-Za-z0-9_]{24,}|"
        r"AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    )
    for path in directory.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        check(path.stat().st_size <= 512 * 1024, f"large file {path}")
        text = path.read_text(encoding="utf-8")
        check(not secret.search(text), f"possible secret {path}")
        if path.suffix == ".md":
            for url in re.findall(r"\]\(([^)\n]+)\)", text):
                if url.startswith(("https://", "#")):
                    continue
                target = (path.parent / unquote(url.split("#")[0])).resolve()
                check(target.is_relative_to(ROOT) and target.exists(), f"{path} link {url}")
