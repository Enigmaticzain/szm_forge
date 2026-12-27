"""Read the pinned PR 234 handoff from Git as data. No checkout or patch application."""

from hashlib import sha256
import json
import subprocess

from ... import annual, evidence as ev, register as reg

OWNER = "20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98"
DIRECTORY = "docs/reports/ops-core-integration-2027/"
FILES = {
    "integration-manifest.json": "e1c2e1b1bc9b802399debf32089f7f3f427cbb6351ecc173f61b312671779175",
    "research-replay.json": "1bde0497c7b95d84ff5a83455017ba4edf63e486e0bfff2822978ec231b115eb",
    "return.json": "ec3290fb439699fb066ed7b43eb81e1e382e359b7a7548ae54fd62b24b8d68d7",
}
check = reg.check


def git(*args):
    return subprocess.check_output(["git", *args], cwd=reg.ROOT)


def document(name):
    raw = git("show", f"{OWNER}:{DIRECTORY}{name}")
    check(sha256(raw).hexdigest() == FILES[name], "owner evidence digest")
    return json.loads(raw)


def compare(receipt, owner, expected_cases):
    check(
        owner["environment"] == reg.fingerprint(reg.HERE / "trials/environment.json"),
        "runtime",
    )
    check(set(owner["observations"]) == expected_cases, "owner case set")
    inputs = owner["productInputs"]
    check(len(inputs) == 83, "owner input count")
    for path, digest in inputs.items():
        check(receipt["hashes"].get(path) == digest, f"owner input {path}")
    for key, value in owner["observations"].items():
        row = receipt["results"][key]
        check(
            row["status"] == "pass" and row["actual"] == value, f"owner outcome {key}"
        )
    gear = receipt["results"]["EXP-0231"]
    check(
        receipt["variants"]["EXP-0231"] == "fixed-placement"
        and gear["negative_passed"]
        and set(gear["actual"].values()) == {0},
        "gear negative and overlap",
    )
    return dict(inputs=len(inputs), observations=len(expected_cases))


def verify():
    manifest = document("integration-manifest.json")
    report = document("research-replay.json")
    handoff = document("return.json")
    check(manifest["pullRequest"] == 234 and report["sourcePR"] == 158, "ownership")
    check(manifest["testedSources"] == report["product"], "owner replay pin")
    check(manifest["architecture"] == annual.ARCH, "architecture")
    check(manifest["stackOrder"] == [157, 160], "stack order")
    check(set(report["stock"]["failed"]) == {"EXP-0231"}, "owner failure")
    check(
        report["proposal"]["passed"] == 100 and not report["proposal"]["carried"],
        "proposal",
    )
    # The owner carries a later UI test cleanup separately from the original product.
    blobs = dict(manifest["combinedSourceBlobs"])
    edit = manifest["testLifecycle"]
    check(edit["path"] in blobs and len(blobs) == 112, "owner source manifest")
    blobs[edit["path"]] = edit["blob"]
    for revision in {report["product"], handoff["tested"], OWNER}:
        check(reg.SHA.fullmatch(revision), "pin")
        raw = git("ls-tree", "-r", "-z", revision, "--", *sorted(blobs))
        actual = {}
        for item in raw.split(b"\0"):
            if item:
                header, name = item.split(b"\t", 1)
                actual[name.decode()] = header.split()[2].decode()
        check(actual == blobs, f"owner sources {revision}")
    receipt = ev.approved(OWNER)
    for path, digest in receipt["hashes"].items():
        if not path.startswith(reg.PREFIX + "/"):
            check(sha256(git("show", f"{OWNER}:{path}")).hexdigest() == digest, path)
    prior = report["priorProduct"]
    ev.approved(prior)  # verifies the v3 archive digest before using its ID set
    original = set(reg.read(f"{ev.PRODUCTS}v3/{prior}.json")["results"])
    check(len(original) == 100, "legacy case count")
    return dict(
        product=OWNER, source_blobs=len(blobs), **compare(receipt, report, original)
    )


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
