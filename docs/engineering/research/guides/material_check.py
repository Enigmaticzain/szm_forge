"""Read-only graphite observation and proposed comparison controls. No material writes."""

import json
import math
import subprocess
from pathlib import Path

from cad_service.material_trace import material_snapshot
from docs.engineering.research import replay

HERE = Path(__file__).resolve().parent
SAME = (
    "identity",
    "composition",
    "specification",
    "grade",
    "process",
    "direction",
    "environment",
    "property",
    "method",
    "unit",
    "temperature_K",
    "pressure_Pa",
)


def graphite_point():
    data = json.loads((HERE.parent / "manifest.json").read_text())
    row = data["records"]["EIL-MAT-001"]
    source, fit = row["source"], row["validity"]
    blob = subprocess.check_output(["git", "hash-object", str(replay.GRAPHITE)], text=True).strip()
    if blob != source["git_blob"] or fit["tested_pressure_Pa"] != 101325:
        raise ValueError("review changed source or state before replay")
    if (replay.ct.__version__, row["outputs"]["cp"]["unit"]) != ("3.2.0", "J/(kg*K)"):
        raise ValueError("review changed dependency or heat capacity unit")
    observed = replay.graphite(300.0)
    return {
        "reference": "EIL-MAT-001",
        "identity": source["symbol"],
        "composition": "C:1 (atom count)",
        "specification": None,
        "grade": None,
        "process": None,
        "direction": None,
        "environment": None,
        "pressure_Pa": fit["tested_pressure_Pa"],
        "temperature_K": observed["temperature_K"],
        "fit_K": fit["temperature_K_inclusive"],
        "property": fit["property"],
        "method": "NASA7 via Cantera 3.2.0",
        "value": observed["cp_J_kg_K"],
        "unit": row["outputs"]["cp"]["unit"],
        "uncertainty": fit["uncertainty"],
        "confidence": "replayed fit",
        "source": source["url"],
        "revision": blob,
        "software_license": row["license"]["id"],
        "data_license": None,
    }


def positive(value):
    return type(value) in (float, int) and math.isfinite(value) and value > 0


def blocks(point, request, reviews):
    """Compare one normalized cp point with a requested state. Never pool values."""
    reasons = [k for k in SAME if not point.get(k) or point[k] != request.get(k)]
    t = point.get("temperature_K")
    fit = point.get("fit_K")
    if not (
        positive(t)
        and isinstance(fit, list)
        and len(fit) == 2
        and all(map(positive, fit))
        and fit[0] <= t <= fit[1]
    ):
        reasons.append("outside or missing fit")
    for key in ("pressure_Pa", "value"):
        if not positive(point.get(key)):
            reasons.append("invalid " + key)
    if (point.get("property"), point.get("unit")) != (
        "specific_heat_at_constant_pressure",
        "J/(kg*K)",
    ):
        reasons.append("unsupported property or unit")
    key = (point.get("source"), point.get("revision"), point.get("data_license"), "compare")
    if not all(key) or key not in reviews:
        reasons.append("rights")
    return reasons


def audit():
    point = graphite_point()
    reasons = blocks(point, point, set())
    if set(reasons) != {"grade", "specification", "process", "direction", "environment", "rights"}:
        raise AssertionError(reasons)
    if not math.isclose(point["value"], 715.32491345, abs_tol=1e-6, rel_tol=0):
        raise AssertionError("check EIL-MAT-001 reference")

    # Abstract labels only. This is a software test, with no actual material or grant.
    fake = {k: "fixture" for k in SAME}
    fake.update(
        property="specific_heat_at_constant_pressure",
        unit="J/(kg*K)",
        value=1.0,
        temperature_K=300,
        pressure_Pa=101325,
        fit_K=[280, 320],
        source="fixture",
        revision="A",
        data_license="fixture-only",
        grade="G1",
        process=["step1", "step2"],
    )
    reviews = {("fixture", "A", "fixture-only", "compare")}
    if blocks(fake, fake, reviews):
        raise AssertionError("matching fixture")
    changes = [
        ({"grade": None}, "grade"),
        ({"grade": "G2"}, "grade"),
        ({"process": None}, "process"),
        ({"process": ["step2", "step1"]}, "process"),
        ({"temperature_K": 310}, "temperature_K"),
        ({"temperature_K": 321}, "outside or missing fit"),
        ({"fit_K": None}, "outside or missing fit"),
        ({"revision": "B"}, "rights"),
        ({"data_license": None}, "rights"),
        ({"pressure_Pa": 100000}, "pressure_Pa"),
        ({"unit": "J/(mol*K)"}, "unit"),
        ({"value": float("nan")}, "invalid value"),
    ]
    for change, reason in changes:
        if reason not in blocks(fake | change, fake, reviews):
            raise AssertionError(change)

    register = material_snapshot("MAT-AL-6061-T6")
    snapshots = [
        material_snapshot("fixture-missing"),
        register,
        material_snapshot("MAT-AL-6061-T6", 1),
    ]
    densities = [s["density"] for s in snapshots]
    statuses = [d["status"] for d in densities]
    if (
        statuses != ["unknown", "register_unverified", "assumption"]
        or densities[0]["value"] is not None
        or densities[2]["source"] is not None
        or any(s["grade"] is not None for s in snapshots)
        or any(d["source_revision"] is not None for d in densities)
    ):
        raise AssertionError("review Forge material snapshot semantics")
    return {
        "point": point,
        "missing": [k for k, v in point.items() if v is None],
        "comparison_blocks": reasons,
        "fixture_negatives": len(changes),
        "forge": statuses,
    }


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, allow_nan=False))
