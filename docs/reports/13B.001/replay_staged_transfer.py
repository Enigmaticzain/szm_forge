"""Run with PYTHONPATH=.:ai_service and the AI service + Node dependencies installed.

Use a private store, loopback ports and a server-owned synthetic SDF. The HTTP
client receives only metadata. Verify the ZIP locally through the library.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import time
import zipfile

import requests
import uvicorn

from ai_service.assets.bundle import build_project_archive, create_solve_binding
from ai_service.assets.registry import ApprovedProvenance, AssetRegistry
from ai_service.assets.transfer import receipt_asset_record


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_ready(url):
    for _ in range(150):
        try:
            if requests.get(url + "/api/assets/store", timeout=2).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(.2)
    raise RuntimeError("asset service did not become ready")


def replay(root):
    from ai_service.main import app

    model = root / "model.sdf"
    model.write_text('<sdf version="1.6"><model name="local_box"><link name="body">'
                     '<visual name="display"><geometry><mesh><uri>plate.stl</uri></mesh>'
                     '</geometry></visual></link></model></sdf>', encoding="utf-8")
    mesh = root / "plate.stl"
    mesh.write_bytes(b"solid omitted\nendsolid omitted\n")
    sha = hashlib.sha256(model.read_bytes()).hexdigest()
    grant = {"view": "allowed", "redistribute": "allowed"}
    approval = ApprovedProvenance("Forge tests", "replay_staged_transfer.py",
                                  "Synthetic local SDF", grant, grant)
    store = root / "store"
    app.state.asset_registry = AssetRegistry(store, approved_roots={
        ("sdf", "local_box", "local", sha): approval,
    })
    ai_port = port()
    direct = f"http://127.0.0.1:{ai_port}"
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=ai_port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        wait_ready(direct)
        node_port = port()
        proxy = f"http://127.0.0.1:{node_port}"
        env = dict(os.environ, HOST="127.0.0.1", PORT=str(node_port), AI_SERVICE_URL=direct,
                   PERSIST_STATE="0", SZM_FORGE_DATA_DIR=str(root / "node"))
        with subprocess.Popen(["node", "webui/backend/server.js"], env=env) as node:
            try:
                wait_ready(proxy)
                staged = requests.post(proxy + "/api/assets/stage", timeout=10, json={
                    "path": str(model), "approved_root": str(root),
                    "rights": {"train": "allowed"},
                })
                assert staged.status_code == 200, staged.text
                receipt = staged.json()
                assert receipt["status"] == "complete", receipt
                repeated = requests.post(proxy + "/api/assets/stage", timeout=10, json={
                    "path": str(model), "reuse_receipt_id": receipt["receipt_id"],
                })
                assert repeated.status_code == 200 and repeated.json() == receipt, repeated.text
                record = receipt["asset_record"]
                assert record["sha256"] == sha and record["rights"]["train"] == "unknown"
                placed = dict(id="occ-1", path="/one", prototype="local_box", parent=None,
                              translation_m=[0.2, 0, 0], rotation_xyzw=[0, 0, 0, 1], scale=[1, 1, 1])
                ref = {k: record[k] for k in ("provider", "revision", "path", "sha256",
                                               "dependencies", "source", "eligible", "diagnostics")}
                ref.update(id="box", packageId=record["package_id"], occurrences=[placed],
                           receiptId=receipt["receipt_id"], rights=grant)
                ref["dependencies"][0]["rights"] = grant

                def send(assets, status=200, version=1, service=proxy, solves=None):
                    refs = dict(contractVersion=version, assets=assets, solves=[] if solves is None else solves)
                    response = requests.post(service + "/api/assets/transfer-preview",
                                             json={"project": {"assetRefs": refs}}, timeout=10)
                    assert response.status_code == status, response.text
                    assert "solid omitted" not in response.text and "<sdf" not in response.text
                    return response.json()

                preview = send([ref])
                assert preview == send([ref], service=direct)
                assert [item["path"] for item in preview["items"] if item["bundled"]] == [record["path"]]
                assert any(row["permission"] == "unknown" and row["referenced"]
                           for row in preview["items"] if row["path"] == mesh.name)
                binding = create_solve_binding(record, "S")
                solve = dict(solveId="S", assetId=ref["id"], inputs=binding["inputs"],
                             inputDigest=binding["input_digest"])
                changed = dict(ref, dependencies=[dict(ref["dependencies"][0], sha256="f" * 64)])
                for service in (direct, proxy):
                    assert send([ref], service=service, solves=[solve]) == preview
                    send([changed], 422, service=service)
                    send([ref], 422, service=service, solves=[solve, solve])
                    send([ref], 422, service=service, solves=[dict(solve, assetId="missing")])
                    send([ref], 422, service=service, solves=[dict(solve, inputDigest="0" * 64)])
                    assert send([ref], service=service, solves=[solve]) == preview
                send([ref, ref], 422)
                send([dict(ref, occurrences=[placed, placed])], 422)
                send([dict(ref, receiptId="invalid")], 422)
                send([ref], 422, 2)
                second = dict(placed, id="occ-2", path="/two", translation_m=[0.3, 0, 0])
                shared = send([dict(ref, occurrences=[placed, second])])
                assert len(shared["placeholders"]) == 2
                assert send([ref]) == preview

                reopened = AssetRegistry(store)
                persisted = reopened.receipt(receipt["receipt_id"])
                verified = receipt_asset_record(persisted)
                verified["occurrences"] = [placed]
                archive, _ = build_project_archive(verified, {record["path"]: reopened.read_blob(sha)})
                with zipfile.ZipFile(io.BytesIO(archive)) as z:
                    assert z.read(record["path"]) == model.read_bytes()
                    assert mesh.name not in z.namelist()
                    assert all(b"solid omitted" not in z.read(name) for name in z.namelist())
                print(json.dumps(dict(sha256=sha, archive_sha256=hashlib.sha256(archive).hexdigest(),
                                      stage=200, direct=200, proxy=200, duplicate=422, occurrence=422,
                                      nested=422, duplicate_solve=422, orphan=422, digest=422,
                                      malformed=422, version=422, shared=200, retry="identical",
                                      mesh="unknown, excluded", receipts=reopened.stats()["receipts"])))
            finally:
                node.terminate()
    finally:
        server.should_exit = True
        thread.join(timeout=10)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        replay(Path(folder))
