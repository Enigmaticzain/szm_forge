"""Adapters for PartContract V1. Only positive solid boxes are qualified here."""
import json
import math
import subprocess
from hashlib import sha256
from pathlib import Path

from ai_service.solvers.units import convert_value, get_unit
from cad_service.part_contract import definition_from_document, validate_part_contract

AXES = ("length", "width", "height")


def finite(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("finite number required")
    return value


def convert(value, unit, target):
    """Use Forge's units, preserving torque vs energy and absolute vs delta."""
    finite(value)
    src, dst = get_unit(unit), get_unit(target)
    if (src.si_unit, src.delta_only) != (dst.si_unit, dst.delta_only):
        raise ValueError("incompatible quantity kinds")
    converted = finite(convert_value(value, unit, target))
    if dst.si_unit == "K" and not dst.delta_only and converted * dst.scale + dst.offset < 0:
        raise ValueError("below absolute zero")
    return converted


def dimensions_mm(definition):
    spec = definition["spec"]
    if spec.get("kind") != "box" or set(spec) != {"kind", *AXES}:
        raise ValueError("unsupported geometry")
    dims = tuple(convert(spec[k], definition["unit"], "mm") for k in AXES)
    if min(dims) <= 0 or not 0 < math.prod(dims) < math.inf:
        raise ValueError("invalid box dimensions")
    return dims


def refresh(previous, document):
    """Carry independent domain revisions across an observed CAD edit."""
    updated = definition_from_document(document, previous["definitionId"])
    source = previous["source"]
    if (document["id"] != source["documentId"]
            or document["revision"] != source["documentRevision"] + 1):
        raise ValueError("require the next revision of the same CAD document")
    changed = any(previous[k] != updated[k] for k in ("unit", "frame", "spec"))
    updated["shapeRevision"] = previous["shapeRevision"] + changed
    material = previous["material"]
    changed = any(material.get(k) != updated["material"].get(k)
                  for k in ("materialId", "densityKgM3"))
    updated["material"]["revision"] = material["revision"] + changed
    return updated


def codec_roundtrip(parts):
    validate_part_contract(parts)
    cli = Path(__file__).with_name("ui") / "cli.mjs"
    result = subprocess.run(["node", str(cli), "contract"], check=True, text=True,
                            input=json.dumps(parts, allow_nan=False), capture_output=True, timeout=30)
    reopened = json.loads(result.stdout)
    if reopened != parts:
        raise ValueError("lossy V1 codec conversion")
    return reopened


def step_exchange(definition, directory):
    """Write a new, disposable STEP fixture. Identity travels in the returned sidecar."""
    from cad_service import main as cad

    if cad.cq is None:
        raise RuntimeError("exact B-rep capability unavailable")
    dims = dimensions_mm(definition)
    spec = cad.BoxSpec(**dict(zip(AXES, dims)))
    measurement = cad.mass_properties_route(cad.MassPropertiesRequest(spec=spec))
    if not measurement["exact"]:
        raise RuntimeError("exact measurement required")
    path = Path(directory) / "box.step"
    if path.exists():
        raise FileExistsError(path)
    cad.exporters.export(cad._cq_build(spec), str(path))
    solid = cad.cq.importers.importStep(str(path)).val()
    bounds = solid.BoundingBox()
    if (not solid.isValid() or not math.isclose(solid.Volume(), math.prod(dims), abs_tol=1e-6, rel_tol=1e-12)
            or any(not math.isclose(a, b, abs_tol=1e-6, rel_tol=1e-12)
                   for a, b in zip(dims, (bounds.xlen, bounds.ylen, bounds.zlen)))):
        raise ValueError("STEP geometry mismatch")
    return dict(definitionId=definition["definitionId"], shapeRevision=definition["shapeRevision"],
                representation="exact_brep", unit="mm", path=path.name,
                sha256=sha256(path.read_bytes()).hexdigest(), volume_mm3=solid.Volume(),
                kernel=measurement["kernel"])


def verify_step(record, definition, directory):
    """A STEP file alone has no Forge identity. Resolve only a local, matching artifact."""
    path = Path(directory) / "box.step"
    expected = dict(definitionId=definition["definitionId"], shapeRevision=definition["shapeRevision"],
                    representation="exact_brep", unit="mm", path=path.name)
    if (any(record.get(k) != v for k, v in expected.items()) or path.is_symlink()
            or record.get("sha256") != sha256(path.read_bytes()).hexdigest()
            or not math.isclose(finite(record["volume_mm3"]), math.prod(dimensions_mm(definition)),
                                abs_tol=1e-6, rel_tol=1e-12)):
        raise ValueError("missing or stale STEP binding")
    return path
