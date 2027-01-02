"""Read a local SimReady index or packaging JSON without fetching referenced files."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from ai_service.assets import simready

# Evidence milestones are cumulative. A submission URL alone earns no asset level.
LEVELS = ("viewed", "geometry", "dimensions", "properties", "model_test", "independent_replay")


def maturity(evidence):
    reached = None
    for n, field in enumerate(LEVELS):
        if not isinstance(evidence.get(field), str) or not evidence[field].strip():
            break
        reached = f"V{n}"
    return reached


def inspect_index(lines):
    revisions, prefixes, seen = Counter(), Counter(), set()
    for i, raw in enumerate(lines):
        if i >= 10000 or len(raw) > 2048:
            raise ValueError("index outside inspection budget")
        item = simready.parse_submission_line(raw.strip())
        if item.project_id in seen:
            raise ValueError("duplicate pinned submission")
        seen.add(item.project_id)
        revisions[item.revision] += 1
        prefixes[item.asset_name.split("_")[0]] += 1
    if not seen:
        raise ValueError("empty index")
    return dict(submissions=len(seen), revisions=revisions, name_prefixes=dict(prefixes.most_common(15)),
                asset_level=None, payload_bytes=None, redistribution="unresolved")


def inspect_package(raw):
    data = simready.parse_packaging_manifest(raw)
    return dict(package=data.package_id, declared_license=data.license, metadata=len(data.metadata),
                bytes=len(raw), sha256=sha256(raw).hexdigest(), asset_level=None,
                redistribution="unresolved", payload_bytes=None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["index", "package"])
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    if not args.file.is_file() or args.file.stat().st_size > 2_000_000:
        parser.error("expected a local metadata file up to 2 MB")
    with args.file.open("rb") as stream:
        raw = stream.read(2_000_001)
    if len(raw) > 2_000_000:
        parser.error("oversized metadata")
    result = inspect_index(raw.decode().splitlines()) if args.mode == "index" else inspect_package(raw)
    print(json.dumps(result, indent=2))
