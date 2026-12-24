"""Delivery tests against actual Plan 04 queue, CAD registry and worker files."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
import json
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from ai_service.solvers import FailureCode, JobManager, SolverError, create_default_registry
from cad_service.result_validity import ResultRequestRegistry, result_is_current
from experimental.core_engineering import jobs
from experimental.core_engineering.jobs import BEAM, VOLUME, Cantilever, Jobs, box


def fixture():
    doc = box("plate", 1, [100, 20, 10])
    doc.update(
        material_id="fixture",
        material_properties={"source": "synthetic", "youngs_modulus_pa": 2e11, "poisson_ratio": 0.3},
    )
    return doc


def baseline_probe():
    """Challenge the production queue and CAD registry with the original bad records."""
    doc = fixture()
    tokens = ResultRequestRegistry()
    sample = tokens.publish(doc, tokens.begin(doc, "volume"), {"volume_mm3": 20_000})
    sample["value"] = None
    accepted_null = result_is_current(doc, sample)
    with TemporaryDirectory() as directory, JobManager(create_default_registry(), directory) as queue:
        jid = queue.submit(BEAM, {
            "length": 0.1, "width": 0.02, "height": 0.01,
            "youngs_modulus": 2e11, "poisson_ratio": 0.3, "tip_force": 10,
        }, source_revision="1")["job_id"]
        if queue.wait(jid)["state"] != "SUCCEEDED":
            raise RuntimeError("baseline execution failed")
        output = queue.get_result(jid).outputs["tip_deflection"]
        path = queue.jobs_dir / jid / "result.json"
        worker = json.loads(path.read_text())
        worker["quality"]["converged"] = False
        worker["outputs"] = {}
        path.write_text(json.dumps(worker))
        try:
            accepted = queue.get_result(jid, require_revision="1").to_dict()["ok"]
        except SolverError:
            accepted = False
        return {"JOB-01": accepted, "JOB-02": accepted_null, "tip_deflection_m": output}


def http_probe():
    """Repeat the two isolated corruption probes through the production readers."""
    from fastapi.testclient import TestClient
    from cad_service import main
    from cad_service.documents import DocumentStore
    import sys
    with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "ai_service"), *sys.path]):
        import external_engine_bridge as bridge
        from solvers import PhysicsSimulationService

    with TemporaryDirectory() as root, TestClient(main.app) as client, \
            patch.object(main, "DOCUMENT_STORE", DocumentStore(root)):
        created = client.post("/cad/documents", json={"name": "Beam", "spec": fixture()["spec"]})
        doc_id = created.raise_for_status().json()["id"]
        url = f"/cad/documents/{doc_id}/derived"
        result = client.post(url + "/recompute", json={
            "kind": "volume", "result_id": "volume", "expected_revision": 1,
        }).raise_for_status().json()
        path = Path(root) / (doc_id + ".json")
        assert result["valid"] is True and result["value"]["units"] == "mm^3"
        assert isclose(result["value"]["volume_mm3"], 20_000, abs_tol=1e-6, rel_tol=0)
        payload = json.loads(path.read_text())
        payload["derived_result_records"][result["request_id"]]["value"] = None
        path.write_text(json.dumps(payload))
        main.DOCUMENT_STORE = DocumentStore(root)
        loaded = client.get(url).raise_for_status().json()
        cad = {"before": result["value"], "after": loaded["results"][0]["value"],
               "valid": loaded["results"][0]["valid"], "recompute": loaded["recompute_required"]}
        assert cad["after"] is None and cad["valid"] is False and cad["recompute"] is True
        assert loaded["results"][0]["validity"] == {"state": "stale", "reason": "invalid_result_value"}
        replacement = client.post(url + "/recompute", json={
            "kind": "volume", "result_id": "volume", "expected_revision": 1,
        }).raise_for_status().json()
        assert replacement["request_id"] != result["request_id"] and replacement["value"] == result["value"]
        main.DOCUMENT_STORE = DocumentStore(root)
        recovered = client.get(url).raise_for_status().json()
        assert recovered["recompute_required"] is False
        assert {r["request_id"]: r["valid"] for r in recovered["results"]} == {
            result["request_id"]: False, replacement["request_id"]: True,
        }
        cad["recovered"] = True
    with TemporaryDirectory() as root, patch.object(bridge, "_PLAN04_SERVICE", PhysicsSimulationService(root)), \
            TestClient(bridge.app) as client:
        url = "/api/plan04/jobs"
        submitted = client.post(url, json={
            "solver_id": BEAM, "source_revision": "1",
            "inputs": {"length": 0.1, "width": 0.02, "height": 0.01,
                       "youngs_modulus": 2e11, "poisson_ratio": 0.3, "tip_force": 10},
        }).raise_for_status().json()
        jid = submitted["job"]["job_id"]
        if bridge._PLAN04_SERVICE.jobs.wait(jid)["state"] != "SUCCEEDED":
            raise RuntimeError("HTTP baseline execution failed")
        # Reopen through a new service, with the original request and result on disk.
        bridge._PLAN04_SERVICE.shutdown()
        bridge._PLAN04_SERVICE = PhysicsSimulationService(root)
        endpoint = f"{url}/{jid}/result?require_revision=1"
        before = client.get(endpoint).raise_for_status().json()
        assert before["ok"] is True and before["units"]["tip_deflection"] == "m"
        assert isclose(before["outputs"]["tip_deflection"], 1e-5, rel_tol=1e-9, abs_tol=1e-15)
        path = Path(root) / "jobs" / jid / "result.json"
        raw = json.loads(path.read_text())
        raw["outputs"] = {}
        raw["quality"]["converged"] = False
        path.write_text(json.dumps(raw))
        result = client.get(endpoint)
        assert result.status_code == 500, result.text
        refusal = result.json()["detail"]
        assert refusal["ok"] is False and "outputs" not in refusal
        assert refusal["error"]["code"] == "OUTPUT_VALIDATION_FAILED"
        return {"JOB-01": {"http": result.status_code, "ok": refusal["ok"],
                           "error": refusal["error"]["code"]},
                "JOB-02": cad}


def test_http_result_readers():
    http_probe()


class TestJobs(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.jobs = self.enterContext(Jobs(self.root))
        self.doc = fixture()
        self.case = Cantilever(10, 0, 8, "mesh-1")

    def test_geometry_changed_before_delivery(self):
        jid = self.jobs.start(self.doc)
        self.doc["revision"] += 1
        self.doc["spec"]["height"] = 12
        result = self.jobs.complete(jid, lambda: self.doc)
        self.assertEqual((result["state"], result["reason"]), ("invalidated", "source_revision_changed"))
        self.assertEqual(result["output"], {"volume_mm3": 20_000, "units": "mm^3"})
        self.assertIsNone(self.jobs.current(self.doc))
        new = self.jobs.start(self.doc)
        self.assertEqual(self.jobs.complete(new, self.doc)["output"]["volume_mm3"], 24_000)
        self.assertEqual(self.jobs.complete(jid, self.doc), result)
        self.assertEqual(self.jobs.current(self.doc)["id"], new)

    def test_b_finishes_before_a(self):
        old = self.jobs.start(self.doc)
        new = self.jobs.start(self.doc)
        self.assertEqual(self.jobs.complete(new, self.doc)["state"], "completed")
        self.assertEqual(self.jobs.complete(old, self.doc)["state"], "superseded")
        self.assertEqual(self.jobs.current(self.doc)["id"], new)

    def test_cancel_after_worker_success_before_delivery(self):
        jid = self.jobs.start(self.doc)
        self.assertEqual(self.jobs._workers.wait(jid)["state"], "SUCCEEDED")
        self.jobs.cancel(jid)
        self.assertEqual(self.jobs.complete(jid, self.doc)["state"], "cancelled")
        self.assertIsNone(self.jobs.current(self.doc))

    def test_simultaneous_duplicate_delivery(self):
        jid = self.jobs.start(self.doc)
        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.map(lambda _: self.jobs.complete(jid, self.doc), range(2))
        self.assertEqual(first, second)
        self.assertEqual(first["state"], "completed")
        self.assertEqual(self.jobs.history(), [first])

    def test_beam_output_and_dependency_matrix(self):
        case = self.case
        jid = self.jobs.start(self.doc, case)
        measured = self.jobs.complete(jid, self.doc, case)
        self.assertEqual(measured["state"], "completed")
        self.assertEqual(measured["output"]["units"], "m")
        self.assertTrue(isclose(measured["output"]["tip_deflection"], 1e-5, abs_tol=1e-15, rel_tol=1e-9))
        self.assertEqual(self.jobs.start(self.doc, case, reuse=True), jid)
        for variation in (replace(case, mesh_revision="mesh-2"), replace(case, tip_force_n=12),
                          replace(case, elements=6), replace(case, distributed_load_n_m=1)):
            self.assertIsNone(self.jobs.current(self.doc, variation))
        self.doc["material_properties"]["youngs_modulus_pa"] = 1e11
        self.assertIsNone(self.jobs.current(self.doc, case))

    def test_remesh_invalidates_in_flight_at_same_revision(self):
        jid = self.jobs.start(self.doc, self.case)
        changed = replace(self.case, mesh_revision="mesh-2")
        outcome = self.jobs.complete(jid, self.doc, changed)
        self.assertEqual((outcome["state"], outcome["reason"]), ("invalidated", "dependencies_changed"))
        self.assertIsNone(self.jobs.current(self.doc, changed))
        new = self.jobs.start(self.doc, changed, reuse=True)
        self.assertNotEqual(new, jid)
        renewed = self.jobs.complete(new, self.doc, changed)
        self.assertNotEqual(renewed["mesh_id"], outcome["mesh_id"])
        self.assertEqual(renewed["settings_si"], outcome["settings_si"])

    def test_restart_after_worker_before_publication(self):
        with TemporaryDirectory() as root:
            with Jobs(root) as original:
                done = original.start(self.doc)
                original.complete(done, self.doc)
                unfinished = original.start(self.doc)
                original._workers.wait(unfinished)
            with Jobs(root) as recovered:
                self.assertEqual(recovered.complete(unfinished, self.doc)["state"], "interrupted")
                self.assertEqual(recovered.complete(done, self.doc)["state"], "archived")
                self.assertIsNone(recovered.current(self.doc))
                renewed = recovered.start(self.doc, reuse=True)
                self.assertNotIn(renewed, {done, unfinished})

    def test_cache_is_selective_and_detached(self):
        jid = self.jobs.start(self.doc)
        self.jobs.complete(jid, self.doc)["output"]["volume_mm3"] = 1
        self.doc.update(revision=2, pose={"x": 100}, material_id="other")
        self.assertEqual(self.jobs.start(self.doc, reuse=True), jid)
        self.jobs.current(self.doc)["value"] = None
        self.assertEqual(self.jobs.current(self.doc)["value"]["volume_mm3"], 20_000)
        self.assertIsNone(self.jobs.current({**self.doc, "id": "other"}))
        altered = deepcopy(self.doc)
        altered["spec"]["length"] = 99
        self.assertIsNone(self.jobs.current(altered))
        self.jobs.archive(jid)
        self.assertIsNone(self.jobs.current(self.doc))

    def test_solver_version_changes_cache_identity(self):
        jid = self.jobs.start(self.doc)
        self.jobs.complete(jid, self.doc)
        registry = self.jobs._registry
        newer = replace(registry.get_descriptor(VOLUME), version="2.0.0")
        with patch.object(registry, "get_descriptor", return_value=newer):
            self.assertIsNone(self.jobs.current(self.doc))

    def test_worker_failures_do_not_publish(self):
        for bad in ("units", "partial", "not_converged", "changed_input", "null", "incorrect", "job", "nan"):
            with self.subTest(bad=bad):
                jid = self.jobs.start(self.doc)
                self.assertEqual(self.jobs._workers.wait(jid)["state"], "SUCCEEDED")
                path = self.root / "jobs" / jid / "result.json"
                raw = json.loads(path.read_text())
                if bad == "units":
                    raw["units"]["volume"] = "mm^3"
                elif bad == "partial":
                    raw["outputs"] = {}
                elif bad == "not_converged":
                    raw["quality"]["converged"] = False
                elif bad == "changed_input":
                    raw["input_snapshot"]["length"] = 0.2
                elif bad == "null":
                    raw["outputs"] = None
                elif bad == "incorrect":
                    raw["outputs"]["volume"] = 2
                elif bad == "job":
                    raw["job_id"] = "other"
                elif bad == "nan":
                    raw["outputs"]["volume"] = float("nan")
                path.write_text(json.dumps(raw))
                result = self.jobs.complete(jid, self.doc)
                self.assertEqual(result["state"], "failed")
                self.assertIsNone(self.jobs.current(self.doc))

    def test_beam_worker_cannot_supply_unchecked_scalar(self):
        for bad in ("partial_checks", "altered_deflection", "failed_check", "wrong_mesh"):
            with self.subTest(bad=bad):
                jid = self.jobs.start(self.doc, self.case)
                self.assertEqual(self.jobs._workers.wait(jid)["state"], "SUCCEEDED")
                path = self.root / "jobs" / jid / "result.json"
                raw = json.loads(path.read_text())
                if bad == "partial_checks":
                    raw["quality"]["conservation"].pop()
                elif bad == "altered_deflection":
                    raw["outputs"]["tip_deflection"] = 1
                elif bad == "failed_check":
                    raw["quality"]["conservation"][0]["passed"] = False
                elif bad == "wrong_mesh":
                    raw["quality"]["element_count"] = 16
                path.write_text(json.dumps(raw))
                self.assertEqual(self.jobs.complete(jid, self.doc, self.case)["state"], "failed")
                self.assertIsNone(self.jobs.current(self.doc, self.case))

    def test_worker_interruption_before_delivery_journal(self):
        with TemporaryDirectory() as root:
            with Jobs(root) as original:
                jid = original.start(self.doc)
                original._workers.wait(jid)
            # Simulate an orphaned, still-running worker and a missing sidecar.
            folder = Path(root) / "jobs" / jid
            (folder / "delivery.json").unlink()
            status = json.loads((folder / "status.json").read_text())
            status["state"] = "RUNNING"
            (folder / "status.json").write_text(json.dumps(status))
            with Jobs(root) as recovered:
                self.assertEqual(recovered.progress(jid)["worker"]["state"], "INTERRUPTED")
                self.assertEqual(recovered.complete(jid, self.doc)["state"], "interrupted")
                self.assertIsNone(recovered.current(self.doc))

    def test_timeout_while_worker_is_blocked(self):
        gate = Event()
        original = jobs._volume

        def blocked(inputs, context):
            if not gate.wait(5):
                raise RuntimeError("did not release test gate")
            return original(inputs, context)

        with patch.object(jobs, "_volume", blocked), Jobs() as stalled:
            try:
                jid = stalled.start(self.doc)
                self.assertEqual(stalled.complete(jid, self.doc, timeout=0)["state"], "timed_out")
            finally:
                gate.set()
            stalled._workers.wait(jid)
            self.assertIsNone(stalled.current(self.doc))

    def test_real_solver_refusal(self):
        zero = replace(self.case, tip_force_n=0)
        jid = self.jobs.start(self.doc, zero)
        self.assertEqual(self.jobs.complete(jid, self.doc, zero)["reason"], "INVALID_INPUT")
        self.assertIsNone(self.jobs.current(self.doc, zero))

    def test_preconditions_and_capabilities(self):
        self.assertEqual({item["solver_id"] for item in self.jobs.capabilities()}, {VOLUME, BEAM})
        valid = self.jobs.start(self.doc)
        with self.assertRaises(SolverError) as unavailable:
            self.jobs.start(self.doc, "thermal")
        self.assertEqual(unavailable.exception.code, FailureCode.UNSUPPORTED_CAPABILITY)
        with self.assertRaises(ValueError):
            self.jobs.start({**self.doc, "unit": "m"})
        with self.assertRaises(ValueError):
            self.jobs.start(box("part", 1, [100, 20, 10]), self.case)
        with self.assertRaises(SolverError):
            self.jobs.start(box("part", 1, [100, 20, -10]))
        self.assertEqual(self.jobs.complete(valid, self.doc)["state"], "completed")


if __name__ == "__main__":
    import sys
    print(json.dumps(http_probe() if "--http" in sys.argv else baseline_probe()))
