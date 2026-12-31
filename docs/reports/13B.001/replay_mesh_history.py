"""Supplementary mesh-only diagnosis for the exact plate document fixtures.

The regular tests remain unmodified. Require refusal with geometry validation
enabled, then exercise the service's documented history-only mode separately.
"""
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from cad_service import main
from cad_service.documents import DocumentStore


def replay():
    assert main.cq is None and not main.STEP_CAPABLE
    fixture = runpy.run_path("tests/test_cad_plate_hole.py")
    plate = fixture["plate"]
    with TemporaryDirectory() as folder:
        main.DOCUMENT_STORE = DocumentStore(Path(folder))
        with TestClient(main.app) as client:
            def history(spec):
                request = dict(name="Plate", spec=spec, density_kg_m3=7850)
                refused = client.post("/cad/documents", json=request)
                assert refused.status_code == 422 and "OpenCascade" in refused.text
                accepted = client.post("/cad/documents", json=dict(request, validate_geometry=False))
                assert accepted.status_code == 201, accepted.text
                doc = accepted.json()
                assert doc["derived_results"]["source_revision"] is None
                return doc

            spec = plate()
            spec["history"]["features"][1]["inputs"] = ["deleted-extrusion"]
            _, datum, hole = history(spec)["feature_report"]["features"]
            assert datum["status"] == "needs_repair" and datum["blocked_by"] == ["deleted-extrusion"]
            assert hole["status"] == "skipped" and hole["blocked_by"] == ["mid-4"]
            url = "/cad/documents/" + history(plate())["id"]
            original = client.get(url).json()
            test = fixture["test_bad_hole_edit_does_not_replace_valid_definition"]
            patches = next(m.args[1] for m in test.pytestmark if m.name == "parametrize")
            assert len(patches) == 13
            for patch in patches:
                spec = plate()
                spec["history"]["features"][0].update(patch)
                rejected = client.put(url, json=dict(expected_revision=1, spec=spec, validate_geometry=False))
                assert rejected.status_code == 422, rejected.text
                assert client.get(url).json() == original
            print("Mesh refused solid creation. History retained blocked datum and all 13 rejected edits.")


if __name__ == "__main__":
    replay()
