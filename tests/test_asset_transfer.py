"""Receipt-authoritative send-project preview checks (13.003 integration).

All payloads are repository-owned fixtures or temporary files authored by this
test.  The service must not trust rights or bytes supplied in the project JSON.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ai_service.assets.registry import ApprovedProvenance, AssetRegistry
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
        "owner": record["owner"],
        "evidence": record["evidence"],
        "attribution": record["attribution"],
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
    grant = {"view": "allowed", "redistribute": "allowed"}
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    registry = AssetRegistry(tmp_path / "store", approved_roots={
        ("sdf", "owned_box", "local", digest): ApprovedProvenance(
            "Forge tests", "tests/test_asset_transfer.py", "Owned SDF fixture", grant, grant
        )
    })
    app = FastAPI()
    register_asset_routes(app, registry=registry)
    client = TestClient(app)
    staged = client.post(
        "/api/assets/stage",
        json={
            "path": str(model),
            "approved_root": str(approved),
            "rights": {"train": "allowed"},  # ignored by the server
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

    def submit(assets, version=1):
        return client.post("/api/assets/transfer-preview", json={
            "project": {"assetRefs": {"contractVersion": version, "assets": assets, "solves": []}},
        })

    before = registry.stats()
    again = dict(path=str(model), approved_root=str(approved), reuse_receipt_id=receipt["receipt_id"])
    repeated = client.post("/api/assets/stage", json=again)
    assert repeated.status_code == 200, repeated.text
    assert repeated.json() == receipt
    assert client.post("/api/assets/stage", json=dict(again, reuse_receipt_id="f" * 32)).status_code == 422
    plate = model_dir / "meshes" / "plate.stl"
    original = plate.read_bytes()
    plate.write_bytes(original + b"\n")
    assert client.post("/api/assets/stage", json=again).status_code == 422
    plate.write_bytes(original)
    for conflict in (ref, dict(ref, id="alias", occurrences=[]),
                     dict(ref, id="other", receiptId="f" * 32, packageId="other")):
        assert submit([ref, conflict]).status_code == 422
    assert submit([dict(ref, occurrences=[occurrence, occurrence])]).status_code == 422
    assert submit([dict(ref, receiptId="malformed")]).status_code == 422
    assert submit([ref], True).status_code == 422
    sibling = dict(occurrence, id="second", path="/second", translation_m=[0.3, 0, 0])
    shared = submit([dict(ref, occurrences=[occurrence, sibling])])
    assert shared.status_code == 200
    assert {p["occurrence_id"] for p in shared.json()["placeholders"]} == {"occ-live", "second"}
    assert registry.stats() == before
    assert registry.receipt(receipt["receipt_id"])["rights"]["train"] == "unknown"

    # Identical package and name with different bytes must not inherit approval.
    model.write_text(model.read_text() + "\n", encoding="utf-8")
    forged = client.post("/api/assets/stage", json={
        "path": str(model), "approved_root": str(approved), "rights": grant,
        "owner": "forged", "evidence": "browser", "attribution": "forged",
    }).json()
    unapproved = dict(ref, sha256=forged["sha256"], receiptId=forged["receipt_id"],
                      rights=grant, owner="forged", evidence="browser", attribution="forged")
    assert all(row["permission"] == "unknown" and not row["bundled"]
               for row in submit([unapproved]).json()["items"])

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


@pytest.mark.parametrize("damage", [
    {"receipt_id": "b" * 32}, {"staged": []}, {"sha256": None},
    {"contractVersion": 2}, {"status": "complete?"}, {"restrictions": []},
])
def test_corrupt_receipts_are_rejected_before_resolution(tmp_path, damage):
    record = _record()
    receipt = {**_receipt(record, tmp_path), **damage}
    calls = []
    with pytest.raises(ValueError):
        _preview(record, receipt, _payload_reader(record, calls))
    assert not calls


@pytest.mark.parametrize("field", ["evidence", "attribution", "registry_rights", "dependency_owner"])
def test_missing_provenance_cannot_be_repaired_by_project_data(tmp_path, field):
    record = _record()
    receipt = _receipt(record, tmp_path)
    ref = dict(_ref(record), owner="claimed", evidence="claimed", attribution="claimed")
    _allow_browser_rights(ref)
    if field == "dependency_owner":
        del receipt["dependencies"][0]["owner"]
    elif field == "registry_rights":
        del receipt["restrictions"][field]
    else:
        del receipt[field]
    calls = []
    result = _preview(record, receipt, _payload_reader(record, calls), ref)
    assert not result["bundleable"]
    assert calls == ([record["sha256"]] if field == "dependency_owner" else [])


@pytest.mark.parametrize("damage", ["digest", "path", "missing", "extra", "duplicate", "reparent"])
def test_nested_identity_checked_without_solves_before_blob_reads(tmp_path, damage):
    record = _record()
    ref = _ref(record)
    children = ref["dependencies"][0]["dependencies"]
    if damage == "digest":
        children[0]["sha256"] = "f" * 64
    elif damage == "path":
        children[0]["path"] = "other.png"
    elif damage == "missing":
        children.clear()
    elif damage == "extra":
        children.append(dict(children[0], path="extra.png"))
    elif damage == "duplicate":
        children.append(children[0])
    else:
        ref["dependencies"].append(children.pop())
    calls = []
    with pytest.raises(ValueError, match="dependency"):
        _preview(record, _receipt(record, tmp_path), _payload_reader(record, calls), ref)
    assert not calls


def test_solve_bindings_match_asset_and_receipt_before_blob_reads(tmp_path):
    record = _record()
    record["dependencies"][0]["dependencies"][0]["rights"]["redistribute"] = "allowed"
    receipt = _receipt(record, tmp_path)
    ref = _ref(record)
    inputs = sorted([{"path": x["path"], "sha256": x["sha256"]}
                     for x in receipt["required_bytes"]], key=lambda x: x["path"])

    def digest(rows):
        canonical = json.dumps(rows, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    solve = dict(solveId="S", assetId=ref["id"], inputs=inputs[::-1], inputDigest=digest(inputs))
    calls = []

    def preview(solves):
        return preview_staged_project(
            dict(contractVersion=1, assets=[ref], solves=solves),
            receipts={RECEIPT_ID: receipt}, read_blob=_payload_reader(record, calls),
        )

    original = preview([solve])
    assert original["bundleable"] and len(calls) == 3
    calls.clear()
    for invalid in (
        [solve, solve], [None], [dict(solve, solveId=" ")], [dict(solve, assetId="missing")],
        [dict(solve, inputDigest="0" * 64)], [dict(solve, inputs=[])],
        [dict(solve, inputs=inputs + inputs[:1])],
        [dict(solve, inputs=inputs[:-1], inputDigest=digest(inputs[:-1]))],
        [dict(solve, inputs=[dict(inputs[0], path="../bad")])],
        [dict(solve, inputs=[dict(inputs[0], sha256=None)])],
    ):
        with pytest.raises(ValueError):
            preview(invalid)
        assert calls == []
    assert preview([solve, dict(solve, solveId="S2")]) == original
    assert len(calls) == 3


if __name__ == "__main__":
    pytest.main([__file__, "-q"])


@pytest.mark.parametrize("count,version", [(101, 1), (1001, 1), (1, 2)])
def test_bad_envelope_never_queries_receipts(tmp_path, monkeypatch, count, version):
    registry = AssetRegistry(tmp_path / "store")
    calls = []
    monkeypatch.setattr(registry, "receipt", calls.append)
    app = FastAPI()
    app.state.asset_registry = registry
    register_asset_routes(app)
    refs = {"assets": [{"receiptId": f"{i:032x}"} for i in range(count)],
            "solves": [], "contractVersion": version}
    response = TestClient(app).post("/api/assets/transfer-preview", json={"project": {"assetRefs": refs}})
    assert response.status_code == 422
    assert not calls


@pytest.mark.parametrize("shape", ["box", "plane"])
def test_real_sdf_repeated_script_and_diagnostics(tmp_path, shape):
    app = FastAPI()
    app.state.asset_registry = AssetRegistry(tmp_path / "store")
    register_asset_routes(app)
    (tmp_path / "material.txt").write_text("synthetic material")
    visual = (f'<visual name="v"><geometry><{shape}><size>1 1 1</size></{shape}></geometry>'
              '<material><script><uri>material.txt</uri><name>M</name></script></material></visual>')
    links = ''.join(f'<link name="{name}">{visual}</link>' for name in ("left", "right"))
    model = tmp_path / "model.sdf"
    model.write_text(f'<sdf version="1.6"><model name="pair">{links}</model></sdf>')
    response = TestClient(app).post("/api/assets/stage", json={"path": str(model), "approved_root": str(tmp_path)})
    assert response.status_code == 200, response.text
    receipt = response.json()
    assert receipt["status"] == "complete"
    record = receipt.get("asset_record")
    assert record, receipt.get("asset_record_error")
    assert [node["path"] for node in record["dependencies"]] == ["material.txt"]
    if shape == "plane":
        assert receipt["diagnostics"] and isinstance(receipt["diagnostics"][0], dict)
        assert json.loads(record["diagnostics"][0]) == receipt["diagnostics"][0]


def test_repeated_path_cannot_override_permissions_or_hash(tmp_path):
    from ai_service.assets.transfer import receipt_asset_record
    receipt = _receipt(_record(), tmp_path)
    duplicate = copy.deepcopy(receipt["dependencies"][0])
    receipt["dependencies"].append(duplicate)
    assert len(receipt_asset_record(receipt)["dependencies"]) == 1
    duplicate["rights"]["redistribute"] = "denied"
    with pytest.raises(ValueError):
        receipt_asset_record(receipt)
    duplicate["sha256"] = "0" * 64
    with pytest.raises(ValueError):
        receipt_asset_record(receipt)


def test_catalogue_relative_path_does_not_use_process_directory(tmp_path, monkeypatch):
    selected = tmp_path / "catalogue"
    selected.mkdir()
    monkeypatch.chdir(tmp_path)
    for root, size in [(tmp_path, 1), (selected, 2)]:
        (root / "model.sdf").write_text(
            '<sdf version="1.6"><model name="box"><link name="body"><visual name="v">'
            f'<geometry><box><size>{size} 1 1</size></box></geometry></visual></link></model></sdf>')
    app = FastAPI()
    app.state.asset_registry = AssetRegistry(tmp_path / "store")
    register_asset_routes(app)
    client = TestClient(app)
    catalogue = client.post("/api/assets/query", json={"root": str(selected)}).json()
    body = {"path": catalogue["entries"][0]["path"], "approved_root": catalogue["root"]}
    digest = hashlib.sha256((selected / "model.sdf").read_bytes()).hexdigest()
    for route in ("inspect", "stage"):
        reply = client.post("/api/assets/" + route, json=body)
        assert reply.status_code == 200, reply.text
        assert reply.json()["sha256"] == digest
        assert client.post("/api/assets/" + route, json=dict(body, path="../model.sdf")).status_code == 403
