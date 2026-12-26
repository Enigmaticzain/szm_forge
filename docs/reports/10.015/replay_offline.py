"""Replay the owned SimReady package through the public adapter hook.

Run from the product root with the system Python (no third-party packages):
    python3 -B docs/reports/10.015/replay_offline.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ai_service.assets.simready import (  # noqa: E402
    PACKAGING_FILENAME,
    Submission,
    authorize,
    replay_local_package,
)

FIXTURE = ROOT / "tests" / "fixtures" / "simready_manifest"
PACKAGE = FIXTURE / "owned_bearing"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    policy = json.loads((FIXTURE / "policy.json").read_text(encoding="utf-8"))
    result = replay_local_package(
        PACKAGE,
        Submission(**policy["submission"]),
        package_rights=policy["package_rights"],
        dependency_rights=policy["dependency_rights"],
        source_frame=policy["source_frame"],
        occurrences=policy["occurrences"],
        attribution=policy["attribution"],
    )
    assert result["status"] == "resolved", result["diagnostics"]
    assert result["manifest_sha256"] == digest(PACKAGE / PACKAGING_FILENAME)
    assert result["sha256"] == digest(PACKAGE / result["path"])
    assert result["occurrences"][0]["translation_m"] == [0.1, 0.0, 0.0]
    assert result["eligible"]["preview"] is False
    authorize(result, "redistribute")
    try:
        authorize(result, "preview")
    except PermissionError:
        pass
    else:
        raise AssertionError("manifest verification must not invent preview capability")
    print(
        json.dumps(
            {
                "status": result["status"],
                "package_id": result["package_id"],
                "project_id": result["project_id"],
                "manifest_url": result["manifest_url"],
                "manifest_sha256": result["manifest_sha256"],
                "root_path": result["path"],
                "root_sha256": result["sha256"],
                "dependencies_verified": sum(item["status"] == "verified" for item in result["dependencies"]),
                "translation_m": result["occurrences"][0]["translation_m"],
                "eligible": result["eligible"],
                "diagnostic_codes": [item["code"] for item in result["diagnostics"]],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
