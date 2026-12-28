"""Reconstruct owner-resolved CAD with the planning and research overlays in a private object store."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[4]
MAIN = "ff73ca64526cb29b796ae9584efe8f7393f80638"
ARCH = "0b025df5bba1f5231579585f610ba5debab4b39b"
REPAIR = "18867c4aeb29e6c5cf91f1c3c017e1b2154c5723"
OWNER = "20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98"
RESEARCH = "801bf36b86515243906c2b69841bfa2b20013f2d"
PRIOR = "58975eff27ca11dc01a7a463d7f63740a73b70bb"
OLD_RESEARCH = "d5606278c452f451328a0df5cd17a0c2a23e83b8"
PLAN = "3d7129215ed6e8af57c7f523fdf0838138e2771f"
CAD = "cad_service/main.py"
LIB = "docs/engineering/research"
ARC = "docs/engineering/core-architecture"
IR = "docs/reports/ops-core-integration-2027"
PINS = {
    "refs/heads/main": MAIN,
    **{f"refs/pull/{k}/head": v for k, v in ((157, ARCH), (158, RESEARCH), (160, REPAIR), (234, OWNER))},
}
EXPORT = [
    ".data",
    "ai_service",
    "data",
    "src",
    "cad_kernel",
    "cad_service",
    "tests",
    "scripts",
    "agent_plans",
    "docs/architecture",
    "new ui/src",
    "training/colab_finetune_workflow.py",
    LIB,
    ARC,
    IR,
    "experimental/core_engineering",
]
TESTS = [
    "tests/test_" + suite + ".py"
    for suite in (
        "mate_reference_preservation",
        "measurement_integrity",
        "contact_classification",
        "gear_sketch_integrity",
        "bom_integrity",
        "assembly_integration_integrity",
        "part_contract",
        "result_validity",
        "cad_service_contract",
        "family_occurrence",
        "cad_mass_properties",
        "cad_thread_contract",
        "part_source_rights",
        "asset_permissions",
    )
]


def require(ok, why):
    if not ok:
        raise ValueError(why)


def git(path, *args, code=0):
    env = (
        {
            k: v
            for k, v in os.environ.items()
            if k
            not in (
                "GIT_DIR",
                "GIT_WORK_TREE",
                "GIT_INDEX_FILE",
                "GIT_OBJECT_DIRECTORY",
                "GIT_COMMON_DIR",
                "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            )
        }
        if path == ROOT
        else {"PATH": os.defpath, "HOME": str(path), "GIT_CONFIG_NOSYSTEM": "1"}
    )
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    cmd = subprocess.run(["git", "-C", path, *args], stdout=subprocess.PIPE, env=env, timeout=120)
    require(cmd.returncode == code, f"Unexpected Git status in {args[0]}")
    return cmd.stdout


def live():
    refs = git(ROOT, "ls-remote", "origin", *PINS).decode().splitlines()
    require(
        {name: oid for oid, name in (line.split() for line in refs)} == PINS,
        "Reconcile changed remote heads",
    )


def prepare(work, plan):
    store = work / "objects"
    git(work, "init", "-q", str(store))
    (store / ".git/objects/info/alternates").write_bytes(
        git(ROOT, "rev-parse", "--path-format=absolute", "--git-path", "objects")
    )

    def run(*args, **kwargs):
        return git(store, *args, **kwargs)

    for before, after in (
        (ARCH, REPAIR),
        (MAIN, OWNER),
        (PRIOR, OWNER),
        (OLD_RESEARCH, RESEARCH),
        (PLAN, plan),
    ):
        run("merge-base", "--is-ancestor", before, after)
    run("update-ref", "--no-deref", "HEAD", OWNER)
    pairs = {}
    for label, left, right in (
        ("main+157", MAIN, ARCH),
        ("main+160", MAIN, REPAIR),
        ("234+158", OWNER, RESEARCH),
        ("234+156", OWNER, plan),
    ):
        conflict = label == "main+160"
        raw = run("merge-tree", "--write-tree", "--name-only", left, right, code=int(conflict))
        tree, *paths = raw.decode().split("\n\n", 1)[0].splitlines()
        require(paths == ([CAD] if conflict else []), f"Unexpected conflicts in {label}")
        pairs[label] = dict(tree=tree, conflicts=paths)
        if conflict:
            count = run("show", tree + ":" + CAD).count(b"<<<<<<< ")
            require(count == 4, "Reconcile changed conflict regions")
            pairs[label]["regions"] = count
    # Local anonymous parent links provide the correct merge base for the last overlay.
    parent = (
        run(
            "-c",
            "user.name=Replay",
            "-c",
            "user.email=replay@example.invalid",
            "commit-tree",
            pairs["234+158"]["tree"],
            "-p",
            OWNER,
            "-p",
            RESEARCH,
            "-m",
            "Isolated comparison",
        )
        .decode()
        .strip()
    )
    tree = run("merge-tree", "--write-tree", parent, plan).decode().strip()
    require(re.fullmatch("[0-9a-f]{40}", tree), "Unresolved combination")
    for rev, path in (
        (OWNER, "cad_service"),
        (OWNER, "ai_service"),
        (OWNER, "cad_kernel"),
        (OWNER, "tests"),
        (OWNER, IR),
        (ARCH, ARC + "/ARCHITECTURE_MANIFEST.json"),
        (REPAIR, ARC),
        (RESEARCH, LIB),
        (plan, "agent_plans/annual"),
    ):
        require(
            run("rev-parse", tree + ":" + path) == run("rev-parse", rev + ":" + path),
            "Unexpected change to " + path,
        )

    def extract(ref, root, files):
        pack = work / "export.tar"
        run("archive", "--output", str(pack), ref, *files)
        with tarfile.open(pack) as archive:
            archive.extractall(root, filter="data")

    src = work / "source"
    src.mkdir()
    extract(tree, src, EXPORT)
    old = work / "previous"
    old.mkdir()
    extract(OLD_RESEARCH, old, [LIB])
    extract(tree, old, ["cad_service", "cad_kernel", "data"])
    return src, store, dict(pins=PINS, planning_basis=plan, combined_tree=tree, pairs=pairs)


def normalized(value):
    if isinstance(value, dict):
        return {
            k: normalized(v)
            for k, v in value.items()
            if k not in ("duration_ns", "python_peak_bytes", "peak_bytes")
        }
    if isinstance(value, list):
        return [normalized(item) for item in value]
    return value


def replay(work, src, store, opts):
    env = dict(
        HOME=str(work),
        PATH=os.defpath,
        GIT_DIR=str(store / ".git"),
        GIT_WORK_TREE=str(src),
        GIT_CONFIG_NOSYSTEM="1",
        GIT_NO_REPLACE_OBJECTS="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        SZM_CAD_DOCUMENT_DIR=str(work / "docs"),
    )

    def run(*args, cwd=src, extra=None, expected=0):
        p = subprocess.run(
            args, cwd=cwd, text=True, capture_output=True, timeout=540, env=env | (extra or {})
        )
        if p.returncode != expected:
            raise RuntimeError(
                f"{args[:4]} returned {p.returncode}\n{p.stdout[-1400:]}\n{p.stderr[-1500:]}"
            )
        return p.stdout

    product = run(sys.executable, "-B", IR + "/verify.py").strip()
    research = opts.research_python.absolute()
    environment = run(research, "-IB", LIB + "/trials/environment.py", "--check").strip()
    cmd = [research, "-B", "-m", "docs.engineering.research.trials.revalidate"]
    old = json.loads(run(*cmd, "EXP-0231", cwd=work / "previous", expected=1))
    fault = old["results"]["EXP-0231"]
    require(
        fault
        == dict(status="failed", reason="AssertionError: scalar-only center check missed interference"),
        f"Historical gear mismatch did not reproduce: {fault}",
    )
    full = json.loads(run(*cmd, "--capture", OWNER))
    partial = json.loads(run(*cmd, "--capture", OWNER, "--changed-from", PRIOR))
    gear = "cad_service/standard_parts.py"
    require(old["hashes"][gear] == full["hashes"][gear], "Gear source mismatch")
    require(len(full["results"]) == 108 and not full["carried"], "Incomplete research replay")
    require(
        all(
            v["status"] == "pass" and (v.get("negative_passed") or v.get("rejection"))
            for v in full["results"].values()
        ),
        "Missing research control",
    )
    require(full["variants"]["EXP-0231"] == "fixed-placement", "Wrong variant")
    reference = json.loads(
        run(
            research,
            "-B",
            "-c",
            """
import json,sys
from docs.engineering.research.evidence import approved
print(json.dumps(approved(sys.argv[1])))
""",
            OWNER,
        )
    )
    for comparison in (partial, reference):
        require(
            all(full[key] == comparison[key] for key in ("hashes", "inputs", "variants", "product"))
            and normalized(full["results"]) == normalized(comparison["results"]),
            "Stale observations",
        )
    stale = work / "changed"
    (stale / "cad_service").mkdir(parents=True)
    (stale / "cad_service/__init__.py").write_bytes((src / "cad_service/__init__.py").read_bytes())
    text = (src / gear).read_text()
    require(text.count('"clearance_verified": False') == 1, "Changed gear implementation")
    (stale / gear).write_text(text.replace('"clearance_verified": False', '"clearance_verified": True'))
    negative = run(
        research,
        "-B",
        "-c",
        """
import json,sys
from pathlib import Path
from docs.engineering.research import profiles
lib=Path('docs/engineering/research')
print(profiles.identify(Path(sys.argv[1]),'EXP-0231',lib,json.loads((lib/profiles.REVIEW).read_text())))
""",
        str(stale),
    ).strip()
    require(negative == "unqualified", "Unexpected clearance advice")
    prior = json.loads((src / LIB / ("trials/products/v4/" + PRIOR + ".json")).read_text())
    changed = [p for p, h in full["hashes"].items() if prior["hashes"].get(p) != h]
    summary = dict(
        verification=product,
        environment=environment,
        research=dict(
            prior=PRIOR,
            changed_paths=sorted(changed),
            full=len(full["results"]),
            carried=len(partial["carried"]),
            rerun=sorted(set(full["results"]) - set(partial["carried"])),
            normalized_sha256=sha256(
                json.dumps(normalized(full["results"]), sort_keys=True).encode()
            ).hexdigest(),
            historical_failure=fault,
            variant=full["variants"]["EXP-0231"],
            changed_variant=negative,
            gear=normalized(full["results"]["EXP-0231"]),
        ),
        cad={},
    )
    tests = sorted(
        TESTS + [str(p.relative_to(src)) for p in (src / "tests").glob("test_cad_document_*.py")]
    )
    require(len(tests) == 17, "Reassess CAD suite coverage")
    for backend, py in (("mesh", opts.mesh_python), ("exact", opts.cad_python)):
        py = py.absolute()
        mode = {"SZM_CAD_DOCUMENT_DIR": str(work / backend)}
        if backend == "exact":
            mode["SZM_REQUIRE_EXACT"] = "1"
        versions = json.loads(
            run(
                py,
                "-B",
                "-c",
                """
from importlib.metadata import distributions
import json
print(json.dumps({p.name.lower():p.version for p in distributions()
    if p.name.lower() in ['cadquery','cadquery-ocp','manifold3d','trimesh','pytest']}))
""",
            )
        )
        require(
            ("cadquery" in versions) == ("cadquery-ocp" in versions) == (backend == "exact"),
            "Wrong kernel",
        )
        probe = json.loads(
            run(
                py,
                "-B",
                "-m",
                "docs.engineering.research.trials.products.assembly",
                "--backend",
                backend,
                extra=mode,
            )
        )
        require(probe["all_refused"] and len(probe["observations"]) == 3, "Missing contradiction check")
        output = run(
            py,
            "-B",
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-rs",
            "--tb=short",
            *tests,
            extra=mode,
        )
        stat = {
            label: int(count)
            for count, label in re.findall(
                r"(\d+) (passed|skipped|subtests passed)", output.splitlines()[-1]
            )
        }
        require(stat.get("passed", 0) > 500 and stat.get("subtests passed", 0) > 300, output[-500:])
        summary["cad"][backend] = dict(versions=versions, probe=probe, counts=stat)
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--planning", default=PLAN)
    p.add_argument("--live", action="store_true")
    p.add_argument("--check", action="store_true")
    for kind in ("research", "mesh", "cad"):
        p.add_argument("--" + kind + "-python", type=Path, required=True)
    opts = p.parse_args()
    require(re.fullmatch("[0-9a-f]{40}", opts.planning), "Pass a full reviewed planning revision")
    if opts.live:
        live()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        src, store, report = prepare(work, opts.planning)
        report.update(replay(work, src, store, opts))
    if opts.live:
        live()
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    if opts.check:
        recorded = json.loads(Path(__file__).with_name("observed.json").read_text())
        if opts.planning != PLAN:
            for obj in (report, recorded):
                del obj["combined_tree"], obj["planning_basis"], obj["pairs"]["234+156"]["tree"]
        require(recorded == report, "Reconcile changed observations")


if __name__ == "__main__":
    main()
