"""Read-only source and evidence checks from the root of the combined checkout."""
import hashlib
import json
from pathlib import Path
import subprocess

here = Path(__file__).resolve().parent
info = json.loads((here / "integration-manifest.json").read_text())
research = json.loads((here / "research-replay.json").read_text())


def git(*args):
    return subprocess.check_output(["git", *args])


def require(condition, name):
    if not condition:
        raise ValueError(name)


def read(pin, name):
    return git("show", pin + ":" + name)


code = info["product"]
main = info["base"]
repair = info["repair"]
git("merge-base", "--is-ancestor", main, code)
git("merge-base", "--is-ancestor", code, "HEAD")
require(git("diff", "--name-only", main, info["reportCarry"]).decode().splitlines()
        == info["allPathsRelativeToMain"], "unexpected changed paths")
paths = git("diff", "--name-only", main, code).decode().splitlines()
require({p for p in paths if not p.startswith("docs/")} == set(info["combinedSourceBlobs"]),
        "unexpected source set")
for name, blob in info["combinedSourceBlobs"].items():
    require(git("rev-parse", code + ":" + name).decode().strip() == blob, name)
tested = info["testedSources"]
hook = info["testLifecycle"]
git("merge-base", "--is-ancestor", code, tested)
git("merge-base", "--is-ancestor", tested, "HEAD")
require(git("diff", "--name-only", code, tested, "--", ".", ":(exclude)docs/").decode().splitlines()
        == [hook["path"]], "unexpected runtime change")
require(git("rev-parse", tested + ":" + hook["path"]).decode().strip() == hook["blob"], "UI teardown")
require(git("diff", "--name-only", main, tested).decode().splitlines()
        == sorted(info["allPathsRelativeToMain"] + info["extraPathsAtTestedSources"]), "tested path inventory")
git("diff", "--exit-code", tested, "HEAD", "--", ".", ":(exclude)docs/reports/ops-core-integration-2027")
git("diff", "--exit-code", main, "HEAD", "--", "agent_plans", ".github", "tests/security",
    "scripts/security", "cad_service/input_guard.py", "ai_service/assets")
git("diff", "--exit-code", info["architecture"], "HEAD", "--", "docs/reports/ops-core-architecture-2027",
    "docs/engineering/core-architecture/ARCHITECTURE_MANIFEST.json")
git("diff", "--exit-code", repair["head"], "HEAD", "--", "docs/reports/ops-core-repairs-2027",
    "docs/engineering/core-architecture")
filename = "docs/engineering/core-architecture/repair-manifest.json"
raw = read(repair["head"], filename)
require(hashlib.sha256(raw).hexdigest() == repair["manifestSHA256"], filename)
require(json.loads(raw)["testedProduct"] == repair["code"], "repair product")
require([row["id"] for row in info["matrix"]] == list(range(1, 39)), "deliverable inventory")
require(not info["migrationEnabled"] and not info["independentlyAccepted"], "authority changed")
require(research["product"] == tested and len(research["observations"]) == 100, "research scope")
require(research["research"] == info["research"]["head"], "research revision")
for path, digest in research["productInputs"].items():
    require(hashlib.sha256(read(tested, path)).hexdigest() == digest, path)
edits = json.loads((here / "edit-replay.json").read_text())
require(edits["product"] == code and len(edits["runs"]) == 2, "edit trials")
for run in edits["runs"]:
    require([row["n"] for row in run["results"]] == [100, 1000, 10000, 100000], "edit sizes")
    for row in run["results"]:
        require(row["full"]["state_digests"]
                and row["full"]["state_digests"] == row["incremental"]["state_digests"], "edit digest")
print("Source boundary, both parent records, migration hold, 38 deliverables and 100 research observations checked.")
