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
ANNUAL = "d396f27d51d3c5d6165ee61451f1bbeca435b36c"
SOURCE_ALIASES = {"SRC-1019": "SRC-0302"}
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
    "m^3",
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
    "mm/min",
    "rad/s",
    "rad/s^2",
    "m/s^2",
    "m/s",
    "m^2/s^2",
    "1/s",
    "m^2/s",
    "mm^2",
    "byte",
    "1/s^2",
    "N/m",
    "J/kg",
    "um",
    "J",
}
PORT_UNITS = UNITS | catalog.UNITS | {"deg", "K/s"}
check = catalog.require


def valid_port(spec):
    return (isinstance(spec, dict) and bool(spec.get("type")) and "unit" in spec
            and isinstance(spec["unit"], (str, type(None))) and spec["unit"] in PORT_UNITS)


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
        if key == "EXP-0299" and name == "delta":
            ok = ok and 0 <= value <= 1e-10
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


TRIALS = ("geometry", "thermal", "assets", "mechanics", "verification")


def evidence_module():
    if __package__:
        from . import evidence
    else:
        import evidence
    return evidence


def trial_cases(recorded=None):
    for name in TRIALS:
        for case in read(f"trials/{name}/cases.json"):
            yield name, evidence_module().variant(case, recorded=recorded)


def trial_hashes(reference=None):
    keys = {
        "requirements.txt",
        "trials/run.py",
        "trials/geometry/src.json",
        "trials/thermal/src.json",
    }
    for suite in TRIALS:
        keys.update(f"trials/{suite}/{filename}" for filename in ("cases.json", "run.py"))
    paths = {PREFIX + "/" + name for name in keys}
    variants = reference["variants"] if reference is not None else None
    paths.update(path for _, case in trial_cases(variants) for path in case["forge"])
    return {
        path: (reference["hashes"][path]
               if reference is not None and not path.startswith(PREFIX + "/")
               else fingerprint(ROOT / path))
        for path in sorted(paths)
    }


def load_trials(product=None, *, reference_only=False):
    ev = evidence_module()
    product = product or ev.select()
    data = read("trials/receipts.json")
    # Reference metadata must not read missing live product files as historical evidence.
    hashes = trial_hashes(product if reference_only else None)
    ev.historical_inputs(data, hashes, product)
    for suite in TRIALS:
        for prior in read("trials/" + suite + "/cases.json"):
            check_result(prior, data["results"][prior["id"]])
    cases = []
    for suite, case in trial_cases(product["variants"] if reference_only else None):
        key = case["id"]
        required(case, ["architecture", "inputs", "formula", "fixture", "forge", "units", "links"])
        check(
            case["command"] == "python -B -m docs.engineering.research.trials.run " + key,
            key + " command",
        )
        check(
            case["units"].keys() == case["expected"].keys()
            and set(case["units"].values()) <= UNITS | catalog.UNITS | {"byte", "mm^2"},
            key + " trial units",
        )
        receipt = product["results"][key]
        check_result(case, receipt)
        cases.append(
            dict(
                case,
                receipt=receipt,
                kind="research trial",
                path=PREFIX + f"/trials/{suite}/run.py",
            )
        )
    check({x["id"] for x in cases} == data["results"].keys(), "trial coverage")
    for suite in ev.EXTENSIONS:
        for row in read(f"trials/{suite}/cases.json"):
            key = row["id"]
            required(
                row, ["architecture", "inputs", "formula", "forge", "units", "links", "fixture"]
            )
            check(
                row["command"] == "python -B -m docs.engineering.research.trials.revalidate " + key,
                key + " command",
            )
            check(
                row["units"].keys() == row["expected"].keys()
                and set(row["units"].values()) <= UNITS | catalog.UNITS,
                key + " units",
            )
            cases.append(
                dict(
                    row,
                    receipt=product["results"][key],
                    kind="research trial",
                    path=PREFIX + f"/trials/{suite}/run.py",
                )
            )
    return cases


def register(*, reference=None):
    """Use strict live evidence by default. Reference mode returns metadata without results."""
    records, owners = {}, {}
    ev = evidence_module()
    if reference is None:
        product = ev.select()
    else:
        check(fingerprint(HERE / "trials/receipts.json") == ev.HISTORICAL, "historical trials changed")
        product = ev.approved(reference)
        for name, digest in product["hashes"].items():
            if name.startswith(PREFIX + "/"):
                check(fingerprint(ROOT / name) == digest, "changed research input " + name)

    def insert(item):
        key = item["id"]
        check(key not in records, f"duplicate {key}")
        if key.startswith("EXP-"):
            item["receipt"] = product["results"][key]
            item["evidence_product"] = product["product"]
        records[key] = item

    manifest = read("manifest.json")
    catalog.check(manifest)
    receipts = read("registry/receipts.json")
    fixtures = {
        n.name
        for n in ast.parse((HERE / "pilots.py").read_text(encoding="utf-8")).body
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
        # The immutable pilot receipt records the original STEP reader. Its
        # replacement must match the separately pinned, replayed product receipt.
        if name == "replay.py":
            digest = product["hashes"][PREFIX + "/" + name]
        check(fingerprint(HERE / name) == digest, f"stale pilot evidence for {name}")
    for case in read("registry/experiments.json"):
        check(case["fixture"] in fixtures, "missing fixture")
        receipt = receipts["results"][case["id"]]
        check_result(case, receipt)
        insert(dict(case, receipt=receipt, kind="offline control", path=PREFIX + "/pilots.py"))
    check(set(records) == receipts["results"].keys(), "pilot receipts")
    lab = read("lab/receipts.json")
    check(
        fingerprint(HERE / "lab/receipts.json")
        == "6f486381129e5c91e2f59238c17bd65d0ef6fe03a7d3162a1cbf5bea52dbbd61",
        "historical lab drift",
    )
    check(
        fingerprint(HERE / "registry/receipts.json")
        == "429d161d8a5f2b7cfc637806c267bbd636d4a377a2e8674d301577f44341b9e5",
        "historical pilot drift",
    )
    check(fingerprint(HERE / "lab/machines.json") == lab["fixture_sha256"], "stale machine fixture")
    if reference is None:
        for path in (PREFIX + "/lab/run.py", "ai_service/solvers/mechanics.py"):
            check(fingerprint(ROOT / path) == product["hashes"][path], "stale machine runner or solver")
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
    for row in load_trials(product, reference_only=reference is not None):
        insert(row)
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
    if __package__:
        from .knowledge.admission import admit
    else:
        from knowledge.admission import admit
    for binding in read("knowledge/bindings.json"):
        check(re.fullmatch(r"W[0-9]{2}-[0-9]{2}", binding["case"]), "case binding")
        insert(admit(read("knowledge/rehearsal/" + binding["case"] + ".json"), binding))
    for item in read("knowledge/references.json"):
        insert(item)
    for item in legacy_sources(manifest, records):
        insert(item)
    for table in (
        "geometry/src",
        "thermal/src",
        "thermal/algorithms",
        "mechanics/algorithms",
        "assets/datasets",
        "verification/algorithms",
        "rotation/algorithms",
        "rotation/src",
        "lineage/algorithms",
        "lineage/src",
        "supplier/algorithms",
        "supplier/datasets",
        "transients/algorithms",
        "discovery/src",
        "discovery/features",
        "early/src",
        "early/algorithms",
        "early/external",
    ):
        for item in read("trials/" + table + ".json"):
            insert(item)
    for name in [
        "design",
        "numerics",
        "tooling",
        "resources",
        "features",
        "capabilities",
        "expansion",
    ]:
        for item in read(f"registry/{name}.json"):
            if name == "numerics" and item["id"] == "SRC-0202":
                records[item["id"]]["supersedes"] = item
            else:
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
    screens = read("registry/screens.json")
    for item in read("registry/leads.json"):
        key = item["id"]
        if key in screens:
            screen = screens.pop(key)
            check(screen["revision"] == item["revision"], key + " changed lead")
            item = dict(item, **screen, maturity="R1")
            check_screen(item)
        if key in SOURCE_ALIASES:
            check(
                item["alias_of"] == SOURCE_ALIASES[key]
                and item["github_repository_id"] == 540033828,
                key,
            )
            records[SOURCE_ALIASES[key]]["redirected_inventory"] = item
            continue
        if item.get("repository", "").lower() in owners:
            owners[item["repository"].lower()]["prior_inventory"] = item
        else:
            insert(item)
    check(not screens, "orphaned screen")
    validate(records, recorded=product["hashes"] if reference is not None else {})
    if reference is not None:
        for row in records.values():
            row.pop("receipt", None)
    return records


def check_screen(row):
    key = row["id"]
    required(row, "docs terms docs_blob terms_blob license maintenance tree next verified".split())
    check(
        1 <= row["week"] <= 52 and date.fromisoformat(row["verified"]) <= date.today(),
        key + " screening",
    )
    pin = row["repository"] + "/blob/" + row["revision"] + "/"
    for field in ("docs", "terms"):
        check(row[field].startswith(pin) and SHA.fullmatch(row[field + "_blob"]), key + " " + field)
    check(SHA.fullmatch(row["tree"]), key + " tree")


def validate(records, *, recorded=()):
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
            historical = path in recorded and not path.startswith(PREFIX + "/")
            check(historical or valid_path(path), f"{key} path {path}")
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
            if level == "R1":
                check_screen(row)
            if level >= "R2":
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
                            valid_port(spec),
                            key + " port units",
                        )
                if "test_blob" in row:
                    check(
                        row["tests"].startswith(pin) and SHA.fullmatch(row["test_blob"]),
                        key + " test pin",
                    )
                if level >= "R3":
                    check(
                        row.get("experiment") in links and row["experiment"].startswith("EXP-"), key
                    )
                if level >= "R4":
                    required(row, ["demonstration_scope", "test_blob", "terms_blob"])
                    experiment = records[row["experiment"]]
                    proto = experiment.get("prototype")
                    check(
                        key in experiment["links"]
                        and proto in links
                        and records[proto]["evidence"] == row["experiment"],
                        key + " demonstration",
                    )
                    for field in ("test_blob", "terms_blob"):
                        check(SHA.fullmatch(row[field]), key + " " + field)
                    check(row["tests"].startswith(pin), key + " test pin")
                if level == "R5":
                    required(row, ["independent_review", "validity"])
        if kind == "MOD" or row.get("maturity") in {"R0", "R1"}:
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
            if key in {"DAT-0004", "DAT-0020"}:
                supplier = "SRC-1099" if key == "DAT-0004" else "SRC-1098"
                check(
                    row["manifest"] == "trials/assets/dependencies.json"
                    and fingerprint(HERE / row["manifest"]) == row["manifest_sha256"]
                    and fingerprint(HERE / "trials/assets/dependencies.py") == row["inspector_sha256"]
                    and read(row["manifest"])[key]["pin"] == row["version"]
                    and row["provider_id"] == supplier
                    and records[supplier]["revision"] == row["version"]
                    and records[supplier]["terms"] == row["terms"]
                    and records[supplier]["terms_blob"] == row["terms_blob"]
                    and row["source"].startswith(
                        records[supplier]["repository"] + "/blob/" + row["version"] + "/"
                    ),
                    key + " supplier manifest",
                )
            if key in {"DAT-0004", "DAT-0009", "DAT-0010", "DAT-0011", "DAT-0020"}:
                check(row["asset_level"] is None, key + " unverified asset")
                if key in {"DAT-0004", "DAT-0009", "DAT-0020"}:
                    check(
                        set(row["eligibility"])
                        == {
                            "visual",
                            "dimensionally_verified",
                            "simulation_ready",
                            "physically_validated",
                        }
                        and all(x is None for x in row["eligibility"].values()),
                        key + " unresolved qualification",
                    )
                if key == "DAT-0009":
                    check(
                        row["pending"]
                        and row["prior_packaging"]["independently_reproduced"] is False,
                        key + " unverified supplier",
                    )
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
            data = (ROOT / row["path"]).read_text(encoding="utf-8")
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
            required(row, ["approach", "gaps", "alternative", "complexity", "links"])
            check(any(i.startswith("SRC-") for i in links), key)
            check(
                isinstance(row["assignments"], list)
                and (row.get("case_only") is True) == (not row["assignments"]),
                key + " assignment scope",
            )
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
