"""Check versioned routing without importing files or executing code from other branches."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
DIRECTORY = ROOT / "docs/engineering/core-architecture"
TESTS = ROOT / "tests/core_engineering"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(name):
    return json.loads((DIRECTORY / name).read_text(encoding="utf-8"))


def check(catalog, *, pins=False):
    manifest = read(catalog["extends"])
    require(catalog["version"] == manifest["version"] == 1 and catalog["production"] is False,
            "review contract version and status")
    for name, digest in catalog["frozen"].items():
        require(sha256((DIRECTORY / name).read_bytes()).hexdigest() == digest, "reconcile " + name)
    entries = catalog["capabilities"]
    for key, path in manifest["owners"].items():
        require(entries[key]["boundary"] == path, "owner mismatch " + key)
    require(set(read("planning.json")["dependsOn"]) <= entries.keys(), "unknown dependency")
    require(set(read("research.json")["requests"]) == catalog["researchResponses"].keys(),
            "missing research response")
    for key, entry in entries.items():
        require(re.fullmatch(r"ARC-[A-Z]+-\d{3}", key), key)
        require(all(entry[k] for k in ("owner", "api", "authored", "derived", "depends", "tests", "next")), key)
        for path in [ROOT / entry["boundary"], Path(__file__).parent / entry["contract"],
                     *(TESTS / name for name in entry["tests"])]:
            require(path.is_file(), f"{key} missing {path.name}")
    if pins:
        def show(pin, path):
            return subprocess.check_output(["git", "show", f"{pin}:{path}"], cwd=ROOT)

        study = show(catalog["researchReview"], "docs/engineering/research/manifest.json")
        review = json.loads(study)["architecture_review"]
        require(review["responses"] == catalog["researchResponses"], "changed evidence")
        require(review["sha256"] == catalog["frozen"][catalog["extends"]], "review mismatch")
        require(set(review["owners"]) == manifest["owners"].keys(), "review owner mismatch")
        plan = show(catalog["planningReview"], "scripts/annual_handoff.py").decode()
        require(sha256(study).hexdigest() in plan, "planning evidence changed")
        for key, path in manifest["owners"].items():
            require(repr(key) + ", " + repr(path) in plan, "planning boundary mismatch")
        for name, digest in catalog["frozen"].items():
            data = show(catalog["reviewedCheckpoint"], DIRECTORY.relative_to(ROOT) / name)
            require(sha256(data).hexdigest() == digest, "changed pin " + name)
    return entries


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capability", nargs="?")
    parser.add_argument("--pins", action="store_true", help="compare fetched, pinned planning and research inputs")
    args = parser.parse_args()
    entries = check(read("capabilities.json"), pins=args.pins)
    if args.capability and args.capability not in entries:
        parser.error("unknown architecture capability")
    print(json.dumps(entries[args.capability] if args.capability else sorted(entries), indent=2))
