"""Plan 04 WP3/WP10 async job lifecycle, resource gates, crash recovery, cases & CLI tests."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from solvers import (
    CapabilityStatus,
    FieldSpec,
    FailureCode,
    HostResources,
    JobManager,
    PhysicsSimulationService,
    QualityMetrics,
    ResourceEstimate,
    ResourcePolicy,
    SolverDomain,
    SolverError,
    SolverRegistry,
    create_default_registry,
)
from solvers.jobs import atomic_write_json
from solvers.linalg import banded_cholesky_solve, cholesky_solve

REPO_ROOT = Path(__file__).resolve().parents[2]
GIB = 1024 ** 3
MIB = 1024 ** 2


def _plenty_resources(_root: Path) -> HostResources:
    return HostResources(total_ram_bytes=int(3.8 * GIB), available_ram_bytes=int(2.8 * GIB), free_disk_bytes=10 * GIB)


def _register_gated_solver(reg: SolverRegistry, started: threading.Event, release: threading.Event) -> str:
    sid = "test.gated.slow"

    def handler(inp, ctx):
        started.set()
        if not release.wait(5.0):
            raise SolverError(FailureCode.NOT_CONVERGED, "Test gate timed out")
        ctx.update(1.0, "done")
        return {"doubled": inp["value"] * 2.0}, QualityMetrics(converged=True, iterations=1), {}

    reg.register(
        __import__("solvers").SolverDescriptor(
            solver_id=sid,
            version="1.0.0",
            domain=SolverDomain.RIGID_BODY,
            capability="test_gated",
            method="test",
            status=CapabilityStatus.AVAILABLE,
            input_fields=(FieldSpec("value", "-"),),
            output_fields=(FieldSpec("doubled", "-"),),
            validation_tier=__import__("solvers").ValidationTier.CONTRACT_UNIT,
        ),
        handler,
    )
    return sid


def test_submit_never_blocks_caller_and_runs_off_main_thread(tmp_path, record_property):
    reg = create_default_registry()
    started, release = threading.Event(), threading.Event()
    sid = _register_gated_solver(reg, started, release)
    caller_thread = threading.get_ident()
    seen_threads = []

    def probe(inp, ctx):
        seen_threads.append(threading.get_ident())
        ctx.update(1.0, "ok")
        return {"v": inp["x"] + 1.0}, QualityMetrics(converged=True), {}

    from solvers import SolverDescriptor, ValidationTier

    reg.register(
        SolverDescriptor(
            solver_id="test.thread.probe", version="1.0.0", domain=SolverDomain.RIGID_BODY,
            capability="probe", method="probe", status=CapabilityStatus.AVAILABLE,
            input_fields=(FieldSpec("x", "-"),), output_fields=(FieldSpec("v", "-"),),
            validation_tier=ValidationTier.CONTRACT_UNIT,
        ),
        probe,
    )

    with PhysicsSimulationService(tmp_path, registry=reg, resource_probe=_plenty_resources) as svc:
        t0 = time.perf_counter()
        st = svc.submit(sid, {"value": 21.0}, source_revision="rev-1")
        submit_ms = (time.perf_counter() - t0) * 1000.0
        # Submission includes durable request/status fsyncs, whose wall time
        # depends on runner storage and scheduling. Record latency separately
        # from the correctness gate: the gated solver must not complete or
        # require release before submit returns. A synchronous solver would
        # time out in its handler and fail the state/result assertions below.
        record_property("submit_ms", submit_ms)
        try:
            assert st["state"] in ("QUEUED", "RUNNING")
            assert not release.is_set()
            assert started.wait(5.0), "worker did not start"
            assert svc.get_job(st["job_id"])["state"] == "RUNNING"
        finally:
            release.set()
        final = svc.jobs.wait(st["job_id"], timeout=5.0)
        assert final["state"] == "SUCCEEDED" and final["ok"] is True
        res = svc.get_result(st["job_id"], require_revision="rev-1")
        assert res.outputs["doubled"] == 42.0

        svc.solve_and_wait("test.thread.probe", {"x": 1.0}, source_revision="rev-1")
        assert seen_threads and seen_threads[0] != caller_thread

    # Restart on same state dir: SUCCEEDED job is NOT marked interrupted; no leftover .tmp files.
    with PhysicsSimulationService(tmp_path, registry=create_default_registry(), resource_probe=_plenty_resources) as svc2:
        assert svc2.jobs.interrupted_on_startup == []
        res2 = svc2.get_result(st["job_id"], require_revision="rev-1")
        assert res2.outputs == {"doubled": 42.0}
        leftovers = list(tmp_path.rglob("*.tmp"))
        assert leftovers == []


def test_ram_and_disk_admission_gates(tmp_path):
    def tight_ram(_root: Path) -> HostResources:
        # 30% of 3.8 GiB = 1.14 GiB must remain free AFTER job reservation.
        return HostResources(total_ram_bytes=int(3.8 * GIB), available_ram_bytes=int(1.15 * GIB), free_disk_bytes=10 * GIB)

    with PhysicsSimulationService(tmp_path / "ram", resource_probe=tight_ram) as svc:
        with pytest.raises(SolverError) as exc:
            svc.submit("beam.cantilever.fe_modal", {"length": 1.0, "width": 0.05, "height": 0.02, "youngs_modulus": 210e9, "density": 7850.0}, source_revision="r1")
        assert exc.value.code == FailureCode.RESOURCE_LIMIT
        assert "RAM headroom" in exc.value.message

    def low_disk(_root: Path) -> HostResources:
        return HostResources(total_ram_bytes=int(3.8 * GIB), available_ram_bytes=int(2.8 * GIB), free_disk_bytes=10 * MIB)

    with PhysicsSimulationService(tmp_path / "disk", resource_probe=low_disk) as svc:
        with pytest.raises(SolverError) as exc:
            svc.submit("mechanism.spring.linear", {"stiffness": 100.0, "displacement": 0.01}, source_revision="r1")
        assert exc.value.code == FailureCode.RESOURCE_LIMIT
        assert "disk" in exc.value.message.lower()

    # Per-job hard cap (> 512 MiB estimate) and step-count cap at admission.
    with PhysicsSimulationService(tmp_path / "cap", resource_probe=_plenty_resources) as svc:
        from solvers import SolverDescriptor, ValidationTier

        svc.registry.register(
            SolverDescriptor(
                solver_id="test.huge.memory", version="1.0.0", domain=SolverDomain.LINEAR_STATICS,
                capability="huge", method="none", status=CapabilityStatus.AVAILABLE,
                input_fields=(), output_fields=(FieldSpec("x", "-"),),
                validation_tier=ValidationTier.CONTRACT_UNIT,
                resource_estimator=lambda _inp: ResourceEstimate(peak_ram_bytes=600 * MIB),
            ),
            lambda inp, ctx: ({"x": 0.0}, QualityMetrics(converged=True), {}),
        )
        with pytest.raises(SolverError) as exc:
            svc.submit("test.huge.memory", {}, source_revision="r1")
        assert exc.value.code == FailureCode.RESOURCE_LIMIT and "per-job cap" in exc.value.message

        with pytest.raises(SolverError) as exc:
            svc.submit("dynamics.free_fall.rk4", {"duration": 1000.0, "time_step": 1e-4}, source_revision="r1")
        assert exc.value.code == FailureCode.RESOURCE_LIMIT


def test_cooperative_cancel_mid_run_and_state_conflict(tmp_path):
    reg = create_default_registry()
    from solvers import SolverDescriptor, ValidationTier

    reached = threading.Event()

    def cancellable_loop(inp, ctx):
        for i in range(1, 1001):
            ctx.update(i / 1000.0, "loop")
            if i >= 50:
                reached.set()
            time.sleep(0.002)
        return {"done_count": 1000}, QualityMetrics(converged=True), {}

    reg.register(
        SolverDescriptor(
            solver_id="test.cancellable.loop", version="1.0.0", domain=SolverDomain.RIGID_BODY,
            capability="loop", method="loop", status=CapabilityStatus.AVAILABLE,
            input_fields=(), output_fields=(FieldSpec("done_count", "-", kind="int"),),
            validation_tier=ValidationTier.CONTRACT_UNIT,
        ),
        cancellable_loop,
    )
    with PhysicsSimulationService(tmp_path, registry=reg, resource_probe=_plenty_resources) as svc:
        st = svc.submit("test.cancellable.loop", {}, source_revision="rev-c")
        assert reached.wait(2.0)
        cancelled = svc.cancel_job(st["job_id"], reason="User edited geometry")
        assert cancelled["cancel_requested"] is True
        final = svc.jobs.wait(st["job_id"], timeout=3.0)
        assert final["state"] == "CANCELLED"
        assert final["ok"] is False
        assert final["error"]["code"] == "CANCELLED"
        assert not (tmp_path / "jobs" / st["job_id"] / "result.json").exists()
        with pytest.raises(SolverError) as exc:
            svc.get_result(st["job_id"])
        assert exc.value.code == FailureCode.CANCELLED
        with pytest.raises(SolverError) as exc:
            svc.cancel_job(st["job_id"])
        assert exc.value.code == FailureCode.JOB_STATE_CONFLICT


def test_cancel_while_queued_never_executes_handler(tmp_path):
    reg = create_default_registry()
    started, release = threading.Event(), threading.Event()
    sid = _register_gated_solver(reg, started, release)
    third_ran = threading.Event()
    from solvers import SolverDescriptor, ValidationTier

    def third_handler(inp, ctx):
        third_ran.set()
        return {"x": 1.0}, QualityMetrics(converged=True), {}

    reg.register(
        SolverDescriptor(
            solver_id="test.queued.third", version="1.0.0", domain=SolverDomain.RIGID_BODY,
            capability="third", method="third", status=CapabilityStatus.AVAILABLE,
            input_fields=(), output_fields=(FieldSpec("x", "-"),),
            validation_tier=ValidationTier.CONTRACT_UNIT,
        ),
        third_handler,
    )
    with PhysicsSimulationService(tmp_path, registry=reg, policy=ResourcePolicy(max_workers=2), resource_probe=_plenty_resources) as svc:
        j1 = svc.submit(sid, {"value": 1.0}, source_revision="r1")
        assert started.wait(1.0)
        started.clear()
        j2 = svc.submit(sid, {"value": 2.0}, source_revision="r1")
        assert started.wait(1.0)  # both workers busy
        j3 = svc.submit("test.queued.third", {}, source_revision="r1")
        assert svc.get_job(j3["job_id"])["state"] == "QUEUED"
        c3 = svc.cancel_job(j3["job_id"])
        assert c3["state"] == "CANCELLED"
        release.set()
        assert svc.jobs.wait(j1["job_id"])["state"] == "SUCCEEDED"
        assert svc.jobs.wait(j2["job_id"])["state"] == "SUCCEEDED"
        time.sleep(0.05)
        assert not third_ran.is_set()


def test_restart_marks_inflight_interrupted_and_discards_uncommitted_result(tmp_path):
    # Seed a legitimate completed job first.
    with PhysicsSimulationService(tmp_path, resource_probe=_plenty_resources) as svc:
        ok_job = svc.submit("mechanism.spring.linear", {"stiffness": 100.0, "displacement": 0.1}, source_revision="r1")
        svc.jobs.wait(ok_job["job_id"])

    # Simulate a crashed process leaving RUNNING & QUEUED records (+ bogus uncommitted result).
    for jid, state in (("crashed-running", "RUNNING"), ("crashed-queued", "QUEUED")):
        jdir = tmp_path / "jobs" / jid
        atomic_write_json(
            jdir / "request.json",
            {"job_id": jid, "solver_id": "mechanism.spring.linear", "source_revision": "r1", "input_sha256": "x", "normalized_inputs": {}},
        )
        atomic_write_json(jdir / "status.json", {"job_id": jid, "state": state, "solver_id": "mechanism.spring.linear", "source_revision": "r1"})
        atomic_write_json(jdir / "result.json", {"ok": True, "outputs": {"force": 999.0}})
        (jdir / ".status.json.partial.tmp").write_text("{")

    with PhysicsSimulationService(tmp_path, resource_probe=_plenty_resources) as svc:
        assert sorted(svc.jobs.interrupted_on_startup) == ["crashed-queued", "crashed-running"]
        for jid in ("crashed-running", "crashed-queued"):
            st = svc.get_job(jid)
            assert st["state"] == "INTERRUPTED" and st["ok"] is False
            assert st["error"]["code"] == "JOB_INTERRUPTED"
            assert not (tmp_path / "jobs" / jid / "result.json").exists()
            with pytest.raises(SolverError) as exc:
                svc.get_result(jid)
            assert exc.value.code == FailureCode.JOB_INTERRUPTED
        # Completed job is preserved intact.
        assert svc.get_job(ok_job["job_id"])["state"] == "SUCCEEDED"
        assert svc.get_result(ok_job["job_id"]).outputs["force"] == pytest.approx(10.0)


def test_stale_revision_rejection_live_and_on_read(tmp_path):
    holder = {"rev": "rev-A"}
    reg = create_default_registry()
    started, release = threading.Event(), threading.Event()
    sid = _register_gated_solver(reg, started, release)
    with PhysicsSimulationService(
        tmp_path, registry=reg, revision_provider=lambda: holder["rev"], resource_probe=_plenty_resources
    ) as svc:
        st = svc.submit(sid, {"value": 5.0}, source_revision="rev-A")
        assert started.wait(1.0)
        holder["rev"] = "rev-B"  # user edited geometry while solve in flight
        release.set()
        final = svc.jobs.wait(st["job_id"])
        assert final["state"] == "SUCCEEDED"
        assert final["stale_at_completion"] is True
        assert svc.get_job(st["job_id"], current_revision="rev-B")["freshness"] == "STALE"
        assert svc.get_job(st["job_id"], current_revision="rev-A")["freshness"] == "CURRENT"
        with pytest.raises(SolverError) as exc:
            svc.get_result(st["job_id"], require_revision="rev-B")
        assert exc.value.code == FailureCode.STALE_REVISION
        # Explicitly requesting its own historical revision succeeds (non-sticky freshness),
        # while the completion-time staleness observation is preserved in quality warnings.
        hist = svc.get_result(st["job_id"], require_revision="rev-A")
        assert hist.validity == "current"
        assert any("rev-B" in w for w in hist.quality.warnings)

        with pytest.raises(SolverError) as exc:
            svc.submit("mechanism.spring.linear", {"stiffness": 1.0, "displacement": 1.0}, source_revision="untracked")
        assert exc.value.code == FailureCode.INVALID_INPUT


def test_malformed_unsupported_and_security_guards(tmp_path):
    with PhysicsSimulationService(tmp_path, resource_probe=_plenty_resources) as svc:
        with pytest.raises(SolverError) as exc:
            svc.submit("structural.fatigue.sn", {}, source_revision="r1")
        assert exc.value.code == FailureCode.UNSUPPORTED_CAPABILITY

        with pytest.raises(SolverError) as exc:
            svc.submit("mechanism.spring.linear", {"stiffness": float("nan"), "displacement": 1.0}, source_revision="r1")
        assert exc.value.code == FailureCode.INVALID_INPUT

        with pytest.raises(SolverError) as exc:
            svc.submit("mechanism.spring.linear", {"stiffness": 1.0, "displacement": 1.0, "extra": 2}, source_revision="r1")
        assert exc.value.code == FailureCode.INVALID_INPUT

        with pytest.raises(SolverError) as exc:
            svc.submit("mechanism.spring.linear", {"stiffness": 1.0, "displacement": 1.0}, source_revision="r1", job_id="../../evil")
        assert exc.value.code == FailureCode.INVALID_INPUT

        st = svc.submit("mechanism.spring.linear", {"stiffness": 1.0, "displacement": 1.0}, source_revision="r1", job_id="dup-job")
        svc.jobs.wait("dup-job")
        with pytest.raises(SolverError) as exc:
            svc.submit("mechanism.spring.linear", {"stiffness": 1.0, "displacement": 1.0}, source_revision="r1", job_id="dup-job")
        assert exc.value.code == FailureCode.JOB_STATE_CONFLICT

        # Corrupt persisted result.json -> OUTPUT_VALIDATION_FAILED (never silent).
        (tmp_path / "jobs" / "dup-job" / "result.json").write_text("{broken", encoding="utf-8")
        with pytest.raises(SolverError) as exc:
            svc.get_result("dup-job")
        assert exc.value.code == FailureCode.OUTPUT_VALIDATION_FAILED

        with pytest.raises(SolverError) as exc:
            svc.get_job("nonexistent-job")
        assert exc.value.code == FailureCode.JOB_NOT_FOUND


def test_saved_cases_regression_and_integrity(tmp_path):
    reg = create_default_registry()
    beam_inputs = {
        "length": 1.0, "width": {"value": 50.0, "unit": "mm"}, "height": {"value": 20.0, "unit": "mm"},
        "youngs_modulus": {"value": 210.0, "unit": "GPa"}, "poisson_ratio": 0.3, "tip_force": -1000.0,
    }
    with PhysicsSimulationService(tmp_path, registry=reg, resource_probe=_plenty_resources) as svc:
        svc.save_case("cantilever-steel", "beam.cantilever.analytic", beam_inputs, source_revision="geom-v1", name="Steel tip load")
        with pytest.raises(SolverError) as exc:
            svc.save_case("cantilever-steel", "beam.cantilever.analytic", beam_inputs, source_revision="geom-v1")
        assert exc.value.code == FailureCode.JOB_STATE_CONFLICT

        first = svc.run_case("cantilever-steel")
        assert first["comparison"]["baseline_present"] is False
        second = svc.run_case("cantilever-steel", record_baseline=True)
        assert second["comparison"]["passed"] is True
        third = svc.run_case("cantilever-steel")
        assert third["comparison"]["baseline_present"] is True
        assert third["comparison"]["digest_changed"] is False
        assert third["comparison"]["passed"] is True

        # Re-running on a new geometry revision records revision change (note) but comparison on current rev passes.
        fourth = svc.run_case("cantilever-steel", source_revision="geom-v2")
        assert fourth["comparison"]["source_revision_changed"] is True
        assert fourth["comparison"]["passed"] is True
        stale_cmp = svc.compare_result(
            "cantilever-steel",
            __import__("solvers").SolverResult.from_dict(third["result"]),
            current_revision="geom-v3",
        )
        assert stale_cmp.passed is False

        # Cross-version regression: bump solver version and introduce a 0.5% numerical change -> fails visibly.
        from solvers.beam import solve_cantilever_analytic
        from solvers.registry import SolverRegistry
        from dataclasses import replace

        desc = reg.get_descriptor("beam.cantilever.analytic")

        def drifted(inp, ctx):
            out, q, f = solve_cantilever_analytic(inp, ctx)
            out["tip_deflection"] *= 1.005
            return out, q, f

        reg_v2 = SolverRegistry()
        reg_v2.register(replace(desc, version="1.1.0"), drifted)
        with PhysicsSimulationService(tmp_path / "v2", registry=reg_v2, resource_probe=_plenty_resources) as svc_v2:
            # Point case store at original cases dir by copying case file.
            import shutil

            shutil.copy(tmp_path / "cases" / "cantilever-steel.json", svc_v2.cases.cases_dir / "cantilever-steel.json")
            drifted_out = svc_v2.run_case("cantilever-steel")
            cmp = drifted_out["comparison"]
            assert cmp["solver_version_changed"] is True
            assert cmp["passed"] is False
            assert any("tip_deflection" in r for r in cmp["regressions"])

        # Tamper with saved case normalized_inputs -> SHA integrity failure.
        cpath = tmp_path / "cases" / "cantilever-steel.json"
        raw = json.loads(cpath.read_text())
        raw["normalized_inputs"]["tip_force"] = -500.0
        cpath.write_text(json.dumps(raw))
        with pytest.raises(SolverError) as exc:
            svc.cases.load("cantilever-steel")
        assert exc.value.code == FailureCode.OUTPUT_VALIDATION_FAILED


def test_banded_cholesky_matches_dense_and_numpy():
    # Random strictly diagonally dominant SPD banded matrix (b=3), n=40.
    import random

    rng = random.Random(42)
    n, b = 40, 3
    A = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for k in range(1, b + 1):
            if i + k < n:
                v = rng.uniform(-0.5, 0.5) * (10.0 ** (i % 3))
                A[i + k][i] = v
                A[i][i + k] = v
    for i in range(n):
        A[i][i] = sum(abs(A[i][j]) for j in range(n)) + 5.0 * (10.0 ** (i % 3))
    bands = [[A[i + k][i] if i + k < n else 0.0 for i in range(n)] for k in range(b + 1)]
    rhs = [math_sin for math_sin in (0.5 * (i + 1) for i in range(n))]
    xb, info_b = banded_cholesky_solve(bands, rhs)
    xd, _ = cholesky_solve(A, rhs)
    assert info_b.backward_error is not None and info_b.backward_error < 1e-15
    for a, d in zip(xb, xd):
        assert a == pytest.approx(d, rel=1e-12, abs=1e-13)
    try:
        import numpy as np
    except ImportError:
        return
    xn = np.linalg.solve(np.array(A), np.array(rhs))
    assert np.allclose(xb, xn, rtol=1e-12, atol=1e-13)


def _run_cli(args: list[str], state_dir: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(REPO_ROOT / "ai_service")}
    return subprocess.run(
        [sys.executable, "-m", "solvers", "--state-dir", str(state_dir), *args],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_cli_end_to_end_with_system_python(tmp_path):
    python = "/usr/bin/python3" if Path("/usr/bin/python3").exists() else sys.executable
    env = {**os.environ, "PYTHONPATH": str(REPO_ROOT / "ai_service")}

    def run(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [python, "-m", "solvers", "--state-dir", str(tmp_path), *args],
            cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, timeout=60,
        )

    listed = run("list", "--available-only")
    assert listed.returncode == 0, listed.stderr
    assert json.loads(listed.stdout)["count"] == 12

    missing_rev = run("solve", "mechanism.spring.linear", "-i", '{"stiffness": 100, "displacement": 0.02}')
    assert missing_rev.returncode == 1
    err = json.loads(missing_rev.stderr)
    assert err["ok"] is False and err["error"]["code"] == "INVALID_INPUT"

    solved = run("solve", "mechanism.spring.linear", "-i", '{"stiffness": 100, "displacement": 0.02}', "-r", "cli-rev-1")
    assert solved.returncode == 0, solved.stderr
    payload = json.loads(solved.stdout)
    assert payload["ok"] is True and payload["outputs"]["force"] == pytest.approx(2.0)
    job_id = payload["job_id"]

    status = run("status", job_id, "-r", "cli-rev-2")
    assert json.loads(status.stdout)["job"]["freshness"] == "STALE"
    stale_res = run("result", job_id, "--require-revision", "cli-rev-2")
    assert stale_res.returncode == 1
    assert json.loads(stale_res.stderr)["error"]["code"] == "STALE_REVISION"

    report_path = tmp_path / "report.json"
    bench = run("benchmarks", "--out", str(report_path))
    assert bench.returncode == 0, bench.stderr
    rep = json.loads(report_path.read_text())
    assert rep["summary"]["passed"] == 21 and rep["summary"]["all_passed"] is True

    saved = run("cases", "save", "spring-case", "mechanism.spring.linear", "-i", '{"stiffness": 250, "displacement": 0.04}', "-r", "rev-case-1")
    assert saved.returncode == 0, saved.stderr
    ran = run("cases", "run", "spring-case", "--record-baseline")
    assert ran.returncode == 0, ran.stderr
    assert json.loads(ran.stdout)["comparison"]["passed"] is True


@pytest.mark.parametrize("bad", ["convergence", "conservation", "residual", "missing", "units", "revision"])
def test_no_terminal_success_for_invalid_worker_output(tmp_path, monkeypatch, bad):
    """Even faulty producer output must be checked before committing success."""
    registry = create_default_registry()
    solve = registry.solve_sync

    def faulty_worker(*args, **kwargs):
        from dataclasses import replace
        result = solve(*args, **kwargs)
        if bad == "convergence":
            result.quality.converged = "false"  # truthy under bool("false")
        elif bad in {"conservation", "residual"}:
            check = result.quality.conservation[0]
            result.quality.conservation[0] = (
                replace(check, passed=False) if bad == "conservation" else replace(check, value=check.tolerance + 1)
            )
        elif bad == "missing":
            result.outputs.clear()
        elif bad == "units":
            result.units["tip_deflection"] = "mm"
        elif bad == "revision":
            result.provenance = replace(result.provenance, source_revision="another")
        return result

    monkeypatch.setattr(registry, "solve_sync", faulty_worker)
    with JobManager(registry, tmp_path, resource_probe=_plenty_resources) as jobs:
        job = jobs.submit("beam.cantilever.fe_static", {
            "length": 0.1, "width": 0.02, "height": 0.01,
            "youngs_modulus": 2e11, "poisson_ratio": 0.3, "tip_force": 10,
        }, source_revision="1")
        status = jobs.wait(job["job_id"])
        assert status["state"] == "FAILED" and status["ok"] is False
        assert status["error"]["code"] == "OUTPUT_VALIDATION_FAILED"
        assert not (jobs.jobs_dir / job["job_id"] / "result.json").exists()


@pytest.mark.parametrize("bad", ["scalar", "request", "job", "legacy", "status", "encoding", "absent"])
def test_changed_or_unverified_job_is_preserved_but_not_returned(tmp_path, bad):
    with PhysicsSimulationService(tmp_path, resource_probe=_plenty_resources) as svc:
        result = svc.solve_and_wait("mechanism.spring.linear", {
            "stiffness": 1000.0, "displacement": 0.01,
        }, source_revision="r1")
        assert result.outputs["force"] == 10.0
        folder = svc.jobs.jobs_dir / result.job_id
    path = folder / "result.json"
    if bad == "encoding":
        path.write_bytes(b"\xff")
    elif bad == "absent":
        path.rename(folder / "archived-result.json")
    elif bad in {"legacy", "status"}:
        path = folder / "status.json"
        record = json.loads(path.read_text())
        if bad == "legacy":
            del record["result_sha256"], record["request_sha256"]
        else:
            record["source_revision"] = "r2"
        atomic_write_json(path, record)
    elif bad == "request":
        path = folder / "request.json"
        record = json.loads(path.read_text())
        record["normalized_inputs"]["stiffness"] = 2000
        atomic_write_json(path, record)
    else:
        record = json.loads(path.read_text())
        if bad == "scalar":
            record["outputs"]["force"] = 12.0
        else:
            record["job_id"] = "wrong"
        atomic_write_json(path, record)

    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    with PhysicsSimulationService(tmp_path, resource_probe=_plenty_resources) as reopened:
        with pytest.raises(SolverError) as exc:
            reopened.get_result(result.job_id, require_revision="r1")
        assert exc.value.code == FailureCode.OUTPUT_VALIDATION_FAILED
        assert {p.name: p.read_bytes() for p in folder.iterdir()} == before
