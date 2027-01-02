"""Offline, revision-scoped receipts. No code loading or network access from evidence."""

from hashlib import sha256
import json
import subprocess

if __package__:
    from . import register as reg, profiles
else:
    import register as reg
    import profiles

PRODUCTS = "trials/products/"
BASE = "d460619d3b59452c34334a6e7846a3cb313b80fb"
PREVIOUS = "a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8"
REPAIR = "0b1521e7ce6740aeac45c9090207a5701f830957"
HISTORICAL = "56fb5c3e4bfe45c35c89918524ae6843a1f24e35ca6ae42ea7e603d50f6dc9f6"
EXTENSIONS = ("rotation", "supplier", "lineage", "transients", "early")
check = reg.check


def variant(case, *, recorded=None):
    """Reviewed changed expectations, keyed by exact boundary, never by observed values."""
    key = case["id"]
    if key not in profiles.ROOTS:
        return case
    # A historical lookup must use the comparator recorded with the observation.
    selected = (recorded[key] if recorded is not None else
                profiles.identify(reg.ROOT, key, reg.HERE, reg.read(profiles.REVIEW)))
    if key == "EXP-0231" and selected == "fixed-placement":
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
    if key == "EXP-0232" and selected == "duplicate-reported":
        return dict(
            case,
            variant="duplicate-reported",
            expected=dict(case["expected"], reported_redundant=1),
            reference="Two equal lengths add one duplicate. Unequal lengths must conflict. The least squares optimum remains 32/3 with maximum residual 4/3 mm.",
        )
    historical = {"EXP-0231": "historical-interference", "EXP-0232": "historical-duplicate"}
    return dict(case, variant=selected if selected == historical[key] else "unqualified")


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
        # Explicit names keep a missing file in the boundary. A glob would lose it.
        if case["fixture"] == "step":
            paths.update({
                "tests/fixtures/step_replay/plate_100x60x6_h9.step",
                "tests/fixtures/step_replay/ambiguous_length_unit.step",
            })
    else:
        files = [f"trials/{suite}/run.py"]
        if suite in reg.TRIALS:
            files.append("trials/run.py")
        if suite in ("geometry", "thermal"):
            files.append(f"trials/{suite}/src.json")
        if case["id"] == "EXP-0243":
            files += ["trials/geometry/src.json", "trials/geometry/run.py"]
    if any(name.startswith("ai_service/assets/") for name in paths):
        paths.update({"ai_service/assets/__init__.py", "ai_service/assets/permissions.py"})
    if case.get("id") in {"EXP-0003", "EXP-0221"}:
        folder = "tests/fixtures/simready_manifest/"
        paths.add(folder + "policy.json")
        paths.update(folder + "owned_bearing/" + name for name in (
            "com.nvidia.simready.packaging.json",
            ".metadata/com.nvidia.simready.packaging.bom.json",
            ".metadata/com.nvidia.simready.root_usds.json",
            "simready_usd/owned_bearing.usda",
            "simready_usd/payloads/bearing.usda",
        ))
    if case.get("id") in profiles.ROOTS:
        paths.update(profiles.REQUIRED[case["id"]])
        files.extend(["profiles.py", profiles.REVIEW])
    if case.get("variant") == "fixed-placement":
        files.append("trials/products/mesh.py")
    if suite == "lineage":
        paths.add("cad_service/result_validity.py")
    if paths.intersection({"ai_service/solvers/jobs.py", "ai_service/solvers/domains.py"}):
        paths.update(f"ai_service/solvers/{name}.py" for name in
                     ("domains", "beam", "dynamics", "electrical", "fluids", "mechanics", "thermal"))
    if "src/DigitalTwin/SensorTelemetry.cpp" in paths:
        paths.add("src/DigitalTwin/SensorTelemetry.hpp")
    if "cad_service/main.py" in paths:
        # The route module imports these helpers before the selected example runs.
        # Keep missing inputs in the inventory so removal also blocks replay.
        paths.update(f"cad_service/{module}.py" for module in (
            "input_guard", "documents", "result_validity", "part_contract",
            "standard_parts", "plate", "bounds", "contact_classification",
            "assembly_report", "capability", "thread_records",
        ))
        paths.update(f"cad_kernel/{module}.py" for module in (
            "__init__", "constraints", "sketch", "errors",
        ))
    if "cad_service/documents.py" in paths:
        paths.update({"cad_service/family_records.py", "cad_service/material_trace.py"})
    if any(name.startswith("cad_service/") for name in paths):
        paths.add("cad_service/__init__.py")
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
                "ai_service/solvers/cases.py",
                "ai_service/solvers/jobs.py",
                "ai_service/solvers/service.py",
                "ai_service/solvers/benchmarks/__init__.py",
                "ai_service/solvers/benchmarks/fixtures.py",
                "ai_service/solvers/contracts.py",
                "ai_service/solvers/errors.py",
                "ai_service/solvers/units.py",
            }
        )
    if "ai_service/solvers/mechanics.py" in paths:
        paths.add("ai_service/solvers/dynamics.py")
    if paths.intersection({"ai_service/solvers/beam.py", "ai_service/solvers/dynamics.py",
                           "ai_service/solvers/thermal.py"}):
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
    variants = {k: c["variant"] for k, (_, c) in cases.items() if k in profiles.ROOTS}
    return dict(hashes=hashes, inputs=inputs, variants=variants)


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
    if key in profiles.ROOTS:
        chosen = case.get("variant")
        if chosen in (None, "unqualified") or now["variants"].get(key) != chosen:
            return "unqualified"
        old = prior.get("variants", {}).get(key)
        if old in ("fixed-placement", "duplicate-reported") and chosen.startswith("historical-"):
            return "regressed"
        if old != chosen:
            return "outdated"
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
    if "v2_digest" in pins[product]:
        archived = reg.HERE / PRODUCTS / "v2" / (product + ".json")
        check(reg.fingerprint(archived) == pins[product]["v2_digest"], "v2 digest " + product)
    archived = reg.HERE / PRODUCTS / "v3" / (product + ".json")
    if "v3_digest" in pins[product]:
        check(reg.fingerprint(archived) == pins[product]["v3_digest"], "v3 digest " + product)
    file = PRODUCTS + "v4/" + product + ".json"
    check(reg.fingerprint(reg.HERE / file) == pins[product]["digest"], "receipt digest " + product)
    for version in ("v5", "v6"):
        if version + "_digest" in pins[product]:
            file = f"{PRODUCTS}{version}/{product}.json"
            check(reg.fingerprint(reg.HERE / file) == pins[product][version + "_digest"],
                  version + " receipt digest " + product)
            check(pins[product][version + "_review"].strip(), version + " product review")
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
    for key, chosen in now["variants"].items():
        check(chosen != "unqualified", key + " unqualified source profile")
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
