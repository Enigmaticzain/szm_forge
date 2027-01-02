"""Prepare and verify optional Git inputs. Read objects as data, never run archived code."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREFIX = "refs/tags/archive/2026-12-31/"
RESEARCH = "801bf36b86515243906c2b69841bfa2b20013f2d"
OWNER = "20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98"
TAGS = {
    PREFIX + "research/engineering-intelligence": RESEARCH,
    PREFIX + "docs/technology-research": "1b3172c70232afc8b42d8c09eb96dd4f125a2ad9",
    PREFIX + "fix/core-integration-2027": OWNER,
    PREFIX + "repair/core-engineering-2027": "18867c4aeb29e6c5cf91f1c3c017e1b2154c5723",
}
EXPANDED = "8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e"
INTAKE = "694cb7d66c16deac635892aa600bacf23070368e"
RESUME = "python3.12 -B docs/engineering/research/history.py --fetch"


# Keep authentication and transport settings, but never inherit another
# checkout's repository, index, object store or shallow boundary from a hook.
LOCAL_GIT = {
    "GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_IMPLICIT_WORK_TREE",
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_INDEX_FILE",
    "GIT_GRAFT_FILE", "GIT_REPLACE_REF_BASE", "GIT_PREFIX", "GIT_SHALLOW_FILE",
    "GIT_QUARANTINE_PATH", "GIT_CEILING_DIRECTORIES",
}


def git(*args, data=None, fetch_trees=False):
    env = {key: value for key, value in os.environ.items() if key not in LOCAL_GIT}
    env["GIT_NO_LAZY_FETCH"] = "0" if fetch_trees else "1"
    try:
        return subprocess.check_output(
            ["git", "--no-replace-objects", *args], cwd=ROOT, input=data,
            env=env, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"Git failed for {' '.join(args)[:180]}: {exc.stderr.decode()[:300]}") from exc


def verify_tags(actual):
    for ref, pin in TAGS.items():
        if actual.get(ref) != pin:
            raise ValueError(f"{ref} expected {pin}, got {actual.get(ref)}. "
                             "Do not replace a conflicting tag. Reconcile with the maintainer.")


def setup():
    refs = git("ls-remote", "--refs", "origin", *TAGS).decode()
    verify_tags({name: sha for sha, name in map(str.split, refs.splitlines())})
    # Only explicit archive refs. Do not write branches, move a tag or merge.
    git("fetch", "--no-tags", "--no-write-fetch-head", "origin", *(f"{r}:{r}" for r in TAGS))


def inputs():
    """Files consumed by the existing annual, reconstruction and owner checks."""
    hosts = json.loads((ROOT / "docs/reports/ops-planning-2027/current.json").read_bytes())
    if hosts["revisions"]["candidate"] != OWNER:
        raise ValueError("Reconcile the changed integration candidate")
    for revision in hosts["revisions"].values():
        yield revision, list(hosts["files"])
    receipt = json.loads((HERE / f"trials/products/v4/{OWNER}.json").read_bytes())
    yield OWNER, ["docs/reports/ops-core-integration-2027",
                  *(p for p in receipt["hashes"] if not p.startswith("docs/engineering/research/"))]
    yield EXPANDED, ["docs/engineering/research/registry"]
    yield INTAKE, ["docs/engineering/research"]
    yield TAGS[PREFIX + "docs/technology-research"], ["docs/engineering/research/REGISTER.md"]
    yield "0b025df5bba1f5231579585f610ba5debab4b39b", ["docs/engineering/core-architecture"]
    for rev in ("3d7129215ed6e8af57c7f523fdf0838138e2771f", "d396f27d51d3c5d6165ee61451f1bbeca435b36c"):
        yield rev, ["scripts/annual_handoff.py", "docs/reports/ops-planning-2027/research",
                    "docs/reports/ops-planning-2027/semantic/cases.csv",
                    *("agent_plans/annual/" + f for f in
                      ("registry.jsonl", "routes.txt", "first.txt", "middle.txt", "last.txt"))]


def verify(fetch=False):
    if git("rev-parse", "--is-shallow-repository").strip() == b"true":
        raise ValueError("Historical checks need full ancestry. Run git fetch --no-tags --unshallow origin main:refs/remotes/origin/main first.")
    if fetch:
        setup()
    refs = git("for-each-ref", "--format=%(objectname) %(refname)", *TAGS).decode()
    verify_tags({name: sha for sha, name in map(str.split, refs.splitlines())})
    for pin in (EXPANDED, INTAKE):
        git("merge-base", "--is-ancestor", pin, RESEARCH)
    blobs = {}
    for pin, paths in inputs():
        # Only explicit setup may retrieve missing trees in a treeless clone.
        # Read exactly the selected subtrees. Blobs are still fetched in a batch.
        raw = git("ls-tree", "-r", "-z", pin, "--", *paths, fetch_trees=fetch)
        for entry in raw.decode().strip("\0").split("\0"):
            meta, path = entry.split("\t", 1)
            blobs[meta.split()[2]] = pin + ":" + path
    # A partial clone may have commits and trees without their file contents.
    def missing():
        data = ("\n".join(blobs) + "\n").encode()
        return [l.split()[0] for l in git("cat-file", "--batch-check", data=data).decode().splitlines()
                if " blob " not in l]

    absent = missing()
    if fetch and absent:
        git("fetch", "--no-tags", "--no-write-fetch-head", "origin", "--stdin",
            data=("\n".join(absent) + "\n").encode())
        absent = missing()
    if absent:
        raise ValueError(f"Missing {len(absent)} blobs including {blobs[absent[0]]}")
    for pin, path, digest in (
        (INTAKE, "docs/engineering/research/planning-interface/coverage.csv",
         "834465b874406bc018872e5ee36c441ba89e44b067e80d9bae3fec8cb0c72098"),
        (EXPANDED, "docs/engineering/research/registry/design.json",
         "4ffc247f4a2697319b76ea68bb2c1032894125a4abc863172e10a91073749e46"),
        (OWNER, "docs/reports/ops-core-integration-2027/research-replay.json",
         "1bde0497c7b95d84ff5a83455017ba4edf63e486e0bfff2822978ec231b115eb"),
    ):
        contents = git("cat-file", "blob", pin + ":" + path)
        if sha256(contents).hexdigest() != digest:
            raise ValueError("Changed evidence " + path)
    return dict(archive_tags=len(TAGS), blobs=len(blobs), expanded=EXPANDED, intake=INTAKE, candidate=OWNER)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="contact origin and cache verified inputs")
    try:
        print(json.dumps(verify(parser.parse_args().fetch), indent=2))
    except (ValueError, OSError) as error:
        parser.error(f"{error} Retry with {RESUME}. Ordinary lookup needs no history.")
