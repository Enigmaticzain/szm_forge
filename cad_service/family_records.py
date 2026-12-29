"""Versioned family definitions and individual occurrences — CAD-side adapter.

Assignment 13.001. The shared fixture
``tests/fixtures/013-family-occurrence.v1.json`` is consumed by both adapters:

* the TypeScript project codec (``new ui/src/offline/familyOccurrence.ts``),
  which persists the section inside the normal project file, and
* this module, which validates the same bytes, resolves a placed occurrence
  against its family, applies the propagation/detach rules and migrates a
  historical project file.

Rules (identical to the TypeScript codec, including the content key):

* A **family definition** owns the reusable authored values: stable
  ``familyId``, a ``definitionRevision``, the parameters *with their source
  unit*, the material reference and an optional editable recipe. It never
  carries a pose and never carries an instance override.
* An **occurrence** owns identity and placement: the persisted UUID
  (``occurrenceId``), the family revision it was placed against, its transform
  and its **instance-specific overrides**. Two occurrences of one family keep
  different UUIDs and poses while resolving to the same definition revision.
* A family edit bumps ``definitionRevision`` and changes only the values an
  occurrence *inherits*; an occurrence that overrode that value keeps its own
  (detach-on-edit) and is reported separately.
* An **unknown future family revision** — an occurrence pinned to a revision
  the stored definition does not have — is refused before any write, and the
  error names every affected occurrence ID so the original file stays intact.
* A row whose family cannot be identified is migrated as **static geometry**:
  its geometry and its unit provenance are preserved, never re-interpreted.

Standard-library only, so the contract suite runs without the CAD kernel stack
(fastapi/trimesh/OCP).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Mapping, Optional

FAMILY_CODEC_VERSION = 1
FAMILY_SECTION_KEY = "families"
SUPPORTED_UNITS = ("mm", "m")
UNRESOLVED_REFERENCE_PREFIX = "unresolved family reference"

REPO_ROOT = Path(__file__).resolve().parents[1]
FAMILY_FIXTURE_PATH = REPO_ROOT / "tests" / "fixtures" / "013-family-occurrence.v1.json"
LEGACY_PROJECT_FIXTURE_PATH = REPO_ROOT / "tests" / "fixtures" / "013-legacy-project.v1.json"


class FamilyCodecError(Exception):
    """Malformed or unsupported family record."""

    code = "invalid"


class UnknownFamilyRevisionError(FamilyCodecError):
    """An occurrence pins a family revision this build cannot resolve."""

    code = "unknown-family-revision"

    def __init__(self, message: str, occurrence_ids: list[str]) -> None:
        super().__init__(message)
        self.occurrence_ids = list(occurrence_ids)


class UnsupportedCodecVersion(FamilyCodecError):
    code = "unsupported-codec-version"


def _fail(message: str) -> None:
    raise FamilyCodecError(f"Invalid family record: {message}")


def _require(condition: bool, message: str) -> None:
    if not condition:
        _fail(message)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _non_empty_string(value: Any, field: str) -> str:
    _require(isinstance(value, str) and bool(value.strip()), f"{field} must be a non-empty string.")
    return value


def _positive_revision(value: Any, field: str, allow_zero: bool = False) -> int:
    floor = 0 if allow_zero else 1
    _require(isinstance(value, int) and not isinstance(value, bool) and value >= floor,
             f"{field} must be a {'non-negative' if allow_zero else 'positive'} integer.")
    return value


def _unit(value: Any, field: str) -> str:
    _require(value in SUPPORTED_UNITS, f'{field} must be "mm" or "m".')
    return value


def _vec3(value: Any, field: str) -> dict[str, float]:
    _require(isinstance(value, Mapping), f"{field} must be an object with x/y/z.")
    for axis in ("x", "y", "z"):
        _require(_is_number(value.get(axis)), f"{field}.{axis} must be a finite number.")
    return {"x": float(value["x"]), "y": float(value["y"]), "z": float(value["z"])}


def _parameter(value: Any, field: str) -> dict[str, Any]:
    _require(isinstance(value, Mapping), f"{field} must be an object {{value, unit}}.")
    _require(_is_number(value.get("value")), f"{field}.value must be a finite number.")
    _unit(value.get("unit"), f"{field}.unit")
    return {"value": value["value"], "unit": value["unit"]}


def _parameters(value: Any, field: str) -> dict[str, dict[str, Any]]:
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    return {name: _parameter(parameter, f"{field}.{name}") for name, parameter in value.items()}


def parameter_mm(parameter: Mapping[str, Any]) -> float:
    """Authored value -> millimetres. The one conversion in the codec."""
    _require(_is_number(parameter.get("value")), "parameter.value must be a finite number.")
    unit = _unit(parameter.get("unit"), "parameter.unit")
    return float(parameter["value"]) * (1000.0 if unit == "m" else 1.0)


def normalized_parameters(parameters: Mapping[str, Mapping[str, Any]]) -> dict[str, float]:
    """Millimetre view with sorted keys (the resolution authority)."""
    return {name: parameter_mm(parameters[name]) for name in sorted(parameters)}


def authored_parameters(parameters: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Authored view with sorted keys (the content-key authority)."""
    return {name: {"value": parameters[name]["value"], "unit": parameters[name]["unit"]}
            for name in sorted(parameters)}


def _fnv1a_64(text: str) -> str:
    value = 0xCBF29CE484222325
    prime = 0x100000001B3
    mask = 0xFFFFFFFFFFFFFFFF
    for character in text:
        value ^= ord(character)
        value = (value * prime) & mask
    return f"{value:016x}"


def _canonical(parts: Mapping[str, Any]) -> str:
    # Separators and key order must match JavaScript's JSON.stringify exactly so
    # both adapters agree on the one content key.
    return json.dumps(parts, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _content_key(parts: Mapping[str, Any]) -> str:
    return f"fk1-{_fnv1a_64(_canonical(parts))}"


def family_content_key(family: Mapping[str, Any]) -> str:
    """Content key of one definition revision (identity, units, every value)."""
    recipe = family.get("recipe")
    return _content_key({
        "familyId": family["familyId"],
        "definitionRevision": family["definitionRevision"],
        "sourceUnit": family["sourceUnit"],
        "source": family["source"],
        "materialId": family["material"]["materialId"],
        "materialRevision": family["material"]["revision"],
        "parameters": authored_parameters(family["parameters"]),
        "recipe": None if recipe is None else {
            "kind": recipe["kind"],
            "parameters": authored_parameters(recipe["parameters"]),
            "options": recipe.get("options"),
        },
    })


def _source(value: Any, field: str) -> dict[str, Any]:
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    kind = value.get("kind")
    if kind == "mechanical-library":
        return {"kind": kind,
                "libraryId": _non_empty_string(value.get("libraryId"), f"{field}.libraryId"),
                "libraryRevision": _non_empty_string(value.get("libraryRevision"),
                                                     f"{field}.libraryRevision")}
    if kind == "cad-document":
        return {"kind": kind,
                "documentId": _non_empty_string(value.get("documentId"), f"{field}.documentId"),
                "documentRevision": _positive_revision(value.get("documentRevision"),
                                                       f"{field}.documentRevision")}
    if kind == "editable-recipe":
        return {"kind": kind,
                "recipeId": _non_empty_string(value.get("recipeId"), f"{field}.recipeId"),
                "recipeDigest": _non_empty_string(value.get("recipeDigest"),
                                                  f"{field}.recipeDigest")}
    if kind == "legacy-static-geometry":
        return {"kind": kind,
                "shapeId": _non_empty_string(value.get("shapeId"), f"{field}.shapeId"),
                "fingerprint": _non_empty_string(value.get("fingerprint"),
                                                 f"{field}.fingerprint")}
    _fail(f"{field}.kind is not a supported family source.")
    raise AssertionError("unreachable")


def _recipe(value: Any, field: str) -> dict[str, Any]:
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    recipe = {"kind": _non_empty_string(value.get("kind"), f"{field}.kind"),
              "parameters": _parameters(value.get("parameters"), f"{field}.parameters")}
    if value.get("options") is not None:
        _require(isinstance(value["options"], Mapping), f"{field}.options must be an object.")
        for name, option in value["options"].items():
            _require(isinstance(option, str) or _is_number(option),
                     f"{field}.options.{name} must be a string or a finite number.")
        recipe["options"] = dict(value["options"])
    return recipe


def _material(value: Any, field: str) -> dict[str, Any]:
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    material_id = value.get("materialId")
    _require(material_id is None or isinstance(material_id, str),
             f"{field}.materialId must be a string or null.")
    material = {"materialId": material_id,
                "revision": _positive_revision(value.get("revision"), f"{field}.revision")}
    if value.get("densityKgM3") is not None:
        _require(_is_number(value["densityKgM3"]), f"{field}.densityKgM3 must be a finite number.")
        material["densityKgM3"] = value["densityKgM3"]
    return material


def _transform(value: Any, field: str, world_frame: str) -> dict[str, Any]:
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    frame = _non_empty_string(value.get("frame"), f"{field}.frame")
    _require(frame == world_frame,
             f'{field}.frame "{frame}" does not match the document world frame "{world_frame}".')
    transform = {"frame": frame,
                 "unit": _unit(value.get("unit"), f"{field}.unit"),
                 "translation": _vec3(value.get("translation"), f"{field}.translation")}
    rotation = value.get("rotation")
    if rotation is not None:
        _require(isinstance(rotation, Mapping), f"{field}.rotation must be an object.")
        axis = _vec3(rotation.get("axis"), f"{field}.rotation.axis")
        _require(any(axis[axis_name] != 0.0 for axis_name in ("x", "y", "z")),
                 f"{field}.rotation axis must not be the zero vector.")
        _require(_is_number(rotation.get("angleDeg")),
                 f"{field}.rotation.angleDeg must be a finite number.")
        transform["rotation"] = {"axis": axis, "angleDeg": rotation["angleDeg"]}
    return transform


def _overrides(value: Any, field: str) -> dict[str, Any]:
    if value is None:
        return {}
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    overrides: dict[str, Any] = {}
    material = value.get("material")
    if material is not None:
        _require(isinstance(material, Mapping), f"{field}.material must be an object.")
        material_id = material.get("materialId")
        _require(material_id is None or isinstance(material_id, str),
                 f"{field}.material.materialId must be a string or null.")
        override = {"materialId": material_id}
        if material.get("densityKgM3") is not None:
            _require(_is_number(material["densityKgM3"]),
                     f"{field}.material.densityKgM3 must be a finite number.")
            override["densityKgM3"] = material["densityKgM3"]
        overrides["material"] = override
    if value.get("parameters") is not None:
        overrides["parameters"] = _parameters(value["parameters"], f"{field}.parameters")
    return overrides


def _static_geometry(value: Any, field: str) -> dict[str, Any]:
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    record = {"bodyObjectId": _non_empty_string(value.get("bodyObjectId"),
                                                f"{field}.bodyObjectId"),
              "type": _non_empty_string(value.get("type"), f"{field}.type"),
              "size": _vec3(value.get("size"), f"{field}.size")}
    if value.get("materialId") is not None:
        record["materialId"] = _non_empty_string(value["materialId"], f"{field}.materialId")
    if value.get("note") is not None:
        record["note"] = _non_empty_string(value["note"], f"{field}.note")
    return record


def _family(value: Any, index: int) -> dict[str, Any]:
    field = f"families[{index}]"
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    family = {
        "familyId": _non_empty_string(value.get("familyId"), f"{field}.familyId"),
        "definitionRevision": _positive_revision(value.get("definitionRevision"),
                                                 f"{field}.definitionRevision"),
        "name": _non_empty_string(value.get("name"), f"{field}.name"),
        "source": _source(value.get("source"), f"{field}.source"),
        "sourceUnit": _unit(value.get("sourceUnit"), f"{field}.sourceUnit"),
        "parameters": _parameters(value.get("parameters"), f"{field}.parameters"),
        "material": _material(value.get("material"), f"{field}.material"),
    }
    if value.get("recipe") is not None:
        family["recipe"] = _recipe(value["recipe"], f"{field}.recipe")
    expected = family_content_key(family)
    _require(value.get("contentKey") == expected,
             f"{field}.contentKey does not match this definition revision "
             f"(expected {expected}).")
    family["contentKey"] = expected
    return family


def _occurrence(value: Any, index: int, world_frame: str) -> dict[str, Any]:
    field = f"occurrences[{index}]"
    _require(isinstance(value, Mapping), f"{field} must be an object.")
    family_id = value.get("familyId")
    _require(family_id is None or isinstance(family_id, str),
             f"{field}.familyId must be a string or null.")
    occurrence = {
        "occurrenceId": _non_empty_string(value.get("occurrenceId"), f"{field}.occurrenceId"),
        "familyId": family_id,
        "definitionRevision": _positive_revision(value.get("definitionRevision"),
                                                 f"{field}.definitionRevision", allow_zero=True),
        "name": _non_empty_string(value.get("name"), f"{field}.name"),
        "revision": _positive_revision(value.get("revision"), f"{field}.revision"),
        "transform": _transform(value.get("transform"), f"{field}.transform", world_frame),
        "overrides": _overrides(value.get("overrides"), f"{field}.overrides"),
    }
    provenance = value.get("unitProvenance")
    if provenance is not None:
        _require(isinstance(provenance, Mapping), f"{field}.unitProvenance must be an object.")
        occurrence["unitProvenance"] = {
            "unit": _unit(provenance.get("unit"), f"{field}.unitProvenance.unit"),
            "source": _non_empty_string(provenance.get("source"),
                                        f"{field}.unitProvenance.source"),
        }
    if value.get("staticGeometry") is not None:
        occurrence["staticGeometry"] = _static_geometry(value["staticGeometry"],
                                                        f"{field}.staticGeometry")
    if occurrence["familyId"] is None:
        _require(occurrence["definitionRevision"] == 0,
                 f"{field} has no family and must therefore pin definitionRevision 0.")
        _require("staticGeometry" in occurrence,
                 f"{field} has no family and must keep its staticGeometry.")
    else:
        _require("staticGeometry" not in occurrence,
                 f'{field} resolves to family "{occurrence["familyId"]}" and cannot also be '
                 "static geometry.")
    return occurrence


def validate_family_document(value: Any) -> dict[str, Any]:
    """Validate/normalise a family section. Never writes anything."""
    _require(isinstance(value, Mapping), "expected an object.")
    codec_version = value.get("codecVersion")
    _require(isinstance(codec_version, int) and not isinstance(codec_version, bool)
             and codec_version >= 1, "codecVersion must be a positive integer.")
    if codec_version > FAMILY_CODEC_VERSION:
        raise UnsupportedCodecVersion(
            f"Saved family records use codec v{codec_version}; this build supports "
            f"v{FAMILY_CODEC_VERSION}. The original file was left unchanged."
        )
    _unit(value.get("defaultUnit"), "defaultUnit")
    world_frame = _non_empty_string(value.get("worldFrame"), "worldFrame")
    _require(isinstance(value.get("families"), list), "families must be an array.")
    _require(isinstance(value.get("occurrences"), list), "occurrences must be an array.")

    families = [_family(family, index) for index, family in enumerate(value["families"])]
    family_by_id: dict[str, dict[str, Any]] = {}
    for family in families:
        _require(family["familyId"] not in family_by_id,
                 f'duplicate family id "{family["familyId"]}".')
        family_by_id[family["familyId"]] = family
    occurrences = [_occurrence(row, index, world_frame)
                   for index, row in enumerate(value["occurrences"])]

    seen: set[str] = set()
    unresolved: list[str] = []
    future: list[str] = []
    for occurrence in occurrences:
        _require(occurrence["occurrenceId"] not in seen,
                 f'duplicate occurrence id "{occurrence["occurrenceId"]}".')
        seen.add(occurrence["occurrenceId"])
        family_id = occurrence["familyId"]
        if family_id is None:
            continue
        family = family_by_id.get(family_id)
        if family is None:
            unresolved.append(f'{occurrence["occurrenceId"]} -> {family_id}')
            continue
        if occurrence["definitionRevision"] > family["definitionRevision"]:
            future.append(occurrence["occurrenceId"])
    if future:
        raise UnknownFamilyRevisionError(
            "Saved project uses family definition revisions this build does not know "
            f"(affected occurrences: {', '.join(future)}). The original file was left "
            "unchanged; open it with the newer build or repair the listed occurrences.",
            future,
        )

    document: dict[str, Any] = {
        "codecVersion": FAMILY_CODEC_VERSION,
        "worldFrame": world_frame,
        "defaultUnit": value["defaultUnit"],
        "families": families,
        "occurrences": occurrences,
    }
    diagnostics: list[str] = []
    supplied = value.get("diagnostics")
    if supplied is not None:
        _require(isinstance(supplied, list), "diagnostics must be an array.")
        for item in supplied:
            _require(isinstance(item, str), "diagnostics entries must be strings.")
            diagnostics.append(item)
    diagnostics.extend(f"{UNRESOLVED_REFERENCE_PREFIX} {item}." for item in unresolved)
    if diagnostics:
        document["diagnostics"] = diagnostics
    return document


def encode_family_document(document: Mapping[str, Any]) -> str:
    return json.dumps(validate_family_document(document), separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def decode_family_document(raw: str) -> dict[str, Any]:
    """Decode a persisted section; raises on future revisions and bad records."""
    try:
        value = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise FamilyCodecError(f"Invalid family record: not valid JSON ({exc}).") from exc
    return validate_family_document(value)


def unresolved_references(document: Mapping[str, Any]) -> list[str]:
    """Warnings (not errors): family references this build does not have."""
    return [item for item in document.get("diagnostics", [])
            if item.startswith(UNRESOLVED_REFERENCE_PREFIX)]


def load_family_fixture(path: Path | str = FAMILY_FIXTURE_PATH) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as stream:
        return validate_family_document(json.load(stream))


def resolve_occurrence(document: Mapping[str, Any], occurrence_id: str) -> dict[str, Any]:
    """Effective values of one occurrence: family supplies everything inherited."""
    occurrence = next((row for row in document["occurrences"]
                       if row["occurrenceId"] == occurrence_id), None)
    _require(occurrence is not None, f'unknown occurrence "{occurrence_id}".')
    family = None
    if occurrence["familyId"] is not None:
        family = next((row for row in document["families"]
                       if row["familyId"] == occurrence["familyId"]), None)
        _require(family is not None,
                 f'occurrence "{occurrence["occurrenceId"]}" references unresolved family '
                 f'"{occurrence["familyId"]}".')
    overrides = occurrence["overrides"].get("parameters", {})
    overridden = sorted(overrides)
    effective = normalized_parameters(family["parameters"]) if family else {}
    effective.update({name: parameter_mm(overrides[name]) for name in overridden})
    inherited = (sorted(name for name in family["parameters"] if name not in overridden)
                 if family else [])

    material_override = occurrence["overrides"].get("material")
    if material_override is not None:
        effective_material: Optional[dict[str, Any]] = {
            "materialId": material_override["materialId"]}
        if material_override.get("densityKgM3") is not None:
            effective_material["densityKgM3"] = material_override["densityKgM3"]
        elif family and family["material"].get("densityKgM3") is not None:
            effective_material["densityKgM3"] = family["material"]["densityKgM3"]
    elif family:
        effective_material = {"materialId": family["material"]["materialId"]}
        if family["material"].get("densityKgM3") is not None:
            effective_material["densityKgM3"] = family["material"]["densityKgM3"]
    else:
        effective_material = None

    preview_key = _content_key({
        "family": family["contentKey"] if family else None,
        "occurrenceId": occurrence["occurrenceId"],
        "parameters": effective,
        "material": effective_material,
        "unit": family["sourceUnit"] if family else occurrence["transform"]["unit"],
    })
    return {
        "occurrenceId": occurrence["occurrenceId"],
        "familyId": occurrence["familyId"],
        "definitionRevision": (family["definitionRevision"] if family
                               else occurrence["definitionRevision"]),
        "effectiveParametersMm": effective,
        "inheritedParameters": inherited,
        "overriddenParameters": overridden,
        "effectiveMaterial": effective_material,
        "materialInherited": material_override is None,
        "previewKey": preview_key,
        "transform": occurrence["transform"],
    }


def family_occurrences(document: Mapping[str, Any], family_id: str) -> list[dict[str, Any]]:
    return [row for row in document["occurrences"] if row["familyId"] == family_id]


def override_family_parameter(
    document: Mapping[str, Any],
    family_id: str,
    name: str,
    value: Mapping[str, Any],
) -> dict[str, Any]:
    """Edit one family parameter; return document plus propagated/detached IDs."""
    family = next((row for row in document["families"] if row["familyId"] == family_id), None)
    _require(family is not None, f'unknown family "{family_id}".')
    parameters = {**family["parameters"], name: _parameter(value, f"parameters.{name}")}
    updated = {**family, "definitionRevision": family["definitionRevision"] + 1,
               "parameters": parameters}
    updated["contentKey"] = family_content_key(updated)

    propagated: list[str] = []
    detached: list[str] = []
    occurrences: list[dict[str, Any]] = []
    for occurrence in document["occurrences"]:
        if occurrence["familyId"] != family_id:
            occurrences.append(occurrence)
            continue
        if name in occurrence["overrides"].get("parameters", {}):
            detached.append(occurrence["occurrenceId"])
            occurrences.append(occurrence)
            continue
        propagated.append(occurrence["occurrenceId"])
        occurrences.append({**occurrence,
                            "definitionRevision": updated["definitionRevision"],
                            "revision": occurrence["revision"] + 1})
    changed = validate_family_document({
        **document,
        "families": [updated if row["familyId"] == family_id else row
                     for row in document["families"]],
        "occurrences": occurrences,
    })
    return {"document": changed, "propagated": sorted(propagated), "detached": sorted(detached)}


def set_occurrence_override(
    document: Mapping[str, Any],
    occurrence_id: str,
    overrides: Mapping[str, Any],
) -> dict[str, Any]:
    """Detach instance-specific values; only this occurrence's revision moves."""
    occurrence = next((row for row in document["occurrences"]
                       if row["occurrenceId"] == occurrence_id), None)
    _require(occurrence is not None, f'unknown occurrence "{occurrence_id}".')
    merged = json.loads(json.dumps(occurrence["overrides"]))
    if overrides.get("material") is not None:
        merged["material"] = dict(overrides["material"])
    if overrides.get("parameters") is not None:
        merged.setdefault("parameters", {})
        merged["parameters"].update(overrides["parameters"])
    return validate_family_document({
        **document,
        "occurrences": [
            {**row, "overrides": merged, "revision": row["revision"] + 1}
            if row["occurrenceId"] == occurrence_id else row
            for row in document["occurrences"]
        ],
    })


def clear_occurrence_override(
    document: Mapping[str, Any],
    occurrence_id: str,
    name: str,
) -> dict[str, Any]:
    """Re-attach: drop an override so the occurrence inherits again."""
    occurrence = next((row for row in document["occurrences"]
                       if row["occurrenceId"] == occurrence_id), None)
    _require(occurrence is not None, f'unknown occurrence "{occurrence_id}".')
    if name not in occurrence["overrides"].get("parameters", {}):
        return dict(document)
    updated = json.loads(json.dumps(document))
    for row in updated["occurrences"]:
        if row["occurrenceId"] != occurrence_id:
            continue
        del row["overrides"]["parameters"][name]
        if not row["overrides"]["parameters"]:
            del row["overrides"]["parameters"]
        row["revision"] += 1
    return validate_family_document(updated)


def migrate_legacy_project_document(raw: str) -> dict[str, Any]:
    """Migrate a pre-family project file, preserving geometry and unit provenance.

    Returns ``{"raw", "document", "diagnostics", "changed", "undoRaw"}``.
    Idempotent: re-running on the produced bytes returns them unchanged with
    ``changed=False`` and ``undoRaw`` equal to the input.
    """
    try:
        value = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise FamilyCodecError(f"Invalid project file: not valid JSON ({exc}).") from exc
    _require(isinstance(value, Mapping), "Invalid project file: expected an object.")
    if value.get(FAMILY_SECTION_KEY) is not None:
        section = value[FAMILY_SECTION_KEY]
        _require(isinstance(section, Mapping), "families must be an object.")
        document = validate_family_document(section)
        return {"raw": raw, "document": document,
                "diagnostics": list(document.get("diagnostics", [])),
                "changed": False, "undoRaw": raw}

    world_frame = "world"
    diagnostics: list[str] = []
    occurrences: list[dict[str, Any]] = []
    for row in value.get("bodyParts") or []:
        _require(isinstance(row, Mapping), "bodyParts rows must be objects.")
        body_id = _non_empty_string(row.get("id"), "bodyParts[].id")
        name = _non_empty_string(row.get("name"), "bodyParts[].name")
        kind = _non_empty_string(row.get("type"), "bodyParts[].type")
        # Legacy rows carry no unit tag; the existing project codec documents
        # their numbers as SI (metres) — record that interpretation, do not
        # invent a new one, and never rescale an authored number.
        unit = row.get("lengthUnit") if row.get("lengthUnit") in SUPPORTED_UNITS else "m"
        origin = ("explicit-scene-length-unit" if row.get("lengthUnit") in SUPPORTED_UNITS
                  else "legacy-persisted-si")
        diagnostics.append(
            f"occurrence {body_id} kept as static geometry: no family identified "
            f"({unit} provenance: {origin})."
        )
        occurrence: dict[str, Any] = {
            "occurrenceId": body_id,
            "familyId": None,
            "definitionRevision": 0,
            "name": name,
            "revision": 1,
            "transform": {
                "frame": world_frame,
                "unit": unit,
                "translation": _vec3(row.get("position") or {"x": 0, "y": 0, "z": 0},
                                     "bodyParts[].position"),
            },
            "overrides": {},
            "unitProvenance": {"unit": unit, "source": origin},
            "staticGeometry": {
                "bodyObjectId": body_id,
                "type": kind,
                "size": _vec3(row.get("size") or {"x": 0, "y": 0, "z": 0},
                              "bodyParts[].size"),
                "note": "Static geometry preserved from a pre-family project file.",
            },
        }
        if isinstance(row.get("materialId"), str):
            occurrence["staticGeometry"]["materialId"] = row["materialId"]
        occurrences.append(occurrence)

    document = validate_family_document({
        "codecVersion": FAMILY_CODEC_VERSION,
        "worldFrame": world_frame,
        "defaultUnit": "mm",
        "families": [],
        "occurrences": occurrences,
        "diagnostics": diagnostics,
    })
    migrated = {**value, FAMILY_SECTION_KEY: json.loads(encode_family_document(document))}
    return {"raw": json.dumps(migrated, ensure_ascii=False), "document": document,
            "diagnostics": diagnostics, "changed": True, "undoRaw": raw}


def adopt_family_for_static_occurrence(
    document: Mapping[str, Any],
    occurrence_id: str,
    family: Mapping[str, Any],
) -> dict[str, Any]:
    """Explicit repair: give an unresolved static occurrence a real family."""
    occurrence = next((row for row in document["occurrences"]
                       if row["occurrenceId"] == occurrence_id), None)
    _require(occurrence is not None, f'unknown occurrence "{occurrence_id}".')
    _require(occurrence["familyId"] is None,
             f'occurrence "{occurrence_id}" already references family '
             f'"{occurrence["familyId"]}".')
    validated_family = _family(family, 0)
    families = ([row for row in document["families"]
                 if row["familyId"] != validated_family["familyId"]]
                + [validated_family])
    updated_occurrences: list[dict[str, Any]] = []
    for row in document["occurrences"]:
        if row["occurrenceId"] != occurrence_id:
            updated_occurrences.append(row)
            continue
        adopted = {key: value for key, value in row.items() if key != "staticGeometry"}
        adopted["familyId"] = validated_family["familyId"]
        adopted["definitionRevision"] = validated_family["definitionRevision"]
        adopted["revision"] = row["revision"] + 1
        updated_occurrences.append(adopted)
    diagnostics = [item for item in document.get("diagnostics", [])
                   if occurrence_id not in item]
    changed = {**document, "families": families, "occurrences": updated_occurrences}
    if diagnostics:
        changed["diagnostics"] = diagnostics
    elif "diagnostics" in changed:
        del changed["diagnostics"]
    return validate_family_document(changed)


def validate_family_definition(value: Any) -> dict[str, Any]:
    """Validate one definition record (e.g. the family block on a CAD document)."""
    return _family(value, 0)
