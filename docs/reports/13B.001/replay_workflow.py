"""Real catalogue, Workshop (three fresh processes), CAD and archive. Synthetic study only."""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import zipfile

from fastapi import FastAPI
from fastapi.testclient import TestClient

from ai_service.assets.bundle import build_project_archive, create_solve_binding, assess_solve_bindings
from ai_service.assets.registry import ApprovedProvenance, AssetRegistry
from ai_service.assets.routes import register_asset_routes
from replay_asset_overlay import copy_product, run
from replay_mass import app as cad, measure


def replay(root):
    catalogue = root / "catalogue"
    catalogue.mkdir()
    model = catalogue / "model.sdf"
    model.write_text('<sdf version="1.6"><model name="cube"><link name="body">'
                     '<visual name="display"><geometry><box><size>0.01 0.01 0.01</size></box>'
                     '</geometry></visual></link></model></sdf>')
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    rights = {"view": "allowed", "redistribute": "allowed"}
    approval = ApprovedProvenance("Forge tests", "replay_workflow.py", "Synthetic cube", rights, rights)
    registry = AssetRegistry(root / "store", approved_roots={("sdf", "cube", "local", digest): approval})
    app = FastAPI()
    app.state.asset_registry = registry
    register_asset_routes(app)
    client = TestClient(app)

    def post(route, **body):
        result = client.post("/api/assets/" + route, json=body)
        assert result.status_code == 200, result.text
        return result.json()

    rows = post("query", root=str(catalogue))
    entry, = rows["entries"]
    selection = dict(approved_root=rows["root"], path=entry["path"])
    preview = post("inspect", **selection)
    assert preview["stageable"] and preview["sha256"] == digest
    receipt = post("stage", **selection, expected_package_id=preview["package_id"])
    assert post("stage", **selection, reuse_receipt_id=receipt["receipt_id"]) == receipt
    (root / "receipt.json").write_text(json.dumps(receipt))
    payloads = {"model.sdf": registry.read_blob(digest)}
    (root / "model.sdf").write_bytes(payloads["model.sdf"])
    with TestClient(cad) as engine:
        for density in (7850, 2700, 7800):
            response = measure(engine, density)
            assert response.status_code == 200, response.text
            data = response.json()
            assert abs(data["volume_mm3"] - 1000) <= data["absolute_tolerance"]["volume_mm3"]
            assert abs(data["mass_kg"] - density * .01 ** 3) < 1e-9
            print(data["geometry_representation"], data["volume_mm3"], "mm³", density, "kg/m³", data["mass_kg"], "kg")
        (root / "volume").write_text(str(data["volume_mm3"]))

    ui = copy_product(root)
    shutil.copy2(Path(__file__).with_name("workflow.test.tsx"), ui / "src/offline")

    def phase(name):
        run(ui, "src/offline/workflow.test.tsx", env=dict(os.environ, SZM_WORKFLOW_PHASE=name))

    phase("create")
    phase("edit")
    project = json.loads((root / "transfer.json").read_text())
    transfer = post("transfer-preview", project=project)
    assert transfer["bundleable"] and len(transfer["items"]) == 1
    assert transfer["items"][0]["permission"] == "allowed" and transfer["items"][0]["bundled"]
    record = receipt["asset_record"]
    record["occurrences"] = project["assetRefs"]["assets"][0]["occurrences"]
    assert len(record["occurrences"]) == 2
    solve = create_solve_binding(record, "synthetic-source")
    assert assess_solve_bindings(record, [solve], payloads)[0]["valid"]
    archive, plan = build_project_archive(record, payloads)
    assert plan["bundleable"]
    (root / "transfer.zip").write_bytes(archive)
    (root / "model.sdf").unlink()  # discard the local copy before restoration
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        restored = bundle.read("model.sdf")
        assert hashlib.sha256(restored).hexdigest() == digest
        assert len(bundle.namelist()) == 2  # model plus manifest
        (root / "model.sdf").write_bytes(restored)
    print("Restored permitted SDF", digest)
    phase("restore")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        replay(Path(folder))
