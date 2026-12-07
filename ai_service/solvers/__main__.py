"""Plan 04 solver CLI: `PYTHONPATH=ai_service python3 -m solvers <command>`.

Zero third-party dependencies. Every error prints a non-success JSON envelope
`{"ok": false, "error": {"code": ..., "message": ...}}` to stderr and exits != 0.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Optional

from .contracts import ToleranceSpec, ValidationTier
from .errors import FailureCode, SolverError
from .service import PhysicsSimulationService


def _default_state_dir() -> Path:
    env = os.environ.get("SZM_FORGE_SOLVER_STATE")
    if env:
        return Path(env)
    return Path(tempfile.gettempdir()) / "szm_forge_plan04_state"


def _read_json_input(path_or_inline: Optional[str]) -> dict:
    if not path_or_inline or path_or_inline == "-":
        text = sys.stdin.read()
    elif path_or_inline.lstrip().startswith("{"):
        text = path_or_inline
    else:
        try:
            text = Path(path_or_inline).read_text(encoding="utf-8")
        except OSError as exc:
            raise SolverError(FailureCode.INVALID_INPUT, f"Cannot read input file {path_or_inline}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SolverError(FailureCode.INVALID_INPUT, f"Malformed JSON input: {exc}") from exc
    if not isinstance(data, dict):
        raise SolverError(FailureCode.INVALID_INPUT, "Input JSON must be an object")
    return data


def _emit(obj: Any, *, stream=None) -> None:
    print(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False), file=stream or sys.stdout)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m solvers", description="SZM Forge Plan 04 validated physics solvers")
    p.add_argument("--state-dir", default=None, help="Persistent state directory (default: $SZM_FORGE_SOLVER_STATE or tempdir)")
    sub = p.add_subparsers(dest="command", required=True)

    lp = sub.add_parser("list", help="List registered solver capabilities")
    lp.add_argument("--available-only", action="store_true")
    lp.add_argument("--domain", default=None)

    dp = sub.add_parser("describe", help="Print full solver contract descriptor")
    dp.add_argument("solver_id")

    vp = sub.add_parser("validate", help="Validate & normalize inputs without solving")
    vp.add_argument("solver_id")
    vp.add_argument("--input", "-i", default="-", help="JSON file, inline JSON object, or '-' for stdin")

    sp = sub.add_parser("solve", help="Run a solver asynchronously and wait for its persisted result")
    sp.add_argument("solver_id")
    sp.add_argument("--input", "-i", default="-")
    sp.add_argument("--revision", "-r", default=None, help="Opaque project/geometry source revision")
    sp.add_argument("--allow-untracked", action="store_true")
    sp.add_argument("--timeout", type=float, default=60.0)
    sp.add_argument("--status-only", action="store_true", help="Print job status instead of full field samples")

    stp = sub.add_parser("status", help="Read persisted job status")
    stp.add_argument("job_id")
    stp.add_argument("--revision", "-r", default=None, help="Check freshness against this current revision")

    rp = sub.add_parser("result", help="Read persisted job result (rejects stale/failed jobs)")
    rp.add_argument("job_id")
    rp.add_argument("--require-revision", "-r", default=None)

    cp = sub.add_parser("cancel", help="Request cooperative cancellation of a running job")
    cp.add_argument("job_id")
    cp.add_argument("--reason", default="Cancelled via CLI")

    bp = sub.add_parser("benchmarks", help="Run validation benchmark suite (tiers 2-4)")
    bp.add_argument("--tier", type=int, default=None, choices=[2, 3, 4])
    bp.add_argument("--id", dest="benchmark_id", default=None)
    bp.add_argument("--out", default=None, help="Write full report JSON to this path atomically")
    bp.add_argument("--manifest-only", action="store_true")

    cap = sub.add_parser("cases", help="Manage repeatable saved cases & regression baselines")
    csub = cap.add_subparsers(dest="case_command", required=True)
    csub.add_parser("list", help="List saved cases")
    csave = csub.add_parser("save", help="Save a named case")
    csave.add_argument("case_id")
    csave.add_argument("solver_id")
    csave.add_argument("--input", "-i", default="-")
    csave.add_argument("--revision", "-r", required=True)
    csave.add_argument("--name", default=None)
    csave.add_argument("--overwrite", action="store_true")
    crun = csub.add_parser("run", help="Run a saved case and compare against its baseline")
    crun.add_argument("case_id")
    crun.add_argument("--revision", "-r", default=None)
    crun.add_argument("--record-baseline", action="store_true")
    crun.add_argument("--abs-tol", type=float, default=None)
    crun.add_argument("--rel-tol", type=float, default=None)
    return p


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    state_dir = Path(args.state_dir) if args.state_dir else _default_state_dir()
    try:
        with PhysicsSimulationService(state_dir) as svc:
            if args.command == "list":
                caps = svc.list_capabilities(include_unavailable=not args.available_only)
                if args.domain:
                    caps = [c for c in caps if c["domain"] == args.domain]
                _emit({"ok": True, "count": len(caps), "capabilities": caps})
                return 0
            if args.command == "describe":
                _emit({"ok": True, "descriptor": svc.describe_solver(args.solver_id)})
                return 0
            if args.command == "validate":
                _emit(svc.validate(args.solver_id, _read_json_input(args.input)))
                return 0
            if args.command == "solve":
                revision = args.revision if args.revision is not None else "untracked"
                if revision == "untracked" and not args.allow_untracked:
                    raise SolverError(
                        FailureCode.INVALID_INPUT,
                        "--revision is required (or pass --allow-untracked for standalone experiments)",
                        field="source_revision",
                    )
                result = svc.solve_and_wait(
                    args.solver_id,
                    _read_json_input(args.input),
                    source_revision=revision,
                    timeout=args.timeout,
                    allow_untracked=args.allow_untracked,
                )
                payload = result.to_dict()
                if args.status_only:
                    for f in payload.get("fields", {}).values():
                        f.pop("values", None)
                _emit(payload)
                return 0
            if args.command == "status":
                _emit({"ok": True, "job": svc.get_job(args.job_id, current_revision=args.revision)})
                return 0
            if args.command == "result":
                _emit(svc.get_result(args.job_id, require_revision=args.require_revision).to_dict())
                return 0
            if args.command == "cancel":
                # If this is a separate CLI process and the owning process already exited,
                # startup recovery has already marked any orphaned RUNNING job INTERRUPTED.
                _emit({"ok": True, "job": svc.cancel_job(args.job_id, reason=args.reason, if_terminal="noop")})
                return 0
            if args.command == "benchmarks":
                if args.manifest_only:
                    report = svc.run_benchmarks()
                    _emit({"ok": True, "manifests": report["manifests"]})
                    return 0
                tier = ValidationTier(args.tier) if args.tier is not None else None
                report = svc.run_benchmarks(tier=tier, benchmark_id=args.benchmark_id)
                if args.out:
                    from .jobs import atomic_write_json

                    atomic_write_json(Path(args.out), report)
                _emit({"ok": report["summary"]["all_passed"], "summary": report["summary"], "out_path": args.out})
                return 0 if report["summary"]["all_passed"] else 2
            if args.command == "cases":
                if args.case_command == "list":
                    _emit({"ok": True, "cases": svc.cases.list_cases()})
                    return 0
                if args.case_command == "save":
                    case = svc.save_case(
                        args.case_id,
                        args.solver_id,
                        _read_json_input(args.input),
                        source_revision=args.revision,
                        name=args.name,
                        overwrite=args.overwrite,
                    )
                    _emit({"ok": True, "case": case.to_dict()})
                    return 0
                if args.case_command == "run":
                    tols = None
                    if args.abs_tol is not None or args.rel_tol is not None:
                        # Applied to all numeric outputs of the case once solved.
                        pre = svc.run_case(args.case_id, source_revision=args.revision)
                        res_dict = pre["result"]
                        from .contracts import SolverResult

                        res_obj = SolverResult.from_dict(res_dict)
                        tols = {
                            k: ToleranceSpec(
                                abs_tol=args.abs_tol if args.abs_tol is not None else 1e-12,
                                rel_tol=args.rel_tol if args.rel_tol is not None else 1e-9,
                                rationale="CLI-specified cross-version regression tolerance",
                            )
                            for k, v in res_obj.outputs.items()
                            if isinstance(v, (int, float)) and not isinstance(v, bool)
                        }
                        svc.cases.set_baseline(args.case_id, res_obj, tolerances=tols)
                        out = svc.run_case(args.case_id, source_revision=args.revision)
                    else:
                        out = svc.run_case(
                            args.case_id,
                            source_revision=args.revision,
                            record_baseline=args.record_baseline,
                        )
                    _emit({"ok": out["comparison"]["passed"], **out})
                    return 0 if out["comparison"]["passed"] else 3
        return 0
    except SolverError as exc:
        _emit(exc.to_dict(), stream=sys.stderr)
        return 1
    except Exception as exc:  # never emit raw tracebacks as CLI protocol output
        err = SolverError(FailureCode.SOLVER_INTERNAL_ERROR, f"{type(exc).__name__}: {exc}")
        _emit(err.to_dict(), stream=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
