"""Receipt-authoritative send-project preview checks (13.003 integration).

All payloads are repository-owned fixtures or temporary files authored by this
test.  The service must not trust rights or bytes supplied in the project JSON.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ai_service.assets.registry import AssetRegistry
from ai_service.assets.routes import register_asset_routes
from ai_service.assets.transfer import preview_staged_project

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "docs" / "reports" / "13.003" / "owned_fixture.json"
TEXTURE = "tests/fixtures/asset_permissions/owned_texture.txt"
TEXTURE_MARKER = b"OWNED-TEXTURE-v1"
RECEIPT_ID = "a" * 32


def _record() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _receipt(record: dict, store_root: Path) -> dict:
    files: list[dict] = []

    def visit(node: dict, role: str) -> None:
        files.append({"path": node["path"], "sha256": node["sha256"], "role": role})
        for child in node.get("dependencies", []):
            visit(child, "dependency")

    visit(record, "root")
    return {
        "receipt_id": RECEIPT_ID,
        "status": "complete",
        "provider": record["provider"],
        "package_id": record["package_id"],
        "revision": record["revision"],
        "path": str(ROOT / record["path"]),
        "sha256": record["sha256"],
        "source": copy.deepcopy(record["source"]),
        "occurrences": copy.deepcopy(record["occurrences"]),
        "properties": copy.deepcopy(record["properties"]),
        "rights": copy.deepcopy(record["rights"]),
        "eligible": copy.deepcopy(record["eligible"]),
        "diagnostics": [],
        "dependencies": copy.deepcopy(record["dependencies"]),
        "required_bytes": files,
        "staged": [entry["sha256"] for entry in files],
        "restrictions": {"registry_rights": copy.deepcopy(record["rights"])},
        "store_root": str(store_root),
    }


def _ref(record: dict, receipt_id: str = RECEIPT_ID) -> dict:
    return {
        "id": record["package_id"],
        "provider": record["provider"],
        "packageId": record["package_id"],
        "revision": record["revision"],
        "path": record["path"],
        "sha256": record["sha256"],
        "receiptId": receipt_id,
        "dependencies": copy.deepcopy(record["dependencies"]),
        "source": copy.deepcopy(record["source"]),
        "occurrences": copy.deepcopy(record["occurrences"]),
        "rights": copy.deepcopy(record["rights"]),
        "eligible": copy.deepcopy(record["eligible"]),
        "diagnostics": [],
    }


def _allow_browser_rights(node: dict) -> None:
    """Deliberately lie in the untrusted project section."""
    node["rights"] = {action: "allowed" for action in ("view", "modify", "export", "redistribute", "train")}
    for child in node.get("dependencies", []):
        _allow_browser_rights(child)


def _payload_reader(record: dict, calls: list[str]):
    payloads = {}

    def visit(node: dict) -> None:
        payloads[node["sha256"]] = (ROOT / node["path"]).read_bytes()
        for child in node.get("dependencies", []):
            visit(child)

    visit(record)

    def read(digest: str) -> bytes:
        calls.append(digest)
        return payloads[digest]

    return read


def _preview(record: dict, receipt: dict, read, ref: dict | None = None) -> dict:
    return preview_staged_project(
        {"contractVersion": 1, "assets": [ref or _ref(record)], "solves": []},
        receipts={RECEIPT_ID: receipt},
        read_blob=read,
    )


def test_nested_denial_is_server_authoritative_and_allowed_hash_restores(tmp_path: Path):
    record = _record()
    receipt = _receipt(record, tmp_path / "store")
    ref = _ref(record)
    _allow_browser_rights(ref)  # even a lying browser cannot authorize the texture
    calls: list[str] = []
    read = _payload_reader(record, calls)

    denied = _preview(record, receipt, read, ref)
    texture = next(item for item in denied["items"] if item["path"] == TEXTURE)
    assert texture["permission"] == "denied"
    assert texture["referenced"] is True and texture["bundled"] is False
    assert TEXTURE_MARKER not in json.dumps(denied).encode()
    texture_hash = record["dependencies"][0]["dependencies"][0]["sha256"]
    assert texture_hash not in calls  # denied nodes are not even resolved
    placeholder = next(item for item in denied["placeholders"] if item["item_path"] == TEXTURE)
    assert placeholder["pose"]["translation_m"] == [0.1, 0.0, 0.0]

    allowed_receipt = copy.deepcopy(receipt)
    allowed_receipt["dependencies"][0]["dependencies"][0]["rights"]["redistribute"] = "allowed"
    good = _preview(record, allowed_receipt, read, ref)
    assert good["bundleable"] is True
    assert all(item["bundled"] for item in good["items"])

    texture_hash = record["dependencies"][0]["dependencies"][0]["sha256"]

    def substituted(digest: str) -> bytes:
        if digest == texture_hash:
            return b"same-name substituted texture"
        return read(digest)

    bad = _preview(record, allowed_receipt, substituted, ref)
    bad_texture = next(item for item in bad["items"] if item["path"] == TEXTURE)
    assert bad_texture["referenced"] is True
    assert "SHA-256 mismatch" in bad_texture["reason"]
    bad_placeholder = next(item for item in bad["placeholders"] if item["item_path"] == TEXTURE)
    assert bad_placeholder["pose"] == placeholder["pose"]
    # The last good result is immutable evidence; a bad candidate did not replace it.
    assert good["bundleable"] is True
    assert _preview(record, allowed_receipt, read, ref) == good


def test_unknown_receipt_and_identity_conflict_fail_closed_without_mutation(tmp_path: Path):
    record = _record()
    ref = _ref(record, "b" * 32)
    _allow_browser_rights(ref)
    before = copy.deepcopy(ref)
    calls: list[str] = []
    result = preview_staged_project(
        {"contractVersion": 1, "assets": [ref], "solves": []},
        receipts={},
        read_blob=lambda digest: calls.append(digest) or b"not authorized",
    )
    assert result["bundleable"] is False
    assert all(item["referenced"] and item["permission"] == "unknown" for item in result["items"])
    assert calls == []
    assert ref == before

    receipt = _receipt(record, tmp_path / "store")
    conflicting = _ref(record)
    conflicting["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="identity conflict"):
        _preview(record, receipt, _payload_reader(record, []), conflicting)


def test_real_staged_sdf_route_exposes_record_and_preview_without_payloads(tmp_path: Path):
    approved = tmp_path / "approved"
    model_dir = approved / "owned_box"
    (model_dir / "meshes").mkdir(parents=True)
    (model_dir / "meshes" / "plate.stl").write_text("solid plate\nendsolid plate\n", encoding="utf-8")
    model = model_dir / "model.sdf"
    model.write_text(
        '<?xml version="1.0" ?><sdf version="1.6"><model name="owned_box">'
        '<link name="box"><inertial><pose>0 0 0.005 0 0 0</pose><mass>1.5</mass>'
        '<inertia><ixx>0.002</ixx><ixy>0</ixy><ixz>0</ixz><iyy>0.002</iyy>'
        '<iyz>0</iyz><izz>0.002</izz></inertia></inertial><visual name="visual">'
        '<geometry><mesh><uri>model://owned_box/meshes/plate.stl</uri></mesh></geometry>'
        '</visual></link></model></sdf>',
        encoding="utf-8",
    )
    registry = AssetRegistry(tmp_path / "store")
    app = FastAPI()
    register_asset_routes(app, registry=registry)
    client = TestClient(app)
    staged = client.post(
        "/api/assets/stage",
        json={
            "path": str(model),
            "approved_root": str(approved),
            "rights": {"view": "allowed", "redistribute": "allowed"},
        },
    )
    assert staged.status_code == 200, staged.text
    receipt = staged.json()
    assert receipt["status"] == "complete"
    assert receipt["asset_record"]["path"] == "owned_box/model.sdf"
    assert "asset_record_error" not in receipt
    record = receipt["asset_record"]
    occurrence = {
        "id": "occ-live",
        "path": "/occ-live",
        "prototype": "owned_box",
        "parent": None,
        "translation_m": [0.2, 0, 0],
        "rotation_xyzw": [0, 0, 0, 1],
        "scale": [1, 1, 1],
    }
    ref = {
        "id": record["package_id"],
        "provider": record["provider"],
        "packageId": record["package_id"],
        "revision": record["revision"],
        "path": record["path"],
        "sha256": record["sha256"],
        "receiptId": receipt["receipt_id"],
        "dependencies": copy.deepcopy(record["dependencies"]),
        "source": record["source"],
        "occurrences": [occurrence],
        "rights": copy.deepcopy(record["rights"]),
        "eligible": record["eligible"],
        "diagnostics": [],
    }
    # A browser cannot upgrade the undeclared mesh permission.
    ref["dependencies"][0]["rights"]["redistribute"] = "allowed"
    response = client.post(
        "/api/assets/transfer-preview",
        json={"project": {"assetRefs": {"contractVersion": 1, "assets": [ref], "solves": []}}},
    )
    assert response.status_code == 200, response.text
    preview = response.json()
    root = next(item for item in preview["items"] if item["path"] == record["path"])
    mesh = next(item for item in preview["items"] if item["path"].endswith("plate.stl"))
    assert root["bundled"] is True
    assert mesh["referenced"] is True and mesh["permission"] == "unknown"
    placeholder = next(item for item in preview["placeholders"] if item["item_path"] == mesh["path"])
    assert placeholder["pose"]["translation_m"] == [0.2, 0.0, 0.0]
    assert "solid plate" not in response.text
    assert registry.stats()["blobs"] == 2

    invalid = client.post(
        "/api/assets/transfer-preview",
        json={"project": {"assetRefs": {"contractVersion": 2, "assets": [ref], "solves": []}}},
    )
    assert invalid.status_code == 422
    retry = client.post(
        "/api/assets/transfer-preview",
        json={"project": {"assetRefs": {"contractVersion": 1, "assets": [ref], "solves": []}}},
    )
    assert retry.status_code == 200, retry.text
    assert retry.json() == preview


if __name__ == "__main__":
    pytest.main([__file__, "-q"])
