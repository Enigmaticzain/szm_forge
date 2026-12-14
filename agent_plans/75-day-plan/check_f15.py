#!/usr/bin/env python3
"""Exercise real CAD routes with a temporary store. Run from the product checkout."""
import argparse
import json
import math
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch


def run(backend):
    sys.path.insert(0, str(Path.cwd()))
    from fastapi.testclient import TestClient
    from cad_service import main
    from cad_service.documents import DocumentStore

    if bool(main.STEP_CAPABLE) != (backend == "exact"):
        raise SystemExit(f"Wrong CAD backend for {backend}. Verify python -m cad_service.capability")
    profile = dict(kind="sketch", points=[[0, 0], [100, 0], [100, 60]], height=6, closed=False)
    expected = 100 * 60 * 6 / 2
    checks = []

    def check(name, response, valid=False, unchanged=None):
        body = response.json()
        measured = body.get("measurement", body)
        volume = measured.get("volume_mm3")
        if valid:
            ok = (response.status_code == 200 and isinstance(volume, (float, int))
                  and math.isclose(volume, expected, rel_tol=0, abs_tol=1e-5)
                  and measured.get("exact") is (backend == "exact"))
        else:
            ok = (response.status_code == 422 and bool(body.get("detail"))
                  and "volume_mm3" not in measured and "volume_mm3" not in body)
        checks.append(ok and unchanged is not False)
        print(json.dumps(dict(case=name, status=response.status_code, volume_mm3=volume,
                              detail=body.get("detail"), unchanged=unchanged, ok=checks[-1])))

    with tempfile.TemporaryDirectory() as tmp, patch.object(main, "DOCUMENT_STORE", DocumentStore(Path(tmp))):
        with TestClient(main.app) as client:
            for name, spec in [
                ("closed", dict(profile, closed=True)), ("open", profile),
                ("open in translate", dict(kind="translate", spec=profile, z=3)),
                ("open in assembly", dict(kind="assembly", items=[dict(spec=profile)])),
            ]:
                result = client.post("/cad/mass-properties", json={"spec": spec})
                check(name, result, valid=name == "closed")
            # Seed a legacy drawing directly. A later fix may reject open geometry on creation.
            doc = main.DOCUMENT_STORE.create("Open profile", profile, None, None)
            url = f"/cad/documents/{doc['id']}"
            def snapshot():
                return {p: p.read_bytes() for p in Path(tmp).rglob("*.json")}
            before = snapshot()
            if not before:
                raise RuntimeError("No saved document found")
            revision = doc["revision"]
            result = client.post(url + "/extrusion", json={"expected_revision": revision, "thickness": 6})
            check("editor extrusion", result, unchanged=before == snapshot())
            result = client.post(url + "/mass-properties", params={"expected_revision": revision})
            check("saved measurement", result, unchanged=before == snapshot())
    return 0 if all(checks) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("mesh", "exact"), required=True)
    sys.exit(run(parser.parse_args().backend))
