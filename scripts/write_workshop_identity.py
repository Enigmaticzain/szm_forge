#!/usr/bin/env python3
"""Write the clean build's UI digest into a Linux staging tree before packaging."""
import argparse
import json
from pathlib import Path
import re

if __package__:
    from .verify_workshop_identity import MANIFEST_SCHEMA, MANIFEST_RELATIVE, TREE_DIGEST_ALGORITHM, tree_digest, sha256_file
else:
    from verify_workshop_identity import MANIFEST_SCHEMA, MANIFEST_RELATIVE, TREE_DIGEST_ALGORITHM, tree_digest, sha256_file


def write_identity(build_ui, stage, sha):
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Expected the full build commit")
    info = json.loads((build_ui / "build-info.json").read_text(encoding="utf-8"))
    if (info.get("git_sha") != sha or info.get("dirty") is not False
            or info.get("index_html_sha256") != sha256_file(build_ui / "index.html")):
        raise ValueError("Dirty, stale or mismatched Workshop build")
    digest = tree_digest(build_ui)[0]
    if digest != tree_digest(stage / "ui")[0]:
        raise ValueError("Staged UI bytes differ from the clean build")
    path = stage / MANIFEST_RELATIVE
    path.parent.mkdir(exist_ok=True)
    manifest = dict(schema=MANIFEST_SCHEMA, candidate_sha=sha, build_id=sha,
                    served_ui=dict(path="ui", algorithm=TREE_DIGEST_ALGORITHM, digest=digest))
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_ui", type=Path)
    parser.add_argument("stage", type=Path)
    parser.add_argument("sha")
    args = parser.parse_args()
    print(write_identity(args.build_ui, args.stage, args.sha))
