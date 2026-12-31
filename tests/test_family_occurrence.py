"""Assignment 13.001 — versioned family definitions and individual occurrences.

Two adapters consume the same shared fixture
``tests/fixtures/013-family-occurrence.v1.json``:

* ``cad_service.family_records`` — validation, the content key, occurrence
  resolution, propagation/detach and the historical-project migration;
* ``cad_service.documents.DocumentStore`` — one CAD document acting as a family
  definition, with occurrences resolved against its stored revision.

The JavaScript codec (``new ui/src/offline/familyOccurrence.ts``) is checked by
``vitest``; the pinned content keys below are the cross-language contract.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest

from cad_service import family_records as fr
from cad_service.documents import (
    DocumentStore,
    UnsupportedFamilyRevision,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "tests" / "fixtures"

BOLT = "FST-ISO4017-M8x30"
BOLT_LEFT = "8f14e45f-ceaa-4c5c-9a1d-2f8e5b1c7a10"
BOLT_RIGHT = "1b4e28ba-2fa1-4f2b-9a5b-6f0e3b7d9c21"
PLATE = "RECIPE-MOUNTING-PLATE"


def fixture_dict() -> dict:
    return json.loads((FIXTURES / "013-family-occurrence.v1.json").read_text(encoding="utf-8"))


def legacy_raw() -> str:
    return (FIXTURES / "013-legacy-project.v1.json").read_text(encoding="utf-8")


# ---------------------------------------------------------------- codec ----


def test_shared_fixture_validates_and_content_keys_match_the_js_codec():
    document = fr.load_family_fixture()
    assert document["codecVersion"] == fr.FAMILY_CODEC_VERSION
    assert [family["familyId"] for family in document["families"]] == [BOLT, PLATE]
    # Pinned by new ui/src/offline/familyOccurrence.test.ts; both adapters must
    # hash the same canonical bytes.
    assert document["families"][0]["contentKey"] == "fk1-90d37695a73b19ed"
    assert document["families"][1]["contentKey"] == "fk1-786b53ee1ff607f7"


def test_explicit_source_units_are_normalised_exactly_once():
    document = fr.load_family_fixture()
    bolt = document["families"][0]
    assert bolt["sourceUnit"] == "mm"
    assert fr.normalized_parameters(bolt["parameters"]) == {
        "head_across_flats_s": 13.0,
        "head_height_k": 5.3,
        "length": 30.0,
        "nominal_diameter": 8.0,
        "pitch": 1.25,
    }
    # Mixed units inside one family: 0.01 m thickness is 10 mm, not 0.01 mm.
    assert fr.normalized_parameters(document["families"][1]["parameters"])["thickness"] == pytest.approx(10.0)


def test_two_occurrences_keep_identity_and_pose_while_sharing_one_revision():
    document = fr.load_family_fixture()
    left = fr.resolve_occurrence(document, BOLT_LEFT)
    right = fr.resolve_occurrence(document, BOLT_RIGHT)

    assert left["occurrenceId"] != right["occurrenceId"]
    assert left["transform"]["translation"] == {"x": 20.0, "y": 0.0, "z": 0.0}
    assert right["transform"]["translation"] == {"x": 140.0, "y": 0.0, "z": 0.0}
    assert right["transform"]["rotation"] == {"axis": {"x": 0.0, "y": 0.0, "z": 1.0},
                                              "angleDeg": 90}

    assert left["definitionRevision"] == right["definitionRevision"] == 2
    assert left["familyId"] == right["familyId"] == BOLT

    assert left["effectiveParametersMm"]["length"] == 30.0
    assert right["effectiveParametersMm"]["length"] == 40.0
    assert right["overriddenParameters"] == ["length"]
    assert "length" in left["inheritedParameters"]
    assert "length" not in right["inheritedParameters"]

    assert left["effectiveMaterial"] == {"materialId": None}
    assert right["effectiveMaterial"] == {"materialId": "m-steel-109", "densityKgM3": 7850}
    assert left["materialInherited"] is True and right["materialInherited"] is False
    assert left["previewKey"] != right["previewKey"]


def test_a_parent_change_propagates_to_inherited_values_only():
    before = fr.load_family_fixture()
    result = fr.override_family_parameter(before, BOLT, "length", {"value": 35, "unit": "mm"})
    assert result["propagated"] == [BOLT_LEFT]
    assert result["detached"] == [BOLT_RIGHT]

    after = result["document"]
    family = next(row for row in after["families"] if row["familyId"] == BOLT)
    assert family["definitionRevision"] == 3
    assert family["contentKey"] != before["families"][0]["contentKey"]

    left = fr.resolve_occurrence(after, BOLT_LEFT)
    right = fr.resolve_occurrence(after, BOLT_RIGHT)
    assert left["effectiveParametersMm"]["length"] == 35.0
    assert right["effectiveParametersMm"]["length"] == 40.0  # detached value survives
    assert left["effectiveParametersMm"]["pitch"] == 1.25    # untouched value
    assert right["effectiveMaterial"] == {"materialId": "m-steel-109", "densityKgM3": 7850}
    stored = {row["occurrenceId"]: row for row in after["occurrences"]}
    assert stored[BOLT_LEFT]["definitionRevision"] == 3
    assert stored[BOLT_RIGHT]["definitionRevision"] == 2
    # The original document was not mutated.
    assert before["families"][0]["definitionRevision"] == 2


def test_detach_and_reattach_touch_one_occurrence_only():
    document = fr.load_family_fixture()
    families_before = json.dumps(document["families"], sort_keys=True)
    detached = fr.set_occurrence_override(document, BOLT_LEFT,
                                          {"parameters": {"length": {"value": 25, "unit": "mm"}}})
    assert json.dumps(detached["families"], sort_keys=True) == families_before
    assert fr.resolve_occurrence(detached, BOLT_LEFT)["effectiveParametersMm"]["length"] == 25.0
    assert fr.resolve_occurrence(detached, BOLT_RIGHT)["effectiveParametersMm"]["length"] == 40.0

    reattached = fr.clear_occurrence_override(detached, BOLT_LEFT, "length")
    assert fr.resolve_occurrence(reattached, BOLT_LEFT)["effectiveParametersMm"]["length"] == 30.0
    assert fr.resolve_occurrence(reattached, BOLT_RIGHT)["effectiveParametersMm"]["length"] == 40.0


def test_unknown_future_family_revision_is_refused_and_names_the_occurrence():
    future = fixture_dict()
    future["occurrences"][1]["definitionRevision"] = 9
    raw = json.dumps(future, indent=2)
    with pytest.raises(fr.UnknownFamilyRevisionError) as caught:
        fr.decode_family_document(raw)
    assert caught.value.occurrence_ids == [BOLT_RIGHT]
    assert BOLT_RIGHT in str(caught.value)
    assert json.dumps(future, indent=2) == raw  # nothing rewritten


def test_future_codec_version_and_tampered_content_key_are_refused():
    future_codec = fixture_dict() | {"codecVersion": 2}
    with pytest.raises(fr.UnsupportedCodecVersion):
        fr.validate_family_document(future_codec)
    tampered = fixture_dict()
    tampered["families"][0]["contentKey"] = "fk1-0000000000000000"
    with pytest.raises(fr.FamilyCodecError, match="contentKey"):
        fr.validate_family_document(tampered)


def test_unresolved_reference_is_preserved_for_explicit_repair():
    document = fixture_dict()
    document["occurrences"][0]["familyId"] = "FAMILY-NOT-IN-THIS-BUILD"
    decoded = fr.decode_family_document(json.dumps(document))
    assert decoded["occurrences"][0]["familyId"] == "FAMILY-NOT-IN-THIS-BUILD"
    assert any(BOLT_LEFT in item for item in fr.unresolved_references(decoded))
    with pytest.raises(fr.FamilyCodecError, match="unresolved family"):
        fr.resolve_occurrence(decoded, BOLT_LEFT)


# ------------------------------------------------------------ migration ----


def test_migration_preserves_static_geometry_and_unit_provenance():
    original = json.loads(legacy_raw())
    result = fr.migrate_legacy_project_document(legacy_raw())
    assert result["changed"] is True
    migrated = json.loads(result["raw"])
    # Static geometry is preserved exactly where it was.
    assert migrated["bodyParts"] == original["bodyParts"]

    occurrences = result["document"]["occurrences"]
    assert [row["occurrenceId"] for row in occurrences] == ["legacy-plate", "legacy-boss"]
    for row in occurrences:
        assert row["familyId"] is None
        assert row["definitionRevision"] == 0
        assert row["staticGeometry"]["bodyObjectId"] == row["occurrenceId"]
    # Untagged legacy rows keep the documented SI interpretation.
    assert occurrences[0]["unitProvenance"] == {"unit": "m", "source": "legacy-persisted-si"}
    # A row that did tag its unit keeps it and records why it is believed.
    assert occurrences[1]["unitProvenance"] == {"unit": "mm",
                                                "source": "explicit-scene-length-unit"}
    assert occurrences[1]["staticGeometry"]["size"] == {"x": 0.02, "y": 0.02, "z": 0.03}
    assert len(result["diagnostics"]) == 2


def test_migration_replays_twice_without_drift_and_undoes_exactly():
    first = fr.migrate_legacy_project_document(legacy_raw())
    second = fr.migrate_legacy_project_document(first["raw"])
    assert second["changed"] is False
    assert second["raw"] == first["raw"]
    assert second["document"] == first["document"]
    assert json.loads(first["undoRaw"]) == json.loads(legacy_raw())


def test_adopting_a_static_occurrence_keeps_uuid_and_pose():
    migrated = fr.migrate_legacy_project_document(legacy_raw())
    family = fixture_dict()["families"][1]
    adopted = fr.adopt_family_for_static_occurrence(migrated["document"], "legacy-plate", family)
    occurrence = next(row for row in adopted["occurrences"]
                      if row["occurrenceId"] == "legacy-plate")
    assert occurrence["familyId"] == PLATE
    assert occurrence["transform"]["translation"] == {"x": 0.0, "y": 0.0, "z": 0.0}
    assert "staticGeometry" not in occurrence
    assert occurrence["revision"] == 2
    assert fr.resolve_occurrence(adopted, "legacy-plate")["effectiveParametersMm"]["length"] == 120.0
    other = next(row for row in adopted["occurrences"] if row["occurrenceId"] == "legacy-boss")
    assert other["familyId"] is None


# ------------------------------------------------------ CAD document store --


def bolt_parameters() -> dict:
    return {
        "nominal_diameter": {"value": 8, "unit": "mm"},
        "pitch": {"value": 1.25, "unit": "mm"},
        "length": {"value": 30, "unit": "mm"},
    }


@pytest.fixture()
def store(tmp_path):
    return DocumentStore(tmp_path / "docs")


def _occurrence(occurrence_id: str, *, revision: int, x_mm: float) -> dict:
    return {
        "occurrenceId": occurrence_id,
        "name": f"Bolt {occurrence_id[-4:]}",
        "revision": 1,
        "definitionRevision": revision,
        "transform": {
            "frame": "world",
            "unit": "mm",
            "translation": {"x": x_mm, "y": 0, "z": 0},
        },
        "overrides": {},
    }


def test_a_cad_document_can_be_one_family_definition(store):
    document = store.create(
        "Hexagon head screw M8x30", {"kind": "box", "length": 30, "width": 8, "height": 8},
        material_id="m1", density_kg_m3=7870,
    )
    attached = store.attach_family(document["id"], BOLT, bolt_parameters())
    family = attached["family"]
    assert family["familyId"] == BOLT
    assert family["definitionRevision"] == 1
    assert family["source"] == {"kind": "cad-document", "documentId": document["id"],
                                "documentRevision": 1}
    assert attached["unit_provenance"] == {"unit": "mm", "source": "family-definition"}

    resolved = store.resolve_family_occurrence(document["id"],
                                               _occurrence(BOLT_LEFT, revision=1, x_mm=20))
    assert resolved["familyId"] == BOLT
    assert resolved["definitionRevision"] == 1
    assert resolved["effectiveParametersMm"] == {"length": 30.0, "nominal_diameter": 8.0,
                                                 "pitch": 1.25}
    assert resolved["effectiveMaterial"] == {"materialId": "m1", "densityKgM3": 7870}

    # Re-attaching is an edit: the definition revision moves so cached previews
    # for the previous revision can never be reused.
    edited = store.attach_family(document["id"], BOLT,
                                 {**bolt_parameters(), "length": {"value": 40, "unit": "mm"}})
    assert edited["family"]["definitionRevision"] == 2
    assert edited["family"]["contentKey"] != family["contentKey"]


def test_a_newer_family_revision_is_refused_without_touching_the_document(store):
    document = store.create("Hexagon head screw M8x30",
                            {"kind": "box", "length": 30, "width": 8, "height": 8})
    store.attach_family(document["id"], BOLT, bolt_parameters())
    path = store.root / f"{document['id']}.json"
    before = path.read_bytes()

    with pytest.raises(UnsupportedFamilyRevision) as caught:
        store.resolve_family_occurrence(document["id"],
                                        _occurrence(BOLT_RIGHT, revision=9, x_mm=140))
    assert caught.value.occurrence_ids == [BOLT_RIGHT]
    assert caught.value.payload()["error"] == "unsupported_family_revision"
    assert path.read_bytes() == before


def test_a_document_without_a_family_keeps_its_static_geometry_and_unit(store):
    document = store.create("Legacy plate", {"kind": "box", "length": 120, "width": 60,
                                             "height": 10})
    assert document["family"] is None
    assert document["unit_provenance"] == {"unit": "mm", "source": "document-unit"}
    assert store.family_definition(document["id"]) is None
    with pytest.raises(Exception, match="not a family definition"):
        store.resolve_family_occurrence(document["id"],
                                        _occurrence(BOLT_LEFT, revision=1, x_mm=0))
    assert document["spec"] == {"kind": "box", "length": 120, "width": 60, "height": 10}


def test_schema_migration_records_family_absence_for_a_historical_file(tmp_path):
    root = tmp_path / "docs"
    root.mkdir()
    document_id = str(uuid.uuid4())
    # v1 record: no family, no unit_provenance, drawing absent.
    legacy = {
        "schema_version": 1,
        "id": document_id,
        "name": "Historical plate",
        "revision": 1,
        "spec": {"kind": "box", "length": 120, "width": 60, "height": 10},
        "material_id": "m1",
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
    }
    (root / f"{document_id}.json").write_text(json.dumps(legacy), encoding="utf-8")
    opened = DocumentStore(root).get(document_id)
    assert opened["family"] is None
    assert opened["unit_provenance"] == {"unit": "mm", "source": "legacy-document-unit"}
    assert opened["spec"] == legacy["spec"]
    assert opened["schema_version"] == DocumentStore.SCHEMA_VERSION


def test_the_shared_fixture_bolt_matches_the_pr19_mechanical_library_record():
    """The fixture's authored values are the PR #19 library's SI values x1000."""
    # src/Mechanical/Library.cpp kHexBolts M8 row: d=8, pitch=1.25, s=13, k=5.3
    # and kStandardLengths 30, stored in the C++ library in metres.
    library_metres = {
        "nominal_diameter": 0.008,
        "pitch": 0.00125,
        "length": 0.030,
        "head_height_k": 0.0053,
        "head_across_flats_s": 0.013,
    }
    family = fr.load_family_fixture()["families"][0]
    for name, metres in library_metres.items():
        authored = family["parameters"][name]
        assert authored["unit"] == "mm"
        assert fr.parameter_mm(authored) == pytest.approx(metres * 1000.0, rel=1e-12)


@pytest.mark.parametrize("material,expected", [
    ({"materialId": None}, {"materialId": None}),
    ({"materialId": "unknown"}, {"materialId": "unknown"}),
    ({"materialId": "m1"}, {"materialId": "m1"}),
    ({"materialId": "al", "densityKgM3": 2700}, {"materialId": "al", "densityKgM3": 2700}),
])
def test_density_belongs_to_selected_material_after_roundtrip(material, expected):
    document = fr.validate_family_document(fixture_dict())
    oid = next(row["occurrenceId"] for row in document["occurrences"] if row["familyId"] == PLATE)
    changed = fr.set_occurrence_override(document, oid, {"material": material})
    reopened = fr.decode_family_document(fr.encode_family_document(changed))
    resolved = fr.resolve_occurrence(reopened, oid)
    assert resolved["materialInherited"] is False
    assert resolved["effectiveMaterial"] == expected

    # A later recipe edit must not change a non-inherited material.
    parent = next(row for row in reopened["families"] if row["familyId"] == PLATE)
    parent["material"]["densityKgM3"] = 7999
    parent["material"]["revision"] += 1
    parent["definitionRevision"] += 1
    parent["contentKey"] = fr.family_content_key(parent)
    edited = fr.decode_family_document(fr.encode_family_document(reopened))
    assert fr.resolve_occurrence(edited, oid)["effectiveMaterial"] == expected


@pytest.mark.parametrize("density", [-1, 0])
def test_nonpositive_family_density_rejected_atomically(density):
    document = fr.validate_family_document(fixture_dict())
    oid = next(row["occurrenceId"] for row in document["occurrences"] if row["familyId"] == PLATE)
    with pytest.raises(fr.FamilyCodecError, match="positive finite"):
        fr.set_occurrence_override(document, oid, {"material": {"materialId": "al", "densityKgM3": density}})
    bad = fixture_dict()
    bad["families"][1]["material"]["densityKgM3"] = density
    with pytest.raises(fr.FamilyCodecError, match="positive finite"):
        fr.validate_family_document(bad)
    assert fr.resolve_occurrence(document, oid)["effectiveMaterial"] == {"materialId": "m1", "densityKgM3": 7870}
