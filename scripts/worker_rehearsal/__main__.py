"""Run from trusted CONTROL using python3.12 -IB scripts/worker_rehearsal."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1", GIT_ALLOW_PROTOCOL="none")

from scripts import annual, plan, returns
from scripts.worker_rehearsal import combined, guidance, legacy, preflight, recovery
from scripts.worker_rehearsal.lab import ROOT, command, git, planner


def legacy_rows(key=None, missing=False):
    jobs, record = plan.load()
    if key and key not in jobs and key not in plan.cycle.batch_ids(plan.cycle.execution_batches(jobs)):
        row = next((r for group in annual.generate() for r in group if r["id"] == key), None)
        returns.require(row is not None, "Unknown canonical ID")
        return dict(id=key, preview=True, product=None, inputs=row["inputs"], track=row["track"],
                    where=row["environment"], role=row["role"], status="unverified annual inputs",
                    owner="Release owner and preceding integrator", repair="Verify dependency evidence on CONTROL",
                    verify=f"python3 -B scripts/plan.py --annual inspect {key}")
    try:
        products = {} if missing else plan.working_products(jobs)
    except ValueError as exc:
        if not key:
            raise
        result = legacy.diagnosis(key, jobs, record, {})
        result.update(status="history unverified", reason=str(exc))
        return result
    if key:
        return legacy.diagnosis(key, jobs, record, products)
    rows = []
    with combined.isolated() as root:
        base = git(ROOT, "rev-parse", "origin/main")
        combined.checkout(root, base)
        for task in legacy.SAMPLES:
            context = json.loads(planner(root, "--context", task))
            text = planner(root, "--prompt", task)
            info = legacy.diagnosis(task, jobs, record, products)
            lookup = json.loads(command(root, sys.executable, "-B",
                                        "docs/engineering/research/lookup.py", task))
            returns.require(info["product"] and context["product_sha"] == info["product"] == lookup["issued"]
                            and lookup["id"] == task and context["inputs"] == info["inputs"]
                            and info["product"] in text and task in text, "Reconcile " + task)
            info.update(prompt_bytes=len(text.encode()), lookup_in_prompt="lookup.py" in text)
            rows.append(info)
    return dict(control=base, rows=rows)


def run(args):
    if args.mode == "diagnose":
        return legacy_rows(args.id, args.missing)
    if args.mode == "skills":
        return combined.skills_only(args.base, args.reviewed_skills, args.reviewed_outcomes)
    if args.mode == "bundle":
        returns.require(args.file.is_file() and not args.file.is_symlink(), "Use a regular local bundle")
        with args.file.open("rb") as file:
            raw = file.read(65537)
        bundle = returns.parse(raw)
        group = next((g for g in annual.generate() if g[-1]["id"] == bundle.get("gate")), None)
        returns.require(group is not None, "Unknown gate")
        owners = preflight.inspect_workers(ROOT, group, bundle, candidate=args.candidate)
        return dict(result="local worker evidence only", workers=list(owners),
                    authority="unverified", combined_paths_checked=bool(args.candidate))
    if args.mode in ("inspect", "combined"):
        return combined.combine(args.base, args.heads, getattr(args, "reviewed_tree", None), args.outcomes)
    if args.mode in ("benchmark", "_trial"):
        from scripts.worker_rehearsal import benchmark
        if args.mode == "_trial":
            return benchmark.trial(args.variant == "batched")
        return benchmark.benchmark(args.pairs)
    groups = list(annual.generate())
    if args.mode == "faults":
        return recovery.faults(groups[0])
    synthetic = {k: (lambda r, name=k: guidance.synthetic(r, name)) for k in guidance.KINDS}
    result = dict(evidence="partial, synthetic providers", combinations=guidance.combinations(groups[0][0]),
                  prompts=guidance.probe(ROOT, groups, {}), synthetic=guidance.all_rows(groups, synthetic))
    if args.mode == "replay":
        result.update(legacy=legacy_rows(), historical=legacy_rows("11.001", True),
                      failures=recovery.faults(groups[0]), boundaries=recovery.boundaries())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    for name in ("replay", "faults", "prompts"):
        commands.add_parser(name)
    diag = commands.add_parser("diagnose")
    diag.add_argument("id")
    diag.add_argument("--missing", action="store_true", help="Remove working inputs by fixture")
    skills = commands.add_parser("skills", help="Only after reviewing both exact heads")
    skills.add_argument("base")
    skills.add_argument("--reviewed-skills", required=True)
    skills.add_argument("--reviewed-outcomes", required=True)
    bundle = commands.add_parser("bundle")
    bundle.add_argument("file", type=Path, help="annual_runtime.bundle JSON, local Git objects only")
    bundle.add_argument("--candidate", help="Also compare carried evidence at this exact tested commit")
    commands.add_parser("benchmark").add_argument("--pairs", type=int, default=5)
    commands.add_parser("_trial").add_argument("variant", choices=["baseline", "batched"])
    for name in ("inspect", "combined"):
        cmd = commands.add_parser(name)
        cmd.add_argument("base")
        cmd.add_argument("heads", nargs=4, help=", ".join(combined.ROLES))
        cmd.add_argument("--outcomes", help="Separate conflict check against exact #257 head")
        if name == "combined":
            cmd.add_argument("--reviewed-tree", required=True, help="Attest prior inspection of this tree")
    args = parser.parse_args()
    try:
        data = run(args)
        print(json.dumps(dict(mode="REHEARSAL ONLY", **data), indent=2, ensure_ascii=False))
        return 2 if args.mode == "combined" and data["evidence"].startswith("partial") else 0
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        print(f"REHEARSAL HOLD: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
