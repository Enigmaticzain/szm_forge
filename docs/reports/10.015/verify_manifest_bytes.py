"""Verify a reviewer-supplied pinned manifest without network or payload access.

Usage:
    python3 -B docs/reports/10.015/verify_manifest_bytes.py /path/to/manifest.json

The expected size and Git blob OID come from the public Hub tree listing. The
raw manifest is deliberately not committed to this repository.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ai_service.assets.simready import (  # noqa: E402
    NVIDIA_BEARING_URL,
    parse_packaging_manifest,
    parse_submission_line,
)

EXPECTED_SIZE = 572
EXPECTED_GIT_BLOB_OID = "6a28d1cd94c1ed018b0f135a63188473c63cbb86"
EXPECTED_SHA256 = "6aed0e20835b00224abee149ed629ed1ff318e72a51416d8a5f4addb3cc72e09"
EXPECTED_PACKAGE_ID = "simready.hf.nvidia.simready-assets.consumable_bearing_ball_a01.2026.10.08_234656699329"
EXPECTED_LICENSE = "CC-BY-4.0"
EXPECTED_BOM_SHA256 = "29c82843fe6215b32d5d383945bdc13f886d2253ae35c91b1fade83533feb444"
METADATA_URL = (
    "https://huggingface.co/api/datasets/nvidia/simready-assets/tree/"
    "653d91e182011f357cf1644013cc94ddf194d349/consumable_bearing_ball_a01"
)


def git_blob_oid(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="reviewer-supplied raw packaging JSON")
    args = parser.parse_args()
    raw = args.manifest.read_bytes()
    identity = {
        "size": len(raw),
        "git_blob_oid": git_blob_oid(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }
    expected = {
        "size": EXPECTED_SIZE,
        "git_blob_oid": EXPECTED_GIT_BLOB_OID,
        "sha256": EXPECTED_SHA256,
    }
    if identity != expected:
        print(json.dumps({"status": "rejected", "expected": expected, "actual": identity}, indent=2, sort_keys=True))
        return 2

    submission = parse_submission_line(NVIDIA_BEARING_URL)
    manifest = parse_packaging_manifest(raw)
    if manifest.package_id != EXPECTED_PACKAGE_ID or manifest.license != EXPECTED_LICENSE:
        raise ValueError("manifest identity fields do not match the pinned bearing")
    if len(manifest.metadata) != 1 or manifest.metadata[0].sha256 != EXPECTED_BOM_SHA256:
        raise ValueError("manifest BOM reference does not match the pinned bearing")

    result = {
        "status": "verified_web_manifest",
        "evidence_type": "read-only raw web representation; not an hf_hub_download pass",
        "manifest_url": submission.url,
        "metadata_url": METADATA_URL,
        "identity": identity,
        "package_id": manifest.package_id,
        "license_declared": manifest.license,
        "format_version": manifest.format_version,
        "metadata_references": [
            {"path": entry.path, "sha256": entry.sha256, "status": "not_downloaded"} for entry in manifest.metadata
        ],
        "content_hash": manifest.content_hash,
        "package_hash": manifest.package_hash,
        "rights": {
            "view": "unknown",
            "redistribute": "unknown",
            "reason": "Declared license is preserved; nested terms and per-use permission were not inspected.",
        },
        "raw_manifest_committed": False,
        "bom_downloaded": False,
        "asset_payload_downloaded": False,
        "single_asset_load": "not_run",
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
