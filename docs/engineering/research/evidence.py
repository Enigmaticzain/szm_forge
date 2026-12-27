"""Offline, revision-scoped receipts. No code loading or network access from evidence."""

from hashlib import sha256
import json
import subprocess

if __package__:
    from . import register as reg
else:
    import register as reg

PRODUCTS = "trials/products/"
BASE = "d460619d3b59452c34334a6e7846a3cb313b80fb"
PREVIOUS = "a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8"
REPAIR = "0b1521e7ce6740aeac45c9090207a5701f830957"
PROFILE = "18b351c34fc9fd627077d7bd495280ddff8e024d79ad202362e6babd52bc9cf9"
CONSTRAINTS = "11ec52f9d79294e067077da72007ab993294d185e026426e0d9b0c79c1693a92"
HISTORICAL = "56fb5c3e4bfe45c35c89918524ae6843a1f24e35ca6ae42ea7e603d50f6dc9f6"
EXTENSIONS = ("rotation", "supplier", "lineage", "transients")
check = reg.check


def variant(case):
    """Reviewed changed expectations, keyed by exact boundary, never by observed values."""
    if (
        case["id"] == "EXP-0231"
        and reg.valid_path("cad_service/standard_parts.py")
        and reg.fingerprint(reg.ROOT / "cad_service/standard_parts.py") == PROFILE
    ):
        return dict(
            case,
            variant="fixed-placement",
            expected=dict.fromkeys(case["expected"], 0.0),
            inputs=dict(case["inputs"], phases=128),
            tolerance=1e-10,
            negative="Replay the old rotated center. Require overlap above 10 mm² and reject an asserted clearance guarantee.",
            reference="Sample pitch centers at (80,0) and (79,0) mm. Compare 64 to 128 phases for the even pair and 128 for the odd pair.",
            limits="Only sampled material intersections for these two profiles. No continuous clearance, fillet or strength claim.",
        )
    if (
        case["id"] == "EXP-0232"
        and reg.valid_path("cad_kernel/constraints.py")
        and reg.fingerprint(reg.ROOT / "cad_kernel/constraints.py") == CONSTRAINTS
    ):
        return dict(
            case,
            variant="duplicate-reported",
            expected=dict(case["expected"], reported_redundant=1),
            reference="Two equal lengths add one duplicate. Unequal lengths must conflict. The least squares optimum remains 32/3 with maximum residual 4/3 mm.",
        )
    return case


def definitions():
    out = {}
    for case in reg.read("registry/experiments.json"):
        out[case["id"]] = ("pilots", case)
    for case in reg.read("lab/machines.json"):
        out[case["experiment"]] = ("lab", case)
    for suite in (*reg.TRIALS, *EXTENSIONS):
        for case in reg.read(f"trials/{suite}/cases.json"):
            key = case["id"]
            check(key not in out, key + " duplicate case")
            out[key] = (suite, variant(case))
    return out


def dependencies(suite, case):
    paths = set(case["forge"])
    if suite == "lab":
        files = ["lab/run.py"]
        paths.add("ai_service/solvers/mechanics.py")
    elif suite == "pilots":
        files = ["pilots.py", "replay.py", "inspect_assets.py", "fixtures.json"]
    else:
        files = [f"trials/{suite}/run.py"]
        if suite in reg.TRIALS:
            files.append("trials/run.py")
        if suite in ("geometry", "thermal"):
            files.append(f"trials/{suite}/src.json")
        if case["id"] == "EXP-0243":
            files += ["trials/geometry/src.json", "trials/geometry/run.py"]
    if case.get("variant") == "fixed-placement":
        files.append("trials/products/mesh.py")
    if suite == "lineage":
        paths.add("cad_service/result_validity.py")
    if "ai_service/solvers/jobs.py" in paths:
        paths.add("ai_service/solvers/domains.py")
        paths.update({"ai_service/solvers/contracts.py", "ai_service/solvers/service.py"})
    if "src/DigitalTwin/SensorTelemetry.cpp" in paths:
        paths.add("src/DigitalTwin/SensorTelemetry.hpp")
    if "cad_service/main.py" in paths:
        paths.update(
            {
                "cad_service/documents.py",
                "cad_service/result_validity.py",
                "cad_service/part_contract.py",
                "cad_service/standard_parts.py",
            }
        )
    if "cad_service/documents.py" in paths and reg.valid_path("cad_service/family_records.py"):
        paths.add("cad_service/family_records.py")
    if "cad_service/part_contract.py" in paths:
        paths.add("cad_service/result_validity.py")
    if paths.intersection(
        {
            "cad_service/result_validity.py",
            "cad_service/assembly_report.py",
            "cad_service/documents.py",
        }
    ):
        for module in ("bom_validation", "measurement_validation"):
            path = f"cad_service/{module}.py"
            if reg.valid_path(path):
                paths.add(path)
    if any(name.startswith("ai_service/solvers/") for name in paths):
        # Newer registries validate results through cross-domain physics checks.
        if reg.valid_path("ai_service/solvers/integrity.py"):
            paths.update(
                f"ai_service/solvers/{module}.py"
                for module in (
                    "integrity",
                    "beam",
                    "dynamics",
                    "electrical",
                    "fluids",
                    "mechanics",
                    "thermal",
                )
            )
        paths.update(
            {
                "ai_service/solvers/__init__.py",
                "ai_service/solvers/registry.py",
                "ai_service/solvers/contracts.py",
                "ai_service/solvers/errors.py",
                "ai_service/solvers/units.py",
            }
        )
    if paths.intersection({"ai_service/solvers/beam.py", "ai_service/solvers/dynamics.py"}):
        paths.add("ai_service/solvers/linalg.py")
    files += [
        "trials/environment.py",
        "requirements.txt",
        "trials/revalidate.py",
        "trials/environment.json",
        "evidence.py",
    ]
    paths.update(reg.PREFIX + "/" + path for path in files)
    return sorted(paths)


def inventory(cases):
    hashes = {}
    inputs = {}
    for key, (suite, case) in cases.items():
        names = dependencies(suite, case)
        for name in names:
            if name not in hashes:
                hashes[name] = reg.fingerprint(reg.ROOT / name) if reg.valid_path(name) else None
        # Bind a case to its own definition and paths. Editing an unrelated case
        # in the same JSON array must not make a prior numerical observation stale.
        values = [suite, case, [(name, hashes[name]) for name in names]]
        inputs[key] = sha256(
            json.dumps(values, sort_keys=True, allow_nan=False).encode()
        ).hexdigest()
    return dict(hashes=hashes, inputs=inputs)


def verify_product(product, hashes):
    """Require exact tracked contents, including for a fresh incremental capture."""
    check(reg.SHA.fullmatch(product), "full product revision required")
    names = [name for name in hashes if not name.startswith(reg.PREFIX + "/")]
    for name in names:
        check(reg.valid_path(name), name + " absent")
        pin = subprocess.check_output(["git", "show", product + ":" + name], cwd=reg.ROOT)
        check(sha256(pin).hexdigest() == hashes[name], name + " differs from claimed product")


def outcome(key, case, receipt):
    reg.check_result(dict(case, id=key), receipt, "machine" in case)
    if "machine" in case:
        check(bool(case.get("prototype")) == ("prototype" in receipt), key + " bridge")
        variants = case.get("variants", [])
        check(set(receipt.get("variants", {})) == {v["name"] for v in variants}, key + " variants")
        for v in variants:
            result = receipt["variants"][v["name"]]
            check(("prototype" in result) == ("prototype" in receipt), key + " variant bridge")
            reg.check_result(
                dict(case, id=key, expected=v["expected"]), dict(receipt, **result), True
            )


def classify(key, suite, case, now, prior):
    missing = [p for p in dependencies(suite, case) if now["hashes"].get(p) is None]
    if missing:
        return "incompatible"
    if prior.get("inputs", {}).get(key) != now["inputs"][key]:
        return "outdated"
    result = prior.get("results", {}).get(key, {})
    if result.get("status") in ("unavailable", "incompatible"):
        return result["status"]
    try:
        outcome(key, case, result)
    except (ValueError, TypeError, KeyError, OverflowError):
        return "failed"
    return "valid"


def approved(product):
    pins = reg.read(PRODUCTS + "index.json")
    check(reg.SHA.fullmatch(product) and product in pins, "unreviewed revision")
    if "prior_digest" in pins[product]:
        archived = reg.HERE / PRODUCTS / (product + ".json")
        check(
            reg.fingerprint(archived) == pins[product]["prior_digest"],
            "prior receipt digest " + product,
        )
    file = PRODUCTS + "v2/" + product + ".json"
    check(reg.fingerprint(reg.HERE / file) == pins[product]["digest"], "receipt digest " + product)
    row = reg.read(file)
    check(row["product"] == product and pins[product]["review"].strip(), "product review")
    return row


def select():
    check(
        reg.fingerprint(reg.HERE / "trials/receipts.json") == HISTORICAL,
        "historical trials changed",
    )
    cases = definitions()
    now = inventory(cases)
    for product in reg.read(PRODUCTS + "index.json"):
        prior = approved(product)
        if prior["hashes"] != now["hashes"] or prior["inputs"] != now["inputs"]:
            continue
        check(prior["results"].keys() == cases.keys(), "missing product evidence")
        for k, (suite, case) in cases.items():
            check(
                classify(k, suite, case, now, prior) == "valid",
                k + " invalid result for " + product,
            )
        return prior
    raise ValueError(
        "trial runner or boundary drift. Inspect trials.revalidate --status against a reviewed product"
    )


def historical_inputs(data, live, approved_product):
    # The 16 original trials remain independently verifiable. Only reviewed product
    # paths and versioned runners may differ. The archived input manifest
    # remains immutable, including the hashes of both original runners.
    runners = {reg.PREFIX + "/trials/" + name for name in ("run.py", "assets/run.py")}
    check(data["hashes"].keys() == live.keys(), "trial runner or boundary drift")
    for path, digest in live.items():
        if data["hashes"][path] != digest:
            check(
                (not path.startswith(reg.PREFIX + "/") or path in runners)
                and digest
                and approved_product["hashes"].get(path) == digest,
                "unreviewed drift " + path,
            )
