"""Canonical part and revision contract — CAD-side adapter (assignment 005).

The shared fixture ``tests/fixtures/005-part-contract.v1.json`` is consumed by
both adapters:

* the TypeScript project adapter (``new ui/src/offline/partContract.ts``)
  reads it into the project-file format, and
* this module validates it, materialises its authored definition as a
  :class:`cad_service.documents.DocumentStore` record, and proves the
  definition/occurrence and result-key semantics on the CAD side.

Rules encoded here (mirroring the TypeScript contract exactly):

* A **definition** is authored identity — stable id, source identity, shape
  revision, material reference with its own revision, unit and frame. It never
  carries a transform.
* An **occurrence** is a placement of a definition — stable instance id, its
  own revision, and a unit-bearing placement in the contract's world frame.
  Two occurrences may share one definition; updating one placement must leave
  the sibling dict untouched (identity preserved) and bump only its revision.
* A **result** is keyed to the shape/material revision it was computed from;
  :func:`is_result_current` reports staleness without mutating anything.
* Unknown future contract versions are refused before anything is written.

Standard-library only, so the contract suite runs without the CAD kernel
stack (fastapi/trimesh/OCP).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

PART_CONTRACT_VERSION = 1
SUPPORTED_LENGTH_UNITS = ("mm", "m")
SOURCE_KINDS = ("cad-document", "legacy-scene-object")

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PATH = REPO_ROOT / "tests" / "fixtures" / "005-part-contract.v1.json"


class PartContractError(Exception):
    """Invalid or unsupported part contract."""


def _fail(message: str) -> None:
    raise PartContractError(f"Invalid part contract: {message}")


def _require(condition: bool, message: str) -> None:
    if not condition:
        _fail(message)


def _non_empty_string(value: Any, field: str) -> str:
    _require(isinstance(value, str) and value.strip(), f"{field} must be a non-empty string.")
    return value


def _revision(value: Any, field: str) -> int:
    _require(isinstance(value, int) and not isinstance(value, bool) and value >= 1,
             f"{field} must be a positive integer.")
    _require(value < 2**53, f"{field} must be a safe integer for the V1 UI codec.")
    return value


def _finite(value: Any, field: str) -> float:
    _require(isinstance(value, (int, float)) and not isinstance(value, bool)
             and math.isfinite(value), f"{field} must be a finite number.")
    return float(value)


def _unit(value: Any, field: str) -> str:
    _require(value in SUPPORTED_LENGTH_UNITS, f"{field} must be one of {SUPPORTED_LENGTH_UNITS}.")
    return value


def _vec3(value: Any, field: str) -> dict[str, float]:
    _require(isinstance(value, Mapping), f"{field} must be an object with x/y/z.")
    return {axis: _finite(value.get(axis), f"{field}.{axis}") for axis in ("x", "y", "z")}


def _validate_placement(value: Any, field: str, world_frame: str) -> dict[str, Any]:
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    frame = _non_empty_string(value.get("frame"), f"{field}.frame")
    _require(frame == world_frame,
             f'{field} frame "{frame}" does not match the contract world frame "{world_frame}".')
    unit = _unit(value.get("unit"), f"{field}.unit")
    translation = _vec3(value.get("translation"), f"{field}.translation")
    placement: dict[str, Any] = {"frame": frame, "unit": unit, "translation": translation}
    rotation = value.get("rotation")
    if rotation is not None:
        _require(isinstance(rotation, Mapping), f"{field}.rotation must be an object.")
        axis = _vec3(rotation.get("axis"), f"{field}.rotation.axis")
        _require(any(axis.values()), f"{field}.rotation axis must not be the zero vector.")
        placement["rotation"] = {
            "axis": axis,
            "angleDeg": _finite(rotation.get("angleDeg"), f"{field}.rotation.angleDeg"),
        }
    return placement


def _validate_source(value: Any, field: str) -> dict[str, Any]:
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    kind = value.get("kind")
    _require(kind in SOURCE_KINDS, f"{field}.kind must be one of {SOURCE_KINDS}.")
    if kind == "cad-document":
        return {
            "kind": kind,
            "documentId": _non_empty_string(value.get("documentId"), f"{field}.documentId"),
            "documentRevision": _revision(value.get("documentRevision"), f"{field}.documentRevision"),
        }
    return {
        "kind": kind,
        "shapeId": _non_empty_string(value.get("shapeId"), f"{field}.shapeId"),
        "fingerprint": _non_empty_string(value.get("fingerprint"), f"{field}.fingerprint"),
    }


def _validate_definition(value: Any, index: int) -> dict[str, Any]:
    field = f"definitions[{index}]"
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    material = value.get("material")
    _require(isinstance(material, Mapping), f"{field}.material must be an object.")
    material_id = material.get("materialId")
    _require(material_id is None or isinstance(material_id, str),
             f"{field}.material.materialId must be a string or null.")
    spec = value.get("spec")
    _require(spec is None or isinstance(spec, Mapping), f"{field}.spec must be an object.")
    definition: dict[str, Any] = {
        "definitionId": _non_empty_string(value.get("definitionId"), f"{field}.definitionId"),
        "name": _non_empty_string(value.get("name"), f"{field}.name"),
        "source": _validate_source(value.get("source"), f"{field}.source"),
        "shapeRevision": _revision(value.get("shapeRevision"), f"{field}.shapeRevision"),
        "material": {
            "materialId": material_id,
            "revision": _revision(material.get("revision"), f"{field}.material.revision"),
        },
        "unit": _unit(value.get("unit"), f"{field}.unit"),
        "frame": _non_empty_string(value.get("frame"), f"{field}.frame"),
    }
    density = material.get("densityKgM3")
    if "densityKgM3" in material:
        name = f"{field}.material.densityKgM3"
        density = _finite(density, name)
        _require(density > 0, f"{name} must be positive.")
        definition["material"]["densityKgM3"] = density
    if spec is not None:
        definition["spec"] = dict(spec)
    return definition


def _validate_occurrence(value: Any, index: int, definition_ids: set[str],
                         world_frame: str) -> dict[str, Any]:
    field = f"occurrences[{index}]"
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    definition_id = _non_empty_string(value.get("definitionId"), f"{field}.definitionId")
    _require(definition_id in definition_ids,
             f'{field}.definitionId "{definition_id}" does not match any definition.')
    return {
        "instanceId": _non_empty_string(value.get("instanceId"), f"{field}.instanceId"),
        "definitionId": definition_id,
        "name": _non_empty_string(value.get("name"), f"{field}.name"),
        "revision": _revision(value.get("revision"), f"{field}.revision"),
        "placement": _validate_placement(value.get("placement"), f"{field}.placement", world_frame),
    }


def _validate_result(value: Any, index: int) -> dict[str, Any]:
    field = f"results[{index}]"
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    key = value.get("key")
    _require(isinstance(key, Mapping), f"{field}.key must be an object.")
    material_id = key.get("materialId")
    _require(material_id is None or isinstance(material_id, str),
             f"{field}.key.materialId must be a string or null.")
    values = value.get("values")
    _require(isinstance(values, Mapping), f"{field}.values must be an object.")
    for name, metric in values.items():
        _finite(metric, f"{field}.values.{name}")
    return {
        "resultId": _non_empty_string(value.get("resultId"), f"{field}.resultId"),
        "kind": _non_empty_string(value.get("kind"), f"{field}.kind"),
        "computedAt": _non_empty_string(value.get("computedAt"), f"{field}.computedAt"),
        "key": {
            "definitionId": _non_empty_string(key.get("definitionId"), f"{field}.key.definitionId"),
            "shapeRevision": _revision(key.get("shapeRevision"), f"{field}.key.shapeRevision"),
            "materialId": material_id,
            "materialRevision": _revision(key.get("materialRevision"),
                                          f"{field}.key.materialRevision"),
            "unit": _unit(key.get("unit"), f"{field}.key.unit"),
            "frame": _non_empty_string(key.get("frame"), f"{field}.key.frame"),
        },
        "values": {str(name): float(metric) for name, metric in values.items()},
    }


def validate_part_contract(value: Any) -> dict[str, Any]:
    """Strictly validate an untrusted contract value; return it typed.

    A contract version newer than this build raises with ``unsupported`` so
    callers refuse the file *before* writing anywhere.
    """
    _require(isinstance(value, Mapping), "expected an object.")
    version = value.get("contractVersion")
    _require(isinstance(version, int) and not isinstance(version, bool),
             "contractVersion must be an integer.")
    if version > PART_CONTRACT_VERSION:
        raise PartContractError(
            f"Part contract schema v{version} unsupported. "
            f"This build supports contract version {PART_CONTRACT_VERSION}.")
    _require(version >= 1, "contractVersion must be at least 1.")
    _unit(value.get("defaultUnit"), "defaultUnit")
    world_frame = _non_empty_string(value.get("worldFrame"), "worldFrame")
    for name in ("definitions", "occurrences", "results"):
        _require(isinstance(value.get(name), list), f"{name} must be an array.")

    definitions = [_validate_definition(item, index)
                   for index, item in enumerate(value["definitions"])]
    definition_ids = [item["definitionId"] for item in definitions]
    _require(len(definition_ids) == len(set(definition_ids)), "duplicate definitionId found.")

    occurrences = [_validate_occurrence(item, index, set(definition_ids), world_frame)
                   for index, item in enumerate(value["occurrences"])]
    instance_ids = [item["instanceId"] for item in occurrences]
    _require(len(instance_ids) == len(set(instance_ids)), "duplicate instanceId found.")

    results = [_validate_result(item, index) for index, item in enumerate(value["results"])]
    result_ids = [item["resultId"] for item in results]
    _require(len(result_ids) == len(set(result_ids)), "duplicate resultId found.")

    contract: dict[str, Any] = {
        "contractVersion": version,
        "defaultUnit": value["defaultUnit"],
        "worldFrame": world_frame,
        "definitions": definitions,
        "occurrences": occurrences,
        "results": results,
    }
    if isinstance(value.get("fixture"), str):
        contract["fixture"] = value["fixture"]
    return contract


def load_part_contract(path: Path | str = FIXTURE_PATH) -> dict[str, Any]:
    """Load and validate a contract JSON file (defaults to the shared fixture)."""
    try:
        with Path(path).open("r", encoding="utf-8") as stream:
            raw = json.load(stream)
    except (OSError, json.JSONDecodeError) as exc:
        raise PartContractError(f"cannot read part contract {path}: {exc}") from exc
    return validate_part_contract(raw)


def update_occurrence_placement(
    contract: Mapping[str, Any],
    instance_id: str,
    placement: Mapping[str, Any],
) -> dict[str, Any]:
    """Return a copy of `contract` with one occurrence's placement replaced.

    The target occurrence's ``revision`` increments; every other occurrence,
    the definitions and the results keep object identity, so a sibling
    placement can never move as a side effect. The input is never mutated.
    """
    world_frame = contract["worldFrame"]
    validated = _validate_placement(placement, "placement", world_frame)
    occurrences: list[dict[str, Any]] = []
    found = False
    for occurrence in contract["occurrences"]:
        if occurrence["instanceId"] != instance_id:
            occurrences.append(occurrence)  # sibling: same object reference
            continue
        found = True
        revision = _revision(occurrence["revision"], "occurrence.revision")
        occurrences.append({**occurrence, "revision": _revision(revision + 1, "occurrence.revision"),
                            "placement": validated})
    if not found:
        raise PartContractError(f'Unknown part occurrence "{instance_id}".')
    return {**contract, "occurrences": occurrences}


def result_key_for(definition: Mapping[str, Any]) -> dict[str, Any]:
    """The key a fresh result for this definition must carry to be current."""
    material = definition["material"]
    return {
        "definitionId": definition["definitionId"],
        "shapeRevision": definition["shapeRevision"],
        "materialId": material["materialId"],
        "materialRevision": material["revision"],
        "unit": definition["unit"],
        "frame": definition["frame"],
    }


def is_result_current(result: Mapping[str, Any],
                      definitions: Sequence[Mapping[str, Any]]) -> bool:
    """True only when the result's key matches the definition's current state."""
    definition = next((item for item in definitions
                       if item["definitionId"] == result["key"]["definitionId"]), None)
    if definition is None:
        return False
    current = result_key_for(definition)
    return all(current[field] == result["key"][field] for field in
               ("shapeRevision", "materialRevision", "materialId", "unit", "frame"))


def document_payload_for_definition(definition: Mapping[str, Any]) -> dict[str, Any]:
    """Map a contract definition onto DocumentStore.create arguments.

    This is the CAD adapter boundary: definition identity/units/material land
    on the persisted CAD record; the record's own id/revision become the
    definition's source identity when read back.
    """
    spec = definition.get("spec")
    _require(isinstance(spec, Mapping), "definition.spec is required to materialise a document.")
    material = definition["material"]
    return {
        "name": definition["name"],
        "spec": dict(spec),
        "material_id": material["materialId"],
        "density_kg_m3": material.get("densityKgM3"),
        "unit": definition["unit"],
        "coordinate_frame": definition["frame"],
    }


def definition_from_document(document: Mapping[str, Any],
                             definition_id: str | None = None, *,
                             previous: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Map a persisted CAD record back to a contract definition.

    Opt into separate shape and material revisions by providing the prior
    projection. A first import has no such history and retains the original
    conservative mapping. Never infer edits across missing source revisions.
    """
    if previous is not None:
        prior = _validate_definition(previous, 0)
        source = prior["source"]
        _require(source["kind"] == "cad-document"
                 and source["documentId"] == document["id"]
                 and source["documentRevision"] + 1 == document["revision"]
                 and definition_id in (None, prior["definitionId"]),
                 "require the next revision of the same CAD document and definition")
        definition_id = prior["definitionId"]
    result = {
        "definitionId": definition_id or f"def-{document['id']}",
        "name": document["name"],
        "source": {
            "kind": "cad-document",
            "documentId": document["id"],
            "documentRevision": document["revision"],
        },
        "shapeRevision": document["revision"],
        "material": {
            "materialId": document.get("material_id"),
            "revision": 1,
            **({"densityKgM3": document["density_kg_m3"]}
               if document.get("density_kg_m3") is not None else {}),
        },
        "unit": document.get("unit", "mm"),
        "frame": document.get("coordinate_frame", "definition-local"),
        **({"spec": dict(document["spec"])} if isinstance(document.get("spec"), Mapping) else {}),
    }

    if previous is not None:
        changed = any(prior.get(k) != result.get(k) for k in ("spec", "unit", "frame"))
        result["shapeRevision"] = prior["shapeRevision"] + changed
        material = prior["material"]
        changed = any(material.get(k) != result["material"].get(k)
                      for k in ("materialId", "densityKgM3"))
        result["material"]["revision"] = material["revision"] + changed
    return _validate_definition(result, 0)


def box_mass_kg(spec: Mapping[str, Any], density_kg_m3: float, *, unit: str = "mm") -> tuple[float, float]:
    """Independent analytic reference for a box spec: (volume_mm3, mass_kg)."""
    _require(spec.get("kind") == "box", "analytic reference only supports box specs.")
    length = _finite(spec.get("length"), "spec.length")
    width = _finite(spec.get("width"), "spec.width")
    height = _finite(spec.get("height"), "spec.height")
    _require(length > 0 and width > 0 and height > 0, "box dimensions must be positive.")
    scale = 1000 if _unit(unit, "definition.unit") == "m" else 1
    volume_mm3 = length * width * height * scale**3
    _require(math.isfinite(volume_mm3) and volume_mm3 > 0, "box volume outside representable range.")
    # 1 mm^3 = 1e-9 m^3; density is kg/m^3.
    return volume_mm3, volume_mm3 * 1e-9 * density_kg_m3


def verify_fixture_results(contract: Mapping[str, Any]) -> None:
    """Recompute every mass-properties result analytically; raise on mismatch."""
    definitions = {item["definitionId"]: item for item in contract["definitions"]}
    for result in contract["results"]:
        if result["kind"] != "mass-properties":
            continue
        definition = definitions.get(result["key"]["definitionId"])
        _require(definition is not None,
                 f'result "{result["resultId"]}" references an unknown definition.')
        density = definition["material"].get("densityKgM3")
        _require(density is not None,
                 f'definition "{definition["definitionId"]}" has no density for a mass check.')
        volume_mm3, mass_kg = box_mass_kg(definition["spec"], density, unit=definition["unit"])
        expected_volume = result["values"].get("volume_mm3")
        expected_mass = result["values"].get("mass_kg")
        _require(expected_volume is not None and expected_mass is not None,
                 f'result "{result["resultId"]}" must carry volume_mm3 and mass_kg.')
        _require(math.isclose(expected_volume, volume_mm3, rel_tol=1e-12, abs_tol=1e-9),
                 f'volume_mm3 {expected_volume} != analytic {volume_mm3}')
        _require(math.isclose(expected_mass, mass_kg, rel_tol=1e-9, abs_tol=1e-12),
                 f'mass_kg {expected_mass} != analytic {mass_kg}')
