"""Plan 04 WP3 crash-safe asynchronous solver job manager.

Guarantees:
- Caller/UI thread NEVER executes solver math: bounded ThreadPoolExecutor
  (default <= 2 workers, started lazily on first submit, zero idle threads).
- Durable request + status before work starts; atomic tmp -> fsync -> os.replace
  writes; result.json is committed BEFORE status transitions to SUCCEEDED.
- Resource admission gate at submit AND dequeue: keeps >= max(30% RAM, 256 MiB)
  free after reserving estimated peak RAM, plus disk headroom; per-job hard cap.
- Cooperative cancellation both while queued and inside solver loops.
- Restart recovery marks any persisted QUEUED/RUNNING job as INTERRUPTED
  (`ok=False`, `JOB_INTERRUPTED`) — never resumed blindly or reported as success.
- Opaque source_revision bound at submit; stale results are flagged and rejected
  by `get_result(..., require_revision=...)` with STALE_REVISION.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from .contracts import (
    NON_CERTIFICATION_DISCLAIMER, SOLVER_CONTRACT_VERSION,
    CancellationToken, ResourceEstimate, SolverResult, sha256_snapshot,
)
from .errors import FailureCode, SolverError
from .registry import SolverRegistry
from .integrity import validate_physics

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
MiB = 1024 * 1024


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def validate_identifier(value: str, kind: str = "job_id") -> str:
    if not isinstance(value, str) or not _ID_RE.match(value) or ".." in value:
        raise SolverError(FailureCode.INVALID_INPUT, f"Invalid {kind} {value!r}: must match {_ID_RE.pattern} without '..'", field=kind)
    return value


def validate_revision(revision: str, *, allow_untracked: bool = False) -> str:
    if not isinstance(revision, str) or not revision.strip() or len(revision) > 256:
        raise SolverError(FailureCode.INVALID_INPUT, "source_revision must be a non-empty opaque string (<= 256 chars)", field="source_revision")
    if not allow_untracked and revision.strip().lower() in ("untracked", "unknown", "none", "null"):
        raise SolverError(
            FailureCode.INVALID_INPUT,
            f"Async jobs require an explicit project/geometry source_revision (got {revision!r}); "
            "pass allow_untracked=True only for standalone experiments",
            field="source_revision",
        )
    return revision


class JobState(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    INTERRUPTED = "INTERRUPTED"


TERMINAL_STATES = frozenset(
    {JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED, JobState.INTERRUPTED}
)


@dataclass(frozen=True)
class ResourcePolicy:
    max_workers: int = 2
    min_free_ram_fraction: float = 0.30  # keep >= 30% of host RAM free (>= 1.14 GiB on 3.8 GiB host)
    min_free_ram_bytes: int = 256 * MiB
    max_job_ram_bytes: int = 512 * MiB
    min_free_disk_bytes: int = 64 * MiB
    max_queued_jobs: int = 64

    def __post_init__(self) -> None:
        if not (1 <= self.max_workers <= 2):
            raise ValueError("Plan 04 sandbox policy requires 1 <= max_workers <= 2")


@dataclass(frozen=True)
class HostResources:
    total_ram_bytes: int
    available_ram_bytes: int
    free_disk_bytes: int


def probe_host_resources(root: Path) -> HostResources:
    total_ram = 0
    avail_ram = 0
    try:
        with open("/proc/meminfo", "r", encoding="ascii") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    total_ram = int(line.split()[1]) * 1024
                elif line.startswith("MemAvailable:"):
                    avail_ram = int(line.split()[1]) * 1024
    except OSError:
        pass
    if total_ram <= 0 and hasattr(os, "sysconf"):
        try:
            total_ram = int(os.sysconf("SC_PAGE_SIZE")) * int(os.sysconf("SC_PHYS_PAGES"))
        except (ValueError, OSError):
            total_ram = 4 * 1024 * MiB
    if avail_ram <= 0 and hasattr(os, "sysconf"):
        try:
            avail_ram = int(os.sysconf("SC_PAGE_SIZE")) * int(os.sysconf("SC_AVPHYS_PAGES"))
        except (ValueError, OSError):
            avail_ram = total_ram // 2
    free_disk = shutil.disk_usage(str(root)).free
    return HostResources(total_ram, avail_ram, free_disk)


def atomic_write_json(path: Path, payload: Mapping[str, Any]) -> None:
    """Write canonical strict JSON atomically on the same filesystem + fsync dir."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
        if hasattr(os, "O_DIRECTORY"):
            try:
                dfd = os.open(str(path.parent), os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(dfd)
                finally:
                    os.close(dfd)
            except OSError:
                pass
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def read_json_object(path: Path, *, not_found_code: FailureCode = FailureCode.JOB_NOT_FOUND) -> Dict[str, Any]:
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise SolverError(not_found_code, f"Record not found: {path.name}", details={"path": str(path)}) from None
    except (OSError, UnicodeDecodeError) as exc:
        raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, f"Unable to read {path}: {exc}") from exc
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise SolverError(
            FailureCode.OUTPUT_VALIDATION_FAILED,
            f"Corrupt persisted JSON at {path}: {exc}",
            details={"path": str(path)},
        ) from exc
    if not isinstance(data, dict):
        raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, f"Expected JSON object at {path}")
    return data


@dataclass
class _ActiveJob:
    token: CancellationToken
    done: threading.Event
    status: Dict[str, Any]


class JobManager:
    """Persistent, bounded-concurrency solver job queue."""

    def __init__(
        self,
        registry: SolverRegistry,
        root_dir: os.PathLike[str] | str,
        *,
        policy: Optional[ResourcePolicy] = None,
        revision_provider: Optional[Callable[[], str]] = None,
        resource_probe: Optional[Callable[[Path], HostResources]] = None,
    ) -> None:
        self.registry = registry
        self.root = Path(root_dir)
        self.jobs_dir = self.root / "jobs"
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.policy = policy or ResourcePolicy()
        self.revision_provider = revision_provider
        self.resource_probe = resource_probe or probe_host_resources
        self._lock = threading.RLock()
        self._active: Dict[str, _ActiveJob] = {}
        self._executor: Optional[ThreadPoolExecutor] = None
        self._closed = False
        self.interrupted_on_startup: List[str] = self._recover_interrupted()

    # ── Persistence helpers ──
    def _job_dir(self, job_id: str) -> Path:
        validate_identifier(job_id)
        return self.jobs_dir / job_id

    def _status_path(self, job_id: str) -> Path:
        return self._job_dir(job_id) / "status.json"

    def _request_path(self, job_id: str) -> Path:
        return self._job_dir(job_id) / "request.json"

    def _result_path(self, job_id: str) -> Path:
        return self._job_dir(job_id) / "result.json"

    def _recover_interrupted(self) -> List[str]:
        recovered: List[str] = []
        for child in sorted(self.jobs_dir.iterdir()):
            if not child.is_dir() or not _ID_RE.match(child.name):
                continue
            status_path = child / "status.json"
            if not status_path.exists():
                continue
            try:
                status = read_json_object(status_path)
            except SolverError:
                # Truncated status from an unflushed kill: mark explicitly interrupted if a request exists.
                if (child / "request.json").exists():
                    status = {"job_id": child.name, "state": JobState.RUNNING.value, "solver_id": "unknown"}
                else:
                    continue
            if status.get("state") in (JobState.QUEUED.value, JobState.RUNNING.value):
                prev_state = status["state"]
                status.update(
                    {
                        "state": JobState.INTERRUPTED.value,
                        "updated_utc": utc_now(),
                        "finished_utc": utc_now(),
                        "ok": False,
                        "error": {
                            "code": FailureCode.JOB_INTERRUPTED.value,
                            "message": f"Process restarted while job was {prev_state}; job was not resumed or marked successful.",
                            "details": {"previous_state": prev_state},
                        },
                    }
                )
                # Never trust a result from a job whose terminal commit was incomplete.
                result_path = child / "result.json"
                if result_path.exists():
                    try:
                        result_path.unlink()
                    except OSError:
                        pass
                atomic_write_json(status_path, status)
                recovered.append(child.name)
        return recovered

    def _persist_status(self, job_id: str, status: Mapping[str, Any]) -> None:
        atomic_write_json(self._status_path(job_id), status)

    # ── Resource gating ──
    def check_resources(self, estimate: ResourceEstimate) -> HostResources:
        if estimate.peak_ram_bytes > self.policy.max_job_ram_bytes:
            raise SolverError(
                FailureCode.RESOURCE_LIMIT,
                f"Estimated peak RAM {estimate.peak_ram_bytes / MiB:.1f} MiB exceeds per-job cap "
                f"{self.policy.max_job_ram_bytes / MiB:.1f} MiB",
                details={"peak_ram_bytes": estimate.peak_ram_bytes, "cap_bytes": self.policy.max_job_ram_bytes},
            )
        host = self.resource_probe(self.root)
        required_free = max(
            int(self.policy.min_free_ram_fraction * host.total_ram_bytes),
            self.policy.min_free_ram_bytes,
        )
        projected_free = host.available_ram_bytes - estimate.peak_ram_bytes
        if host.total_ram_bytes > 0 and projected_free < required_free:
            raise SolverError(
                FailureCode.RESOURCE_LIMIT,
                f"Insufficient RAM headroom: available {host.available_ram_bytes / MiB:.1f} MiB minus job "
                f"{estimate.peak_ram_bytes / MiB:.1f} MiB = {projected_free / MiB:.1f} MiB < required "
                f"{required_free / MiB:.1f} MiB ({self.policy.min_free_ram_fraction:.0%} reserve)",
                details={
                    "available_ram_bytes": host.available_ram_bytes,
                    "job_peak_ram_bytes": estimate.peak_ram_bytes,
                    "required_free_ram_bytes": required_free,
                },
            )
        required_disk = self.policy.min_free_disk_bytes + estimate.scratch_bytes
        if host.free_disk_bytes < required_disk:
            raise SolverError(
                FailureCode.RESOURCE_LIMIT,
                f"Insufficient disk: {host.free_disk_bytes / MiB:.1f} MiB free < {required_disk / MiB:.1f} MiB required",
                details={"free_disk_bytes": host.free_disk_bytes, "required_disk_bytes": required_disk},
            )
        return host

    # ── Public API ──
    def submit(
        self,
        solver_id: str,
        inputs: Mapping[str, Any],
        *,
        source_revision: str,
        job_id: Optional[str] = None,
        allow_untracked: bool = False,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        revision = validate_revision(source_revision, allow_untracked=allow_untracked)
        if not isinstance(inputs, Mapping):
            raise SolverError(FailureCode.INVALID_INPUT, "inputs must be a JSON object")
        # Rejects unknown solvers AND UNAVAILABLE capabilities before creating any job record.
        descriptor, normalized, estimate = self.registry.validate_and_estimate(solver_id, inputs)

        with self._lock:
            if self._closed:
                raise SolverError(FailureCode.JOB_STATE_CONFLICT, "JobManager is shut down")
            self.check_resources(estimate)
            active_count = sum(1 for a in self._active.values() if a.status["state"] in (JobState.QUEUED.value, JobState.RUNNING.value))
            if active_count >= self.policy.max_queued_jobs:
                raise SolverError(FailureCode.RESOURCE_LIMIT, f"Queue full ({active_count} >= {self.policy.max_queued_jobs})")

            jid = job_id or f"job-{uuid.uuid4().hex[:16]}"
            validate_identifier(jid)
            jdir = self._job_dir(jid)
            if jdir.exists():
                raise SolverError(FailureCode.JOB_STATE_CONFLICT, f"Job ID {jid!r} already exists", details={"job_id": jid})
            jdir.mkdir(parents=True)

            input_sha = sha256_snapshot(normalized)
            now = utc_now()
            request = {
                "job_id": jid,
                "solver_id": solver_id,
                "solver_version": descriptor.version,
                "source_revision": revision,
                "created_utc": now,
                "inputs": dict(inputs),
                "normalized_inputs": normalized,
                "input_sha256": input_sha,
                "resource_estimate": estimate.to_dict(),
                "metadata": dict(metadata or {}),
            }
            # Durable request BEFORE queueing.
            atomic_write_json(self._request_path(jid), request)
            status: Dict[str, Any] = {
                "job_id": jid,
                "state": JobState.QUEUED.value,
                "solver_id": solver_id,
                "solver_version": descriptor.version,
                "source_revision": revision,
                "progress": 0.0,
                "stage": "queued",
                "request_sha256": sha256_snapshot(request),
                "created_utc": now,
                "updated_utc": now,
                "started_utc": None,
                "finished_utc": None,
                "cancel_requested": False,
                "stale_at_completion": False,
                "resource_estimate": estimate.to_dict(),
                "ok": None,
                "error": None,
            }
            self._persist_status(jid, status)
            active = _ActiveJob(CancellationToken(), threading.Event(), status)
            self._active[jid] = active
            if self._executor is None:
                self._executor = ThreadPoolExecutor(max_workers=self.policy.max_workers, thread_name_prefix="szm-solver")
            self._executor.submit(self._run_job, jid, request, active)
            return dict(status)

    def _transition(
        self,
        jid: str,
        active: _ActiveJob,
        *,
        expected: Tuple[JobState, ...],
        new_state: JobState,
        **updates: Any,
    ) -> bool:
        with self._lock:
            current = JobState(active.status["state"])
            if current not in expected:
                return False
            active.status.update(updates)
            active.status["state"] = new_state.value
            active.status["updated_utc"] = utc_now()
            self._persist_status(jid, active.status)
            return True

    def _run_job(self, jid: str, request: Mapping[str, Any], active: _ActiveJob) -> None:
        try:
            estimate = ResourceEstimate(**request["resource_estimate"])
            if active.token.is_cancelled:
                self._transition(
                    jid, active, expected=(JobState.QUEUED,), new_state=JobState.CANCELLED,
                    stage="cancelled", finished_utc=utc_now(), ok=False,
                    error={"code": FailureCode.CANCELLED.value, "message": active.token.reason},
                )
                return
            try:
                self.check_resources(estimate)
            except SolverError as exc:
                self._transition(
                    jid, active, expected=(JobState.QUEUED,), new_state=JobState.FAILED,
                    stage="resource_gate", finished_utc=utc_now(), ok=False, error=exc.to_dict()["error"],
                )
                return

            if not self._transition(
                jid, active, expected=(JobState.QUEUED,), new_state=JobState.RUNNING,
                stage="starting", started_utc=utc_now(), progress=0.0,
            ):
                return  # cancelled while queued

            last_write = [time.monotonic(), 0.0, ""]

            def on_progress(frac: float, stage: str) -> None:
                with self._lock:
                    if active.status["state"] != JobState.RUNNING.value:
                        return
                    now_m = time.monotonic()
                    active.status["progress"] = max(active.status["progress"], frac)
                    active.status["stage"] = stage
                    if (
                        frac >= 1.0
                        or frac - last_write[1] >= 0.05
                        or (stage != last_write[2] and now_m - last_write[0] >= 0.1)
                        or now_m - last_write[0] >= 0.25
                    ):
                        active.status["updated_utc"] = utc_now()
                        self._persist_status(jid, active.status)
                        last_write[:] = [now_m, frac, stage]

            try:
                result = self.registry.solve_sync(
                    request["solver_id"],
                    request["normalized_inputs"],
                    source_revision=request["source_revision"],
                    job_id=jid,
                    cancel_token=active.token,
                    progress=on_progress,
                )
                stale = False
                if self.revision_provider is not None:
                    current_rev = self.revision_provider()
                    if current_rev != request["source_revision"]:
                        result.evaluate_freshness(current_rev)
                        stale = True
                # Commit result BEFORE terminal SUCCEEDED status.
                payload = result.to_dict()
                self._check_result(jid, request, payload)
                digest = sha256_snapshot(payload)
                atomic_write_json(self._result_path(jid), payload)
                self._transition(
                    jid, active, expected=(JobState.RUNNING,), new_state=JobState.SUCCEEDED,
                    progress=1.0, stage="complete", finished_utc=utc_now(), ok=True,
                    stale_at_completion=stale, result_sha256=digest, error=None,
                )
            except SolverError as exc:
                state = JobState.CANCELLED if exc.code == FailureCode.CANCELLED else JobState.FAILED
                self._transition(
                    jid, active, expected=(JobState.RUNNING,), new_state=state,
                    stage="cancelled" if state == JobState.CANCELLED else "failed",
                    finished_utc=utc_now(), ok=False, error=exc.to_dict()["error"],
                )
            except Exception as exc:  # defensive: never leave job stuck in RUNNING
                err = SolverError(FailureCode.SOLVER_INTERNAL_ERROR, f"{type(exc).__name__}: {exc}")
                self._transition(
                    jid, active, expected=(JobState.RUNNING,), new_state=JobState.FAILED,
                    stage="failed", finished_utc=utc_now(), ok=False, error=err.to_dict()["error"],
                )
        finally:
            with self._lock:
                active.done.set()
                self._active.pop(jid, None)

    def get_status(self, job_id: str, *, current_revision: Optional[str] = None) -> Dict[str, Any]:
        status = read_json_object(self._status_path(job_id))
        if current_revision is not None and status.get("state") == JobState.SUCCEEDED.value:
            status["freshness"] = "CURRENT" if current_revision == status.get("source_revision") else "STALE"
        return status

    def list_jobs(self, *, current_revision: Optional[str] = None) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for child in sorted(self.jobs_dir.iterdir()):
            if child.is_dir() and (child / "status.json").exists():
                out.append(self.get_status(child.name, current_revision=current_revision))
        out.sort(key=lambda s: s.get("created_utc", ""))
        return out

    def cancel(self, job_id: str, *, reason: str = "Cancelled by user", if_terminal: str = "raise") -> Dict[str, Any]:
        status = self.get_status(job_id)
        state = JobState(status["state"])
        if state in TERMINAL_STATES:
            if if_terminal == "noop":
                return status
            raise SolverError(
                FailureCode.JOB_STATE_CONFLICT,
                f"Cannot cancel job {job_id} in terminal state {state.value}",
                details={"job_id": job_id, "state": state.value},
            )
        with self._lock:
            active = self._active.get(job_id)
            if active is not None:
                active.token.cancel(reason)
                if active.status["state"] == JobState.QUEUED.value:
                    self._transition(
                        job_id, active, expected=(JobState.QUEUED,), new_state=JobState.CANCELLED,
                        stage="cancelled", cancel_requested=True, finished_utc=utc_now(), ok=False,
                        error={"code": FailureCode.CANCELLED.value, "message": reason},
                    )
                else:
                    active.status["cancel_requested"] = True
                    active.status["stage"] = "cancelling"
                    self._persist_status(job_id, active.status)
            else:
                # Job belongs to a prior/foreign process and is still queued/running: record cancel request durably.
                status["cancel_requested"] = True
                status["updated_utc"] = utc_now()
                atomic_write_json(self._status_path(job_id), status)
        return self.get_status(job_id)

    def _check_result(self, job_id: str, request: Mapping[str, Any], payload: Mapping[str, Any]) -> None:
        """Check raw wire values before from_dict can coerce a flag or default a field."""
        try:
            solver = request["solver_id"]
            provenance = payload["provenance"]
            quality = payload["quality"]
            if (payload["ok"] is not True or payload["job_id"] != job_id or request["job_id"] != job_id
                    or payload["solver_id"] != solver or provenance["solver_id"] != solver
                    or provenance["solver_version"] != request["solver_version"]
                    or provenance["contract_version"] != SOLVER_CONTRACT_VERSION
                    or provenance["source_revision"] != request["source_revision"]
                    or provenance["input_sha256"] != request["input_sha256"]
                    or sha256_snapshot(request["normalized_inputs"]) != request["input_sha256"]
                    or sha256_snapshot(payload["input_snapshot"]) != request["input_sha256"]):
                raise ValueError("mismatched solver or input provenance")
            if (not isinstance(provenance["runtime"], str) or not provenance["runtime"].strip()
                    or datetime.fromisoformat(provenance["created_utc"]).utcoffset() is None
                    or type(payload["wall_time_s"]) not in (int, float)
                    or not math.isfinite(payload["wall_time_s"]) or payload["wall_time_s"] < 0
                    or payload["validity"] not in ("current", "stale")):
                raise ValueError("missing solver runtime or validity evidence")
            if quality["converged"] is not True or not isinstance(quality["conservation"], list):
                raise ValueError("missing convergence or conservation evidence")
            for check in quality["conservation"]:
                if (check["passed"] is not True
                        or type(check["value"]) not in (int, float)
                        or type(check["tolerance"]) not in (int, float)
                        or abs(check["value"]) > check["tolerance"]):
                    raise ValueError("invalid conservation evidence")
            # Sealed results can be reopened after a custom handler is unloaded.
            # Never reinterpret old fields against a different solver version.
            if solver in self.registry:
                descriptor = self.registry.get_descriptor(solver)
                if descriptor.version != request["solver_version"] or descriptor.method != provenance["method"]:
                    raise ValueError("solver definition changed")
                if sha256_snapshot(descriptor.validate_inputs(request["inputs"])) != request["input_sha256"]:
                    raise ValueError("declared inputs or units disagree with normalized snapshot")
                if (payload["assumptions"] != list(descriptor.assumptions)
                        or payload["disclaimer"] != NON_CERTIFICATION_DISCLAIMER
                        or payload["limitations"] != list(descriptor.limitations)
                        or payload["benchmark_ids"] != list(descriptor.benchmark_ids)
                        or type(payload["validation_tier"]) is not int
                        or payload["validation_tier"] != int(descriptor.validation_tier)):
                    raise ValueError("inconsistent validation scope")
                if descriptor.validate_outputs(payload["outputs"]) != payload["units"]:
                    raise ValueError("output units do not match the solver")
                validate_physics(descriptor, request["normalized_inputs"], payload["outputs"],
                                 quality, payload["fields"])
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError, SolverError) as exc:
            raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED,
                              f"Invalid result for job {job_id}: {exc}") from exc

    def get_result(self, job_id: str, *, require_revision: Optional[str] = None) -> SolverResult:
        status = self.get_status(job_id)
        try:
            state = JobState(status["state"])
        except (KeyError, ValueError) as exc:
            raise SolverError(FailureCode.OUTPUT_VALIDATION_FAILED, "Invalid job state") from exc
        if state != JobState.SUCCEEDED:
            err = status.get("error") or {}
            code = FailureCode(err.get("code", FailureCode.JOB_STATE_CONFLICT.value)) if err else FailureCode.JOB_STATE_CONFLICT
            msg = err.get("message") or f"Job {job_id} has no result (state={state.value})"
            raise SolverError(code, msg, details={"job_id": job_id, "state": state.value, **err.get("details", {})})
        invalid = FailureCode.OUTPUT_VALIDATION_FAILED
        request = read_json_object(self._request_path(job_id), not_found_code=invalid)
        payload = read_json_object(self._result_path(job_id), not_found_code=invalid)
        try:
            # The terminal commit covers both immutable snapshots. Leave unsealed
            # historical files intact and require a new solve for current evidence.
            if (status["ok"] is not True or status["cancel_requested"] is not False
                    or any(status[k] != request[k] for k in
                           ("job_id", "solver_id", "solver_version", "source_revision"))
                    or status.get("request_sha256") != sha256_snapshot(request)
                    or status.get("result_sha256") != sha256_snapshot(payload)):
                raise ValueError("unverified or changed worker record")
            self._check_result(job_id, request, payload)
            result = SolverResult.from_dict(payload)
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError, RecursionError) as exc:
            raise SolverError(invalid, f"Invalid result for job {job_id}, rerun required: {exc}") from exc
        if require_revision is not None:
            result.require_current(require_revision)
        return result

    def wait(self, job_id: str, *, timeout: Optional[float] = 30.0, poll_interval: float = 0.02) -> Dict[str, Any]:
        deadline = None if timeout is None else time.monotonic() + timeout
        with self._lock:
            active = self._active.get(job_id)
        if active is not None:
            remaining = None if deadline is None else max(0.0, deadline - time.monotonic())
            active.done.wait(remaining)
        else:
            while True:
                status = self.get_status(job_id)
                if JobState(status["state"]) in TERMINAL_STATES:
                    break
                if deadline is not None and time.monotonic() >= deadline:
                    break
                time.sleep(poll_interval)
        return self.get_status(job_id)

    def shutdown(self, *, cancel_running: bool = True, wait: bool = True) -> None:
        with self._lock:
            self._closed = True
            if cancel_running:
                for active in self._active.values():
                    if active.status["state"] in (JobState.QUEUED.value, JobState.RUNNING.value):
                        active.token.cancel("JobManager shutdown")
            executor = self._executor
        if executor is not None:
            executor.shutdown(wait=wait, cancel_futures=False)
        if wait:
            for active in list(self._active.values()):
                active.done.wait(5.0)

    def __enter__(self) -> "JobManager":
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.shutdown(cancel_running=True, wait=True)
