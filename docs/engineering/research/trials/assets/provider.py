"""Read one approved local metadata file. No remote requests or payload traversal."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from ai_service.assets import simready
from .run import checked_bytes, disc, require

# Public observations in PR 141, not a substitute for rechecking on an approved host.
NVIDIA_SHA = "6aed0e20835b00224abee149ed629ed1ff318e72a51416d8a5f4addb3cc72e09"
NVIDIA_ID = "simready.hf.nvidia.simready-assets.consumable_bearing_ball_a01.2026.10.08_234656699329"
GAZEBO_SHA = "bfa166af8cffca79979bef986d7cb66a093f9dcb9acac5f9efff70a7676d449f"
INDEX_SHA = "b0df529eb8a2de6374543dc38c05f7be672e98a0a101cb6070287b1642dc3c61"


def supplier(path):
    raw = checked_bytes(path, 572, NVIDIA_SHA)
    packaging = simready.parse_packaging_manifest(raw, expected_package_id=NVIDIA_ID)
    require(packaging.license == "CC-BY-4.0", "unexpected declared terms")
    return dict(
        locator=simready.NVIDIA_BEARING_URL,
        package=packaging.package_id,
        declared_license=packaging.license,
        sidecars_to_verify=[asdict(row) for row in packaging.metadata],
        transfer="locked",
        asset_level=None,
    )


# Pin each public locator file separately. Only the two registered inventories and
# the NVIDIA library have DAT rows. The other three are comparison controls.
CONTROLS = {
    "robotiq": (1641, "a1d8848fbaa2b4d5d0f168113c4c1018068c9c316b3c71b03d412ee68e6a1f3b"),
    "trane": (680, "cb680500f720d68374db9b8f2e3d2b1c0ee049a6ff7d6c8170251df1751d64d4"),
    "vertiv": (7262, "89b16a245176a8074e89fd1554f1586bb1890c40c63f5cc6808f2dc18b326b37"),
}


def inventory(raw):
    items = [simready.parse_submission_line(line) for line in raw.decode().splitlines()]
    require(items and len({item.repo_id for item in items}) == 1, "expected one repository")
    require(len(items) == len({row.project_id for row in items}), "duplicate locator")
    names = {item.asset_name for item in items}
    return dict(
        repository=items[0].repo_id,
        submissions=len(items),
        names=len(names),
        prior_versions_lost_by_name=len(items) - len(names),
        revisions=len({item.revision for item in items}),
        asset_level=None,
    )


def index(path):
    raw = checked_bytes(path, 455099, INDEX_SHA)
    result = inventory(raw)
    lines = raw.decode().splitlines()
    require(lines[372] == simready.NVIDIA_BEARING_URL, "bearing pin drift")
    names = [line.split("/")[-2].lower() for line in lines]
    return dict(
        result,
        substrings={
            term: sum(term in name for name in names)
            for term in ("bearing", "gear", "pump", "robot", "physics")
        },
        ball_prefix=sum(name.startswith("consumable_bearing_ball_") for name in names),
    )


def inspect_inventory(source, path):
    if source in CONTROLS:
        return inventory(checked_bytes(path, *CONTROLS[source]))
    catalogs = json.loads(Path(__file__).with_name("datasets.json").read_text(encoding="utf-8"))
    row = next(item for item in catalogs if item["id"] == source)
    expected = row["index"]
    require(0 < expected["bytes"] <= 8192, "out-of-scope locator file")
    result = inventory(checked_bytes(path, expected["bytes"], expected["sha256"]))
    for field in ("submissions", "names", "revisions"):
        require(result[field] == expected[field], f"unexpected {field}")
    return result


def gazebo(path):
    raw = checked_bytes(path, 2048, GAZEBO_SHA)
    return disc(
        raw,
        provider="gazebo_models",
        package_id="gear_part",
        revision="8163eb4b5e7e21985c6591d1c0bfb56468c0093f",
        rights={"view": "allowed", "redistribute": "unknown"},
        attribution={
            "notice": "Copyright 2012 Nathan Koenig, metadata only",
            "license": "CC-BY-3.0",
        },
    )


if __name__ == "__main__":
    methods = {"index": index, "supplier": supplier, "gazebo": gazebo}
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", choices=[*methods, *CONTROLS, "DAT-0010", "DAT-0011"])
    p.add_argument("file", type=Path)
    args = p.parse_args()
    if args.source in methods:
        result = methods[args.source](args.file)
    else:
        result = inspect_inventory(args.source, args.file)
    print(json.dumps(result, indent=2, allow_nan=False))
