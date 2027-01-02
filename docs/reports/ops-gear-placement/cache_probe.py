"""Run seed on clean main and check on the candidate. Only use disposable fixtures."""
import argparse
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
import trimesh
from fastapi.testclient import TestClient

from cad_service import main
from cad_service.documents import DocumentStore

PAIR = {"kind": "gear_pair", "z1": 20, "z2": 60, "bore1": 0, "bore2": 0,
        "face_width": 10, "backlash_mm": 0}
CASES = {
    "gear": {"kind": "gear", "teeth": 20},
    "assembly": {"kind": "assembly", "items": [{"spec": PAIR}]},
    "box": {"kind": "box", "length": 100, "width": 20, "height": 10},
}


def refresh(client, url):
    volume = client.post(url + "/derived/recompute", json={
        "kind": "volume", "result_id": "v", "expected_revision": 1,
    }).raise_for_status().json()
    client.post(url + "/mass-properties?expected_revision=1").raise_for_status()
    mesh = client.post(url + "/mesh?expected_revision=1").raise_for_status()
    return volume, mesh


def seed(client, root):
    for name, spec in CASES.items():
        doc = client.post("/cad/documents", json={"name": name, "spec": spec}).raise_for_status().json()
        key = doc["id"] + "@1"
        record, export = refresh(client, "/cad/documents/" + doc["id"])
        req = main.ExportRequest(spec=doc["spec"], format="stl", source_revision=key)
        cache_key = main._mesh_cache_key(req)
        assert main.MESH_EXPORT_CACHE.get(cache_key) == export.content
        (root / (name + ".stl")).write_bytes(export.content)
        (root / (name + ".json")).write_text(json.dumps([doc["id"], cache_key]))
        print(name, record["fingerprints"]["geometry"], record["value"]["volume_mm3"])


def check(client, root):
    failures = []
    for name in CASES:
        doc_id, old_key = json.loads((root / (name + ".json")).read_text())
        old_bytes = (root / (name + ".stl")).read_bytes()
        # Rehydrate an old entry in the real bounded byte cache. Normal restart clears it.
        main.MESH_EXPORT_CACHE.put(old_key, old_bytes)
        url = "/cad/documents/" + doc_id
        before = main.DOCUMENT_STORE.get(doc_id)
        results = client.get(url + "/derived").raise_for_status().json()
        changed = name != "box"
        states = [before[k]["state"] for k in ("derived_results", "derived_mesh")]
        record, mesh = refresh(client, url)
        original = results["results"][0]
        if changed and not original["valid"]:
            assert original["validity"]["reason"] == "input_fingerprint_changed:geometry"
        if name == "assembly":
            def height_midpoint(data):
                body = trimesh.load(io.BytesIO(data), file_type="stl")
                return body.bounds[:, 1].mean()
            assert abs(height_midpoint(old_bytes) - 4.1868765) < 1e-5
            print("wheel Y from STL bounds", height_midpoint(mesh.content))
            if abs(height_midpoint(mesh.content)) > 1e-5:
                failures.append("assembly STL axis")
        assert (original["value"]["volume_mm3"] != record["value"]["volume_mm3"]) == changed
        hit = mesh.headers["x-szm-mesh-cache"]
        print(name, "recompute", results["recompute_required"], states, hit,
              "bytes changed", mesh.content != old_bytes, "volume", record["value"]["volume_mm3"])
        if (results["recompute_required"] != changed or results["results"][0]["valid"] == changed
                or states != (["stale"] if changed else ["current"]) * 2
                or hit != ("MISS" if changed else "HIT") or (mesh.content != old_bytes) != changed):
            failures.append(name)
        main.DOCUMENT_STORE = DocumentStore(root / "documents")
        fresh = main.DOCUMENT_STORE.get(doc_id)
        assert fresh["revision"] == 1 and fresh["spec"] == before["spec"]
        assert all(fresh[k]["state"] == "current" for k in ("derived_results", "derived_mesh"))
        assert not client.get(url + "/derived").raise_for_status().json()["recompute_required"]
        again = client.post(url + "/mesh?expected_revision=1").raise_for_status()
        assert again.headers["x-szm-mesh-cache"] == "HIT" and again.content == mesh.content
    assert not failures, f"stale or over-invalidated evidence: {failures}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seed", "check"])
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    if args.action == "seed":
        args.root.mkdir()
    main.DOCUMENT_STORE = DocumentStore(args.root / "documents")
    with TestClient(main.app) as http:
        (seed if args.action == "seed" else check)(http, args.root)
