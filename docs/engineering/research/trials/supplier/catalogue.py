"""Join two approved NVIDIA index files locally. No requests, layer loads or writes."""

import argparse
from collections import Counter
import json
from pathlib import Path

from ai_service.assets import simready
from ..assets.provider import INDEX_SHA, checked_bytes, inventory
from .run import require

CATEGORY_SHA = "1bbd791e9f0e5d0bf1261d405b6634e5b4e9bf4f7f208eaa57ad19da6c180208"


def leaves(node):
    if isinstance(node, str):
        yield node
        return
    if isinstance(node, dict):
        for child in node.values():
            yield from leaves(child)
        return
    if isinstance(node, list):
        for child in node:
            yield from leaves(child)
        return
    raise ValueError("unexpected category node")


def audit(submissions, categories):
    raw = checked_bytes(submissions, 455099, INDEX_SHA)
    overview = inventory(raw)
    require(overview["repository"] == "nvidia/simready-assets", "unexpected submission namespace")
    names = {simready.parse_submission_line(line).asset_name for line in raw.decode().splitlines()}
    tree = json.loads(checked_bytes(categories, 191404, CATEGORY_SHA))
    prefix = overview["repository"] + "/"
    counts = Counter()
    mapped = set()
    excluded = []
    for group in tree:
        for category, branch in group.items():
            for text in leaves(branch):
                if not text.startswith(prefix):
                    excluded.append(text)
                    continue
                name = text[len(prefix) :]
                require(name in names and name not in mapped, "unknown or repeated assignment")
                mapped.add(name)
                counts[category] += 1
    require(sorted(excluded) == ["*", "nvidia/simready-dsx/GB300"], "unexpected scope")
    require(len(names) == 2746 and len(mapped) == 2743, "category count drift")
    return dict(
        overview,
        categories=counts,
        no_explicit_category=sorted(names - mapped),
        excluded=sorted(excluded),
        supplier_package_verified=False,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submissions", type=Path)
    parser.add_argument("categories", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.submissions, args.categories), indent=2, allow_nan=False))
