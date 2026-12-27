"""Selective CAD-result validity, migration and delayed-completion regressions."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from cad_service import main
from cad_service.documents import DocumentStore
from cad_service.result_validity import (
    ResultRequestRegistry,
    ResultValidityError,
    StaleResultError,
    UnsupportedDocumentSchema,
    UnsupportedValidityVersion,
    document_fingerprints,
    migrate_result_validity,
    result_is_current,
    result_stale_reason,
)


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "document_revisions"


def load_fixture(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sample_document() -> dict:
    return {
        "schema_version": 3,
        "id": "d8de66f4-f375-4828-80ac-7364d2d3a001",
        "name": "selective-validity fixture",
        "revision": 1,
        "unit": "mm",
        "coordinate_frame": "definition-local",
        "spec": {
            "kind": "assembly",
            "items": [
                {
                    "label": "plate",
                    "spec": {"kind": "box", "length": 100.0, "width": 60.0, "height": 6.0},
                    "x": 0.0,
                    "y": 0.0,
                    "z": 0.0,
                    "rx": 0.0,
                    "ry": 0.0,
                    "rz": 0.0,
                    "pattern": None,
                },
            ],
        },
        "material_id": "MAT-STEEL",
        "density_kg_m3": 7850.0,
        "material_snapshot": {
            "material_id": "MAT-STEEL",
            "density_kg_m3": 7850.0,
            "source": "synthetic test fixture",
        },
    }


def publish_sample_results(document: dict) -> dict[str, dict]:
    registry = ResultRequestRegistry()
    # Match the actual pattern multiplicity in the historical compact bill.
    items = document["spec"].get("items")
    quantity = (items[0].get("pattern") or {}).get("count", 1) if items else 1
    values = {
        "mass": {"mass_kg": 0.2826 * quantity, "units": "kg"},
        "volume": {"volume_mm3": 36000 * quantity, "units": "mm^3"},
        "bounds": {"min_mm": [-50, -30, -3], "max_mm": [50, 30, 3], "units": "mm"},
        "bom": {"bom": [{"quantity": quantity, "unit_volume_mm3": 36000}],
                "total": {"count": quantity, "volume_mm3": 36000 * quantity,
                          "mass_kg": 0.2826 * quantity, "mass_complete": True}},
    }
    results = {}
    for kind, value in values.items():
        if kind == "bom" and not items:
            continue  # BOM requests require a root assembly.
        request = registry.begin(document, kind, request_id=f"initial-{kind}")
        results[kind] = registry.publish(document, request, value)
    return results


class ResultValidityTests(unittest.TestCase):
    def test_invalid_measurement_rejected_on_both_publish_and_reopen(self):
        document = sample_document()
        records = publish_sample_results(document)
        registry = ResultRequestRegistry()
        for kind, invalid in (
            ("volume", None), ("volume", {}), ("volume", {"fixture_value": "volume"}),
            ("volume", {"volume_mm3": 0}), ("volume", {"volume_mm3": -1}),
            ("volume", {"volume_mm3": True}), ("volume", {"volume_mm3": "5"}),
            ("volume", {"volume_mm3": float("nan")}), ("volume", {"volume_mm3": float("inf")}),
            ("volume", {"volume_mm3": 36000, "units": "m^3"}),
            ("volume", {"volume_mm3": 36000, "result_id": []}),
            ("mass", {"mass_kg": None}), ("mass", {"mass_kg": 1, "units": "g"}),
            ("mass", {"volume_mm3": 36000}),
            ("bounds", {"min_mm": [2, 3, 4], "max_mm": [1, 5, 6], "units": "mm"}),
            ("bounds", {"min_mm": [2, 3], "max_mm": [4, 5], "units": "mm"}),
            ("bom", {"bom": [], "total": {}}),
        ):
            with self.subTest(kind=kind, invalid=invalid):
                request = registry.begin(document, kind)
                with self.assertRaises(ResultValidityError):
                    registry.publish(document, request, invalid)
                # Old schema 3 records might lack a digest. Validate the payload itself.
                record = records[kind].copy()
                record.pop("value_sha256", None)
                record["value"] = invalid
                self.assertEqual(result_stale_reason(document, record), "invalid_result_value")

    def test_valid_legacy_measurements_and_new_result_integrity(self):
        doc = sample_document()
        record = publish_sample_results(doc)["volume"]
        changed = deepcopy(record)
        changed["value"]["volume_mm3"] = 123
        self.assertEqual(result_stale_reason(doc, changed), "invalid_result_value")
        record.pop("value_sha256")
        del record["value"]["units"]  # explicit unit remains in the historical field name
        self.assertTrue(result_is_current(doc, record))

    def test_historical_schema_fixtures_migrate_stale_and_idempotently(self):
        paths = sorted(FIXTURE_DIR.glob("*.json"))
        self.assertEqual(len(paths), 5, "the regression set covers schema 0, both schema-2 shapes, 1 and 3")

        for path in paths:
            with self.subTest(fixture=path.name):
                original = load_fixture(path)
                snapshot = deepcopy(original)
                migrated = migrate_result_validity(original)
                repeated = migrate_result_validity(migrated)

                self.assertEqual(original, snapshot, "migration must not mutate the caller's copy")
                self.assertEqual(repeated, migrated, "running migration twice must not drift")
                self.assertEqual(migrated["result_validity_version"], 1)
                self.assertEqual(migrated.get("schema_version", 0), original.get("schema_version", 0))
                self.assertEqual(migrated["spec"], original["spec"])

                if "derived_mesh" in original:
                    self.assertEqual(
                        migrated["derived_mesh"],
                        original["derived_mesh"],
                        "the existing revision-stamped display mesh contract is out of scope",
                    )

                before = original.get("derived_results")
                after = migrated.get("derived_results")
                if before is None:
                    self.assertIsNone(after)
                    continue

                if isinstance(after, dict) and "state" in after:
                    self.assertEqual(after["state"], "stale")
                    self.assertEqual(after.get("legacy_state"), "current")
                    self.assertIn("mass_kg", after.get("summary", {}))
                    self.assertFalse(result_is_current(migrated, after))
                elif isinstance(after, dict):
                    self.assertTrue(after)
                    for record in after.values():
                        if isinstance(record, dict):
                            self.assertEqual(record["validity"]["state"], "stale")
                            self.assertFalse(result_is_current(migrated, record))
                if "input_revisions" in original:
                    old_result = original["derived_results"]["mass-request-1"]
                    new_result = migrated["derived_results"]["mass-request-1"]
                    self.assertEqual(new_result["input_revisions"], old_result["input_revisions"])

    def test_flat_summary_is_idempotent(self):
        document = sample_document()
        document["derived_results"] = {"volume_mm3": 36000}
        migrated = migrate_result_validity(document)
        self.assertEqual(migrated["derived_results"]["validity"]["state"], "stale")
        self.assertEqual(migrate_result_validity(migrated), migrated)

    def test_assembly_inside_boolean_affects_geometry(self):
        doc = sample_document()
        doc["spec"] = {"kind": "boolean", "op": "cut", "a": doc["spec"],
                       "b": {"kind": "box", "length": 10, "width": 5, "height": 2}}
        registry = ResultRequestRegistry()
        with self.assertRaises(ResultValidityError):
            registry.publish(doc, registry.begin(doc, "bom"), publish_sample_results(sample_document())["bom"]["value"])
        results = publish_sample_results(doc)
        doc["spec"]["a"]["items"][0]["x"] = 10
        self.assertFalse(result_is_current(doc, results["mass"]))

    def test_display_mesh_cache_state_is_preserved_by_result_migration(self):
        document = sample_document()
        document["derived_mesh"] = {
            "state": "current",
            "source_revision": 1,
            "role": "surface_rendering_only",
        }
        migrated = migrate_result_validity(document)
        self.assertEqual(migrated["derived_mesh"], document["derived_mesh"])

    def test_current_flag_without_value_or_strict_version_is_stale(self):
        document = sample_document()
        verified = publish_sample_results(document)["mass"]
        missing_value = deepcopy(verified)
        del missing_value["value"]
        self.assertEqual(result_stale_reason(document, missing_value), "missing_result_value")
        boolean_version = deepcopy(verified)
        boolean_version["validity_version"] = True
        self.assertEqual(result_stale_reason(document, boolean_version), "missing_validity_version")

    def test_unverified_result_record_container_is_migrated_stale(self):
        document = sample_document()
        document["derived_result_records"] = {
            "legacy-mass": {
                "id": "legacy-mass",
                "kind": "mass",
                "value": {"mass_kg": 0.2826},
                "dependencies": ["geometry", "material"],
            }
        }
        migrated = migrate_result_validity(document)
        record = migrated["derived_result_records"]["legacy-mass"]
        self.assertEqual(record["validity"]["state"], "stale")
        self.assertFalse(result_is_current(migrated, record))
        self.assertEqual(migrate_result_validity(migrated), migrated)

    def test_unknown_future_schema_and_validity_versions_are_rejected_unchanged(self):
        future_document = {
            "schema_version": 4,
            "id": "d8de66f4-f375-4828-80ac-7364d2d3a004",
            "revision": 1,
            "spec": {"kind": "box", "length": 10, "width": 10, "height": 10},
            "derived_results": {"state": "current", "summary": {"mass_kg": 1.0}},
        }
        before = deepcopy(future_document)
        with self.assertRaises(UnsupportedDocumentSchema):
            migrate_result_validity(future_document)
        self.assertEqual(future_document, before)

        future_validity = {**sample_document(), "result_validity_version": 2}
        before = deepcopy(future_validity)
        with self.assertRaises(UnsupportedValidityVersion):
            migrate_result_validity(future_validity)
        self.assertEqual(future_validity, before)

    def test_fingerprints_are_deterministic_and_ignore_revision_or_display_metadata(self):
        original = sample_document()
        reordered = json.loads(json.dumps(original, sort_keys=True))
        reordered["revision"] = 72
        reordered["updated_at"] = "2030-01-01T00:00:00Z"
        reordered["derived_results"] = {"state": "stale", "summary": {"mass_kg": -1}}

        self.assertEqual(document_fingerprints(original), document_fingerprints(reordered))

    def test_geometry_material_and_pose_have_independent_fingerprints(self):
        original = sample_document()
        initial = document_fingerprints(original)

        density_edit = deepcopy(original)
        density_edit["density_kg_m3"] = 9000.0
        density_edit["material_snapshot"]["density_kg_m3"] = 9000.0
        after_density = document_fingerprints(density_edit)
        self.assertEqual(initial["geometry"], after_density["geometry"])
        self.assertNotEqual(initial["material"], after_density["material"])
        self.assertEqual(initial["pose"], after_density["pose"])

        translation = deepcopy(original)
        translation["spec"]["items"][0]["x"] = 25.0
        after_translation = document_fingerprints(translation)
        self.assertEqual(initial["geometry"], after_translation["geometry"])
        self.assertEqual(initial["material"], after_translation["material"])
        self.assertNotEqual(initial["pose"], after_translation["pose"])

        geometry_edit = deepcopy(original)
        geometry_edit["spec"]["items"][0]["spec"]["height"] = 8.0
        after_geometry = document_fingerprints(geometry_edit)
        self.assertNotEqual(initial["geometry"], after_geometry["geometry"])

    def test_density_edit_invalidates_mass_and_bom_only(self):
        document = sample_document()
        results = publish_sample_results(document)
        self.assertTrue(all(result_is_current(document, result) for result in results.values()))

        changed = deepcopy(document)
        changed["revision"] = 2
        changed["density_kg_m3"] = 9000.0
        changed["material_snapshot"]["density_kg_m3"] = 9000.0

        stale = {kind for kind, result in results.items() if not result_is_current(changed, result)}
        self.assertEqual(stale, {"mass", "bom"})
        self.assertTrue(result_is_current(changed, results["volume"]))
        self.assertTrue(result_is_current(changed, results["bounds"]))
        self.assertEqual(result_stale_reason(changed, results["mass"]), "input_fingerprint_changed:material")

    def test_translation_preserves_mass_and_recomputes_bounds(self):
        document = sample_document()
        results = publish_sample_results(document)
        translated = deepcopy(document)
        translated["revision"] = 2
        translated["spec"]["items"][0]["x"] = 25.0

        self.assertTrue(result_is_current(translated, results["mass"]))
        self.assertTrue(result_is_current(translated, results["volume"]))
        self.assertTrue(result_is_current(translated, results["bom"]))
        self.assertFalse(result_is_current(translated, results["bounds"]))
        self.assertEqual(result_stale_reason(translated, results["bounds"]), "input_fingerprint_changed:pose")

    def test_geometry_edit_invalidates_all_geometry_dependent_results(self):
        document = sample_document()
        results = publish_sample_results(document)
        edited = deepcopy(document)
        edited["revision"] = 2
        edited["spec"]["items"][0]["spec"]["height"] = 8.0

        self.assertFalse(result_is_current(edited, results["mass"]))
        self.assertFalse(result_is_current(edited, results["volume"]))
        self.assertFalse(result_is_current(edited, results["bounds"]))
        self.assertFalse(result_is_current(edited, results["bom"]))

    def test_assembly_pattern_repositioning_changes_pose_not_mass(self):
        document = sample_document()
        document["spec"]["items"][0]["pattern"] = {
            "mode": "polar",
            "count": 4,
            "radius": 10.0,
            "start_deg": 0.0,
            "dx": 0.0,
            "dy": 0.0,
            "dz": 0.0,
        }
        results = publish_sample_results(document)
        repositioned = deepcopy(document)
        repositioned["revision"] = 2
        repositioned["spec"]["items"][0]["pattern"]["radius"] = 20.0

        self.assertTrue(result_is_current(repositioned, results["mass"]))
        self.assertTrue(result_is_current(repositioned, results["bom"]))
        self.assertFalse(result_is_current(repositioned, results["bounds"]))
        self.assertEqual(
            result_stale_reason(repositioned, results["bounds"]),
            "input_fingerprint_changed:pose",
        )

    def test_builtin_dependency_contract_rejects_overbroad_mass_inputs(self):
        document = sample_document()
        registry = ResultRequestRegistry()
        with self.assertRaisesRegex(ResultValidityError, "mass.*depends on geometry, material"):
            registry.begin(
                document,
                "mass",
                request_id="too-broad-mass",
                dependencies=("geometry", "material", "placement", "membership"),
            )
        # The older v2 labels map onto the explicit v1 fingerprint domains.
        bounds = registry.begin(
            document,
            "envelope",
            request_id="canonical-envelope",
            dependencies=("geometry", "placement", "membership"),
        )
        self.assertEqual(bounds.dependencies, ("geometry", "pose"))

    def test_completed_provenance_survives_reopen_and_json_round_trip(self):
        document = sample_document()
        result = publish_sample_results(document)["mass"]
        self.assertEqual(result["source_revision"], document["revision"])
        self.assertEqual(result["request_id"], "initial-mass")
        self.assertEqual(set(result["fingerprints"]), {"geometry", "material"})
        reopened_document = json.loads(json.dumps(document))
        reopened_result = json.loads(json.dumps(result))
        self.assertTrue(result_is_current(reopened_document, reopened_result))

    def test_late_completion_is_rejected_after_revision_change_or_reopen(self):
        document = sample_document()
        registry = ResultRequestRegistry()
        request = registry.begin(document, "mass", request_id="pending-mass")
        edited = deepcopy(document)
        edited["revision"] = 2
        edited["density_kg_m3"] = 9000.0
        edited["material_snapshot"]["density_kg_m3"] = 9000.0
        before_publish = deepcopy(edited)

        with self.assertRaises(StaleResultError) as caught:
            registry.publish(edited, request, {"mass_kg": 1.0})
        self.assertEqual(caught.exception.reason, "source_revision_changed")
        self.assertEqual(edited, before_publish, "rejected work must not mutate the document")

        still_pending = registry.begin(document, "mass", request_id="pending-before-reopen")
        reopened_registry = ResultRequestRegistry()
        with self.assertRaises(StaleResultError) as caught:
            reopened_registry.publish(document, still_pending, {"mass_kg": 1.0})
        self.assertEqual(caught.exception.reason, "request_session_closed")

        same_service_pending = registry.begin(document, "bounds", request_id="pending-before-document-reopen")
        self.assertEqual(registry.invalidate_document(document["id"]), 2)
        with self.assertRaises(StaleResultError) as caught:
            registry.publish(document, same_service_pending, {"bounds": []})
        self.assertEqual(caught.exception.reason, "request_not_active")

    def test_superseded_and_duplicate_requests_cannot_overwrite_newer_results(self):
        document = sample_document()
        registry = ResultRequestRegistry()
        old = registry.begin(document, "mass", request_id="mass-request-1")
        new = registry.begin(document, "mass", request_id="mass-request-2")

        with self.assertRaises(StaleResultError) as caught:
            registry.publish(document, old, {"mass_kg": 1.0})
        self.assertEqual(caught.exception.reason, "request_superseded")

        with self.assertRaises(ResultValidityError):
            registry.publish(document, new, {"mass_kg": 2.0})
        published = registry.publish(document, new, {"mass_kg": 0.2826})
        self.assertTrue(result_is_current(document, published))
        self.assertEqual(published["request_id"], "mass-request-2")
        with self.assertRaises(StaleResultError) as caught:
            registry.publish(document, new, {"mass_kg": 3.0})
        self.assertEqual(caught.exception.reason, "request_not_active")
        with self.assertRaises(ResultValidityError):
            registry.begin(document, "mass", request_id="mass-request-2")

    def test_nonfinite_input_cannot_be_fingerprinted_or_published(self):
        document = sample_document()
        document["spec"]["items"][0]["spec"]["length"] = float("nan")
        with self.assertRaisesRegex(ResultValidityError, "non-finite"):
            document_fingerprints(document)


class ResultValidityServiceTests(unittest.TestCase):
    def test_malformed_legacy_label_never_masks_current_results(self):
        with tempfile.TemporaryDirectory() as root, TestClient(main.app) as client, \
                patch.object(main, "DOCUMENT_STORE", DocumentStore(root)):
            doc = client.post("/cad/documents", json={
                "name": "Plate", "spec": sample_document()["spec"]["items"][0]["spec"],
            }).raise_for_status().json()
            url = f"/cad/documents/{doc['id']}/derived"
            payload = {"expected_revision": 1, "kind": "volume", "result_id": "plate"}
            result = client.post(url + "/recompute", json=payload).raise_for_status().json()
            path = Path(root) / (doc["id"] + ".json")
            stored = json.loads(path.read_text())
            record = stored["derived_result_records"][result["request_id"]]
            del record["result_id"], record["value_sha256"]  # previous production format
            record["value"]["result_id"] = ["invalid"]
            path.write_text(json.dumps(stored))
            client.post(url + "/recompute", json=payload).raise_for_status()
            response = client.get(url).raise_for_status().json()
            self.assertEqual(sorted(r["valid"] for r in response["results"]), [False, True])
            self.assertTrue(response["recompute_required"])  # no trustworthy label for the old record

    def test_bad_producer_preserves_saved_result_and_document(self):
        with tempfile.TemporaryDirectory() as root, TestClient(main.app) as client, \
                patch.object(main, "DOCUMENT_STORE", DocumentStore(root)):
            doc = client.post("/cad/documents", json={
                "name": "Plate", "spec": sample_document()["spec"],
            }).raise_for_status().json()
            url = f"/cad/documents/{doc['id']}/derived"
            post = {"expected_revision": 1, "kind": "volume", "result_id": "plate"}
            client.post(url + "/recompute", json=post).raise_for_status()
            # A BOM with unknown density is a valid incomplete report, never a zero mass.
            bom = client.post(url + "/recompute", json={**post, "kind": "bom"}).raise_for_status().json()
            self.assertFalse(bom["value"]["total"]["mass_complete"])
            self.assertIsNone(bom["value"]["total"]["mass_kg"])
            path = Path(root) / (doc["id"] + ".json")
            before = path.read_bytes()
            with patch.object(main, "_derived_value", return_value={"volume_mm3": None, "units": "mm^3"}):
                rejected = client.post(url + "/recompute", json=post)
            self.assertEqual(rejected.status_code, 422, rejected.text)
            self.assertEqual(path.read_bytes(), before)
            self.assertFalse(client.get(url).raise_for_status().json()["recompute_required"])

    def test_reopen_then_edit_density_and_translate(self):
        """Exercise the installed handlers and store, with no patch or synthetic service."""
        with tempfile.TemporaryDirectory() as root, TestClient(main.app) as client:
            store = DocumentStore(root)
            with patch.object(main, "DOCUMENT_STORE", store):
                original = {"kind": "box", "length": 100, "width": 60, "height": 6}
                created = client.post("/cad/documents", json={
                    "name": "Reference plate", "spec": original,
                    "material_id": "MAT-STEEL", "density_kg_m3": 7850,
                })
                self.assertEqual(created.status_code, 201, created.text)
                doc_id = created.json()["id"]
                url = "/cad/documents/" + doc_id
                path = Path(root) / (doc_id + ".json")

                def recompute(kind, revision):
                    response = client.post(url + "/derived/recompute", json={
                        "kind": kind, "result_id": kind, "expected_revision": revision,
                    })
                    self.assertEqual(response.status_code, 201, response.text)
                    self.assertEqual(response.json()["source_revision"], revision)
                    return response.json()

                first = recompute("mass", 1)
                volume = recompute("volume", 1)
                bounds = recompute("bounds", 1)
                self.assertAlmostEqual(first["value"]["mass_kg"], 0.2826, places=5)
                self.assertAlmostEqual(volume["value"]["volume_mm3"], 36000, places=2)
                pending = store.begin_result_request(doc_id, "bounds")
                main.DOCUMENT_STORE = reopened = DocumentStore(root)
                before = path.read_bytes()
                self.assertTrue(result_is_current(reopened.get(doc_id), first))
                with self.assertRaises(StaleResultError) as late:
                    reopened.publish_result_request(doc_id, pending, {})
                self.assertEqual(late.exception.reason, "request_session_closed")
                self.assertEqual(path.read_bytes(), before)

                edit = client.put(url, json={"expected_revision": 1, "density_kg_m3": 9000})
                self.assertEqual(edit.status_code, 200, edit.text)
                old = edit.json()["derived_result_records"][first["request_id"]]
                self.assertEqual(old["validity"]["state"], "stale")
                self.assertEqual(old["validity"]["reason"], "input_fingerprint_changed:material")
                self.assertTrue(result_is_current(edit.json(), volume))
                self.assertTrue(result_is_current(edit.json(), bounds))
                self.assertTrue(client.get(url + "/derived").json()["recompute_required"])
                second = recompute("mass", 2)
                self.assertAlmostEqual(second["value"]["mass_kg"], 0.324, places=5)
                self.assertFalse(client.get(url + "/derived").json()["recompute_required"])
                pending = reopened.begin_result_request(doc_id, "bounds")
                moved = client.put(url, json={
                    "expected_revision": 2,
                    "spec": {"kind": "translate", "spec": original, "x": 25},
                })
                self.assertEqual(moved.status_code, 200, moved.text)
                self.assertTrue(result_is_current(moved.json(), second))
                self.assertFalse(result_is_current(moved.json(), bounds))
                before = path.read_bytes()
                with self.assertRaises(StaleResultError):
                    reopened.publish_result_request(doc_id, pending, {})
                stale = client.post(url + "/derived/recompute", json={
                    "expected_revision": 2, "kind": "bounds", "result_id": "bounds",
                })
                self.assertEqual(stale.status_code, 409, stale.text)
                self.assertEqual(path.read_bytes(), before)
                shifted = recompute("bounds", 3)
                for edge in ("min_mm", "max_mm"):
                    self.assertAlmostEqual(
                        shifted["value"][edge][0] - bounds["value"][edge][0], 25, places=5
                    )
                self.assertFalse(client.get(url + "/derived").json()["recompute_required"])


if __name__ == "__main__":
    unittest.main()
