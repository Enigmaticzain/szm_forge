"""Assignment 005 — canonical part and revision contract, CAD-side adapter.

Consumes the same serialized fixture as the TypeScript project adapter:
``tests/fixtures/005-part-contract.v1.json``.

Standard-library only (DocumentStore + the contract adapter import no CAD
kernel), so this suite runs without fastapi/trimesh/OCP installed.
"""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
import uuid
from pathlib import Path

from cad_service.documents import DocumentError, DocumentStore, UnsupportedSchema
from cad_service.part_contract import (
    FIXTURE_PATH,
    PART_CONTRACT_VERSION,
    PartContractError,
    definition_from_document,
    document_payload_for_definition,
    is_result_current,
    load_part_contract,
    result_key_for,
    update_occurrence_placement,
    validate_part_contract,
    verify_fixture_results,
)


class PartContractFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = load_part_contract(FIXTURE_PATH)

    def test_fixture_is_a_versioned_contract_with_two_occurrences(self):
        self.assertEqual(self.contract["contractVersion"], PART_CONTRACT_VERSION)
        self.assertEqual(len(self.contract["definitions"]), 1)
        self.assertEqual(len(self.contract["occurrences"]), 2)
        first, second = self.contract["occurrences"]
        self.assertEqual(first["definitionId"], second["definitionId"])
        self.assertEqual(first["placement"]["unit"], "mm")
        self.assertEqual(second["placement"]["unit"], "mm")
        self.assertNotEqual(first["placement"]["translation"], second["placement"]["translation"])
        self.assertEqual(len(self.contract["results"]), 1)
        self.assertEqual(self.contract["results"][0]["key"]["shapeRevision"],
                         self.contract["definitions"][0]["shapeRevision"])

    def test_fixture_mass_result_matches_independent_analytic_reference(self):
        # 120 x 60 x 10 mm = 72 000 mm3; 7.2e-5 m3 x 7870 kg/m3 = 0.56664 kg.
        verify_fixture_results(self.contract)
        result = self.contract["results"][0]
        self.assertAlmostEqual(result["values"]["volume_mm3"], 72000.0, places=9)
        self.assertAlmostEqual(result["values"]["mass_kg"], 0.56664, places=12)

    def test_moving_one_occurrence_leaves_the_sibling_untouched(self):
        _, sibling_before = self.contract["occurrences"]
        definition_before = self.contract["definitions"][0]
        snapshot = copy.deepcopy(self.contract)

        moved = update_occurrence_placement(
            self.contract, "occ-plate-left",
            {"frame": "world", "unit": "mm",
             "translation": {"x": 25, "y": 0, "z": 0},
             "rotation": {"axis": {"x": 0, "y": 1, "z": 0}, "angleDeg": 45}},
        )

        # Sibling placement: same object, same values, same revision.
        self.assertIs(moved["occurrences"][1], sibling_before)
        self.assertEqual(moved["occurrences"][1]["revision"], 1)
        self.assertEqual(moved["occurrences"][1]["placement"]["translation"],
                         {"x": 140.0, "y": 0.0, "z": 0.0})
        # Moved occurrence: identity kept, revision bumped, placement replaced.
        self.assertEqual(moved["occurrences"][0]["instanceId"], "occ-plate-left")
        self.assertEqual(moved["occurrences"][0]["revision"], 2)
        self.assertEqual(moved["occurrences"][0]["placement"]["translation"],
                         {"x": 25.0, "y": 0.0, "z": 0.0})
        # Definitions, results and the input contract are untouched.
        self.assertIs(moved["definitions"][0], definition_before)
        self.assertIs(moved["results"], self.contract["results"])
        self.assertEqual(self.contract, snapshot)
        # Placement is not part of the result key: still current.
        self.assertTrue(is_result_current(moved["results"][0], moved["definitions"]))

    def test_rejects_unknown_occurrences_and_invalid_placements(self):
        with self.assertRaisesRegex(PartContractError, "Unknown part occurrence"):
            update_occurrence_placement(self.contract, "occ-missing",
                                        {"frame": "world", "unit": "mm",
                                         "translation": {"x": 0, "y": 0, "z": 0}})
        with self.assertRaisesRegex(PartContractError, "translation"):
            update_occurrence_placement(self.contract, "occ-plate-left",
                                        {"frame": "world", "unit": "mm",
                                         "translation": {"x": float("nan"), "y": 0, "z": 0}})
        with self.assertRaisesRegex(PartContractError, "unit"):
            update_occurrence_placement(self.contract, "occ-plate-left",
                                        {"frame": "world", "unit": "inch",
                                         "translation": {"x": 0, "y": 0, "z": 0}})
        with self.assertRaisesRegex(PartContractError, "world frame"):
            update_occurrence_placement(self.contract, "occ-plate-left",
                                        {"frame": "tool", "unit": "mm",
                                         "translation": {"x": 0, "y": 0, "z": 0}})
        # A rejected mutation left the contract exactly as it was.
        self.assertEqual(self.contract["occurrences"][0]["revision"], 1)

    def test_result_currency_is_keyed_to_shape_and_material_revisions(self):
        result = self.contract["results"][0]
        self.assertTrue(is_result_current(result, self.contract["definitions"]))

        rescaled = copy.deepcopy(self.contract)
        rescaled["definitions"][0]["shapeRevision"] += 1
        self.assertFalse(is_result_current(result, rescaled["definitions"]))
        self.assertEqual(result_key_for(rescaled["definitions"][0])["shapeRevision"], 3)

        reMaterialed = copy.deepcopy(self.contract)
        reMaterialed["definitions"][0]["material"]["revision"] += 1
        self.assertFalse(is_result_current(result, reMaterialed["definitions"]))

        foreign = copy.deepcopy(result)
        foreign["key"]["definitionId"] = "def-other"
        self.assertFalse(is_result_current(foreign, self.contract["definitions"]))

    def test_unknown_future_contract_versions_are_refused(self):
        with self.assertRaisesRegex(PartContractError, "schema v2 unsupported"):
            validate_part_contract({**self.contract, "contractVersion": 2})
        with self.assertRaisesRegex(PartContractError, "schema v99 unsupported"):
            validate_part_contract({**self.contract, "contractVersion": 99})
        with self.assertRaisesRegex(PartContractError, "contractVersion must be an integer"):
            validate_part_contract({**self.contract, "contractVersion": "1"})
        with self.assertRaisesRegex(PartContractError, "duplicate instanceId"):
            validate_part_contract({**self.contract, "occurrences": [
                self.contract["occurrences"][0], self.contract["occurrences"][1],
                {**self.contract["occurrences"][1], "name": "Copy"}]})
        with self.assertRaisesRegex(PartContractError, "does not match any definition"):
            validate_part_contract({**self.contract, "occurrences": [
                {**self.contract["occurrences"][0], "definitionId": "def-nope"}]})


class CadDocumentAdapterTests(unittest.TestCase):
    """The fixture's authored definition materialises as a real CAD record."""

    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory(prefix="szm-part-contract-")
        self.store = DocumentStore(self.tempdir.name)
        self.contract = load_part_contract(FIXTURE_PATH)

    def tearDown(self):
        self.tempdir.cleanup()

    def test_definition_materialises_into_a_v2_document(self):
        definition = self.contract["definitions"][0]
        created = self.store.create(**document_payload_for_definition(definition))

        self.assertEqual(created["schema_version"], DocumentStore.SCHEMA_VERSION)
        self.assertEqual(created["unit"], "mm")
        self.assertEqual(created["coordinate_frame"], "definition-local")
        self.assertEqual(created["material_id"], "m1")
        self.assertEqual(created["density_kg_m3"], 7870)
        self.assertEqual(created["revision"], 1)
        # Authored spec numbers are stored verbatim — no rescaling on the way in.
        self.assertEqual(created["spec"], definition["spec"])

        # Read back through the store: source identity + revision for the contract.
        reopened = self.store.get(created["id"])
        mapped = definition_from_document(reopened, definition_id=definition["definitionId"])
        self.assertEqual(mapped["source"],
                         {"kind": "cad-document", "documentId": created["id"],
                          "documentRevision": 1})
        self.assertEqual(mapped["shapeRevision"], 1)
        self.assertEqual(mapped["unit"], "mm")
        self.assertEqual(mapped["spec"], definition["spec"])

        # Document edit bumps the revision → keyed results go stale.
        updated = self.store.update(created["id"], 1,
                                    spec={**definition["spec"], "length": 140})
        self.assertEqual(updated["revision"], 2)
        remapped = definition_from_document(updated, definition_id=definition["definitionId"])
        self.assertFalse(is_result_current(self.contract["results"][0], [remapped]))

    def test_unsupported_units_and_frames_are_refused(self):
        payload = document_payload_for_definition(self.contract["definitions"][0])
        with self.assertRaisesRegex(DocumentError, "unsupported CAD document unit"):
            self.store.create(**{**payload, "unit": "m"})
        with self.assertRaisesRegex(DocumentError, "coordinate frame"):
            self.store.create(**{**payload, "coordinate_frame": "  "})


class DocumentSchemaMigrationTests(unittest.TestCase):
    """Versioned contract + migration: old records keep their interpretation,
    unknown future schemas refuse a destructive rewrite."""

    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory(prefix="szm-part-contract-")
        self.store = DocumentStore(self.tempdir.name)

    def tearDown(self):
        self.tempdir.cleanup()

    def _write_raw(self, document: dict) -> Path:
        path = Path(self.tempdir.name) / f"{document['id']}.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        return path

    def test_v1_document_without_unit_metadata_migrates_in_place(self):
        document_id = str(uuid.uuid4())
        spec = {"kind": "box", "length": 20, "width": 10, "height": 5}
        path = self._write_raw({
            "schema_version": 1,
            "id": document_id,
            "name": "legacy-box",
            "revision": 7,
            "spec": spec,
            "material_id": "MAT-STEEL-STRUCT",
            "density_kg_m3": 7850,
            "created_at": "2026-01-01T00:00:00+00:00",
            "updated_at": "2026-01-01T00:00:00+00:00",
            "derived_mesh": {"state": "current", "source_revision": 7},
        })

        migrated = self.store.get(document_id)

        # Previous interpretation preserved: numbers, revision, material and
        # derived-mesh state untouched; only the explicit unit/frame stamped.
        self.assertEqual(migrated["schema_version"], DocumentStore.SCHEMA_VERSION)
        self.assertEqual(migrated["unit"], "mm")
        self.assertEqual(migrated["coordinate_frame"], "definition-local")
        self.assertEqual(migrated["spec"], spec)
        self.assertEqual(migrated["revision"], 7)
        self.assertEqual(migrated["material_id"], "MAT-STEEL-STRUCT")
        self.assertEqual(migrated["density_kg_m3"], 7850)
        self.assertEqual(migrated["derived_mesh"], {"state": "current", "source_revision": 7})
        # Migration is persisted once, so a reopen sees the current schema directly.
        on_disk = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["schema_version"], DocumentStore.SCHEMA_VERSION)
        self.assertEqual(self.store.get(document_id), migrated)

    def test_v0_document_migrates_to_v2_with_explicit_units(self):
        document_id = str(uuid.uuid4())
        spec = {"kind": "box", "length": 10, "width": 8, "height": 4}
        path = self._write_raw({"id": document_id, "name": "prototype", "spec": spec})

        migrated = self.store.get(document_id)

        self.assertEqual(migrated["schema_version"], DocumentStore.SCHEMA_VERSION)
        self.assertEqual(migrated["unit"], "mm")
        self.assertEqual(migrated["coordinate_frame"], "definition-local")
        self.assertEqual(migrated["spec"], spec)
        self.assertEqual(migrated["revision"], 1)
        self.assertEqual(migrated["derived_mesh"]["state"], "invalidated_by_schema_migration")
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["schema_version"], DocumentStore.SCHEMA_VERSION)

    def test_unknown_future_document_schema_is_refused_without_rewrite(self):
        document_id = str(uuid.uuid4())
        path = self._write_raw({
            "schema_version": 99,
            "id": document_id,
            "name": "from-the-future",
            "spec": {"kind": "box", "length": 1, "width": 1, "height": 1},
        })
        before = path.read_bytes()

        with self.assertRaises(UnsupportedSchema):
            self.store.get(document_id)
        with self.assertRaises(UnsupportedSchema):
            self.store.list()

        # Non-destructive: the newer file is byte-for-byte untouched.
        self.assertEqual(path.read_bytes(), before)

    def test_unknown_future_schema_also_blocks_creates_in_the_same_store(self):
        # get/list refuse; create only ever writes a new file, never rewrites
        # the future one — verify the future file stays untouched either way.
        document_id = str(uuid.uuid4())
        path = self._write_raw({"schema_version": DocumentStore.SCHEMA_VERSION + 1, "id": document_id,
                                "name": "future", "spec": {"kind": "box",
                                                           "length": 1, "width": 1, "height": 1}})
        before = path.read_bytes()
        created = self.store.create("new-record",
                                    {"kind": "box", "length": 2, "width": 2, "height": 2})
        self.assertEqual(created["schema_version"], DocumentStore.SCHEMA_VERSION)
        self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
