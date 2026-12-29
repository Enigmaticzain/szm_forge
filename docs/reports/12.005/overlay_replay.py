#!/usr/bin/env python3
"""Isolated 12.005 route replay; not a substitute for combined-product review.

Usage (with the proposed routes.py at the argument path and the pinned web
 stack installed in the project environment)::

    python3 -B docs/reports/12.005/overlay_replay.py /tmp/12005-overlay/ai_service/assets/routes.py

Only the unavailable 11B registry names/contract gate are stubbed.  The route,
approved-path handling, auditor, owned fixture bytes and physics gate are real.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import os
from pathlib import Path
import sys
import types

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from ai_service.assets.qualification import audit_package  # noqa: E402


def owned_record() -> dict:
    fixture = ROOT / "tests" / "fixtures" / "metrology"
    asset = fixture / "cube_10mm.step"
    dependency = fixture / "manifest.json"
    box = {"kind": "box", "size": [10.0, 10.0, 10.0], "status": "resolved"}
    return {
        "provider": "owned",
        "package_id": "owned_cube",
        "revision": "r1",
        "path": str(asset.relative_to(ROOT)),
        "sha256": hashlib.sha256(asset.read_bytes()).hexdigest(),
        "source": {"metres_per_unit": 0.001, "up": "Z", "hand": "right"},
        "dependencies": [{
            "path": str(dependency.relative_to(ROOT)),
            "sha256": hashlib.sha256(dependency.read_bytes()).hexdigest(),
            "status": "resolved",
        }],
        "occurrences": [{
            "path": "/owned_cube/body",
            "prototype": "cube-v1",
            "parent": None,
            "translation_m": [0.0, 0.0, 0.0],
            "rotation_xyzw": [0.0, 0.0, 0.0, 1.0],
            "scale": [1.0, 1.0, 1.0],
            "display_mesh": copy.deepcopy(box),
            "collider": copy.deepcopy(box),
            "engineering_solid": copy.deepcopy(box),
            "density_kg_m3": 7800.0,
        }],
        "properties": {},
        "rights": {
            "view": "allowed", "collision": "allowed",
            "dynamics": "allowed", "manufacture": "allowed",
        },
        "eligible": {},
        "diagnostics": [],
    }


def load_route(path: Path):
    # The preview base does not contain 11B's registry.py.  Stub only those
    # names; do not stub the auditor or the route under test.
    registry = types.ModuleType("ai_service.assets.registry")

    class AssetRegistry:
        pass

    registry.AssetRegistry = AssetRegistry
    registry.default_registry = lambda: None
    registry.validate_exchange = lambda record: record
    sys.modules["ai_service.assets.registry"] = registry
    os.environ["SZM_ASSET_PATHS"] = str(ROOT)
    spec = importlib.util.spec_from_file_location("routes_12_005_overlay", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: overlay_replay.py PACKAGE_SHAPED_ROUTES_PY")
    module = load_route(Path(sys.argv[1]).resolve())
    app = FastAPI()
    module.register_asset_routes(app)
    client = TestClient(app)
    record = owned_record()
    response = client.post(
        "/api/assets/qualify",
        json={"record": record, "approved_root": str(ROOT)},
    )
    body = response.json()
    print("valid", response.status_code, body.get("eligible"), body.get("mass_kg"), body.get("inertia_kgm2", [[None]])[0][0])
    assert response.status_code == 200, response.text
    assert body["eligible"]["dynamics"] is True
    assert abs(body["mass_kg"] - 0.0078) < 1.0e-12
    assert abs(body["inertia_kgm2"][0][0] - 1.3e-7) < 1.0e-18

    bad = copy.deepcopy(record)
    bad["occurrences"][0]["scale"] = [-1.0, 1.0, 1.0]
    response = client.post(
        "/api/assets/qualify",
        json={"record": bad, "approved_root": str(ROOT)},
    )
    body = response.json()
    print("flipped", response.status_code, body.get("eligible"), body.get("diagnostic_codes"))
    assert response.status_code == 409, response.text
    assert body["eligible"]["dynamics"] is False
    assert "flipped_scale" in body["diagnostic_codes"]

    # Directly confirm the same owned input remains unchanged by the auditor.
    before = copy.deepcopy(record)
    audit_package(record, base=ROOT)
    assert record == before
    print("read-only", True)


if __name__ == "__main__":
    main()
