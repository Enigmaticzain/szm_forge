"""Replay JOB-01 and JOB-02 over loopback with separate production service processes."""
from contextlib import contextmanager
import hashlib
import json
import math
import multiprocessing
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
import time

import httpx2
import uvicorn


def serve(app, listener, root):
    repo = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(repo), str(repo / "ai_service")]
    os.environ["SZM_FORGE_SOLVER_STATE"] = str(root)
    os.environ["SZM_CAD_DOCUMENT_DIR"] = str(root)
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    server.run(sockets=[listener])


@contextmanager
def service(app, root, ready):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        base = f"http://127.0.0.1:{listener.getsockname()[1]}"
        process = multiprocessing.get_context("spawn").Process(target=serve, args=(app, listener, root))
        process.start()
        try:
            with httpx2.Client(base_url=base, timeout=30, trust_env=False) as client:
                deadline = time.monotonic() + 60
                while process.is_alive() and time.monotonic() < deadline:
                    try:
                        client.get(ready).raise_for_status()
                        break
                    except httpx2.ConnectError:
                        time.sleep(0.1)
                else:
                    raise RuntimeError(f"{app} failed to start")
                yield client
        finally:
            process.terminate()
            process.join(10)
            if process.is_alive():
                process.kill()
                process.join()
                raise RuntimeError(f"{app} failed to stop")


def plan04(root):
    url = "/api/plan04/jobs"
    args = ("external_engine_bridge:app", root, url)
    with service(*args) as client:
        submitted = client.post(url, json={
            "solver_id": "beam.cantilever.fe_static", "source_revision": "1",
            "inputs": {"length": 0.1, "width": 0.02, "height": 0.01,
                       "youngs_modulus": 2e11, "poisson_ratio": 0.3, "tip_force": 10},
        }).raise_for_status().json()
        jid = submitted["job"]["job_id"]
        endpoint = f"{url}/{jid}"
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            state = client.get(endpoint).raise_for_status().json()["job"]["state"]
            if state not in ("QUEUED", "RUNNING"):
                break
            time.sleep(0.05)
        assert state == "SUCCEEDED"

    with service(*args) as client:
        url = endpoint + "/result?require_revision=1"
        output = client.get(url).raise_for_status().json()
        displacement = output["outputs"]["tip_deflection"]
        assert output["units"]["tip_deflection"] == "m"
        stale = client.get(endpoint + "/result?require_revision=2")
        assert stale.status_code == 409 and stale.json()["detail"]["error"]["code"] == "STALE_REVISION"
        assert math.isclose(displacement, 1e-5, rel_tol=1e-9, abs_tol=1e-15)
        path = root / "jobs" / jid / "result.json"
        record = json.loads(path.read_text())
        record["quality"]["converged"] = False
        record["outputs"] = {}
        path.write_text(json.dumps(record))
        response = client.get(url)
        assert response.status_code == 500
        failure = response.json()["detail"]
        assert failure["ok"] is False and "outputs" not in failure
        assert failure["error"]["code"] == "OUTPUT_VALIDATION_FAILED"
        print(f"JOB-01 restart returned {displacement} m, bad output refused with HTTP 500")


def cad(root):
    args = ("cad_service.main:app", root, "/cad/documents")
    payload = {"kind": "volume", "result_id": "plate", "expected_revision": 1}
    with service(*args) as client:
        doc = client.post("/cad/documents", json={
            "name": "Beam", "spec": {"kind": "box", "length": 100, "width": 20, "height": 10},
        }).raise_for_status().json()
        url = f"/cad/documents/{doc['id']}/derived"
        result = client.post(url + "/recompute", json=payload).raise_for_status().json()
        assert result["valid"] is True and result["value"]["units"] == "mm^3"
        assert math.isclose(result["value"]["volume_mm3"], 20000, abs_tol=1e-6, rel_tol=0)

    path = root / (doc["id"] + ".json")
    record = json.loads(path.read_text())
    record["derived_result_records"][result["request_id"]]["value"] = None
    path.write_text(json.dumps(record))
    with service(*args) as client:
        reopened = client.get(url).raise_for_status().json()
        assert reopened["recompute_required"] is True and reopened["results"][0]["valid"] is False
        again = client.post(url + "/recompute", json=payload).raise_for_status().json()
        assert again["value"] == result["value"] and again["request_id"] != result["request_id"]
        latest = client.get(url).raise_for_status().json()
        assert latest["recompute_required"] is False
        assert sorted(row["valid"] for row in latest["results"]) == [False, True]
        print("JOB-02 restart rejected null and retained history after recomputing 20000 mm^3")


def bills(root):
    """Divergent totals survive on disk as history only. Never trust a matching digest alone."""
    args = ("cad_service.main:app", root, "/cad/documents")
    cases = [("volume_mm3", 1), ("mass_kg", 80)]
    payload = {"kind": "bom", "result_id": "bill", "expected_revision": 1}
    urls = []
    with service(*args) as client:
        for field, bad in cases:
            box = {"kind": "box", "length": 100, "width": 60, "height": 6}
            doc = client.post("/cad/documents", json={
                "name": field, "density_kg_m3": 7500,
                "spec": {"kind": "assembly", "items": [{"spec": box}]},
            }).raise_for_status().json()
            url = f"/cad/documents/{doc['id']}/derived"
            result = client.post(url + "/recompute", json=payload).raise_for_status().json()
            urls.append((url, root / (doc["id"] + ".json"), result["request_id"], field, bad))
    for url, path, rid, field, bad in urls:
        state = json.loads(path.read_text())
        record = state["derived_result_records"][rid]
        record["value"]["total"][field] = bad
        if field == "volume_mm3":
            del record["value_sha256"]
        else:
            raw = json.dumps(["bom", record["value"]], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            record["value_sha256"] = hashlib.sha256(raw.encode()).hexdigest()
        path.write_text(json.dumps(state))
    with service(*args) as client:
        for url, path, rid, field, bad in urls:
            before = path.read_bytes()
            stale = client.get(url).raise_for_status().json()
            assert stale["recompute_required"] and not stale["results"][0]["valid"]
            assert path.read_bytes() == before
            client.post(url + "/recompute", json=payload).raise_for_status()
    with service(*args) as client:
        for url, _, rid, field, bad in urls:
            history = client.get(url).raise_for_status().json()
            assert not history["recompute_required"]
            old, current = sorted(history["results"], key=lambda r: r["valid"])
            assert not old["valid"] and old["request_id"] == rid and old["value"]["total"][field] == bad
            total = current["value"]["total"]
            assert current["valid"] and current["request_id"] != rid
            assert math.isclose(total["volume_mm3"], 36000, rel_tol=0, abs_tol=1e-6)
            assert math.isclose(total["mass_kg"], .27, rel_tol=0, abs_tol=1e-12)
    print("BOM restart retained stale evidence and recovered 36000 mm^3 and 0.27 kg")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    with TemporaryDirectory() as folder:
        plan04(Path(folder) / "workers")
        cad(Path(folder) / "cad")
        bills(Path(folder) / "bills")
