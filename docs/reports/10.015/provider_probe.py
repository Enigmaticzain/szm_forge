"""Probe only repository metadata and the pinned bearing packaging JSON.

Expected result in an offline sandbox: exit 2 and a locked JSON verdict.
A real manifest pass exits 0. No asset payload or snapshot is requested.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import huggingface_hub  # noqa: E402
from huggingface_hub import HfApi  # noqa: E402

from ai_service.assets.simready import (  # noqa: E402
    NVIDIA_BEARING_ASSET,
    NVIDIA_BEARING_MANIFEST_PATH,
    NVIDIA_BEARING_REVISION,
    NVIDIA_BEARING_URL,
    resolve_nvidia_bearing,
)


def failure(exc: Exception) -> dict[str, Any]:
    response = getattr(exc, "response", None)
    status = getattr(exc, "status_code", None) or getattr(response, "status_code", None)
    return {
        "status": "access_blocked" if status in {401, 403} else "unavailable",
        "error_type": type(exc).__name__,
        "http_status": status if isinstance(status, int) else None,
        "message": "Request failed; raw provider messages are not retained because they can contain credentials.",
    }


def main() -> int:
    # Hub retry logging can contain URLs; keep the evidence output sanitized.
    logging.disable(logging.CRITICAL)
    result: dict[str, Any] = {
        "provider": "huggingface",
        "repo_id": "nvidia/simready-assets",
        "revision": NVIDIA_BEARING_REVISION,
        "asset_name": NVIDIA_BEARING_ASSET,
        "manifest_path": NVIDIA_BEARING_MANIFEST_PATH,
        "manifest_url": NVIDIA_BEARING_URL,
        "huggingface_hub_version": huggingface_hub.__version__,
        "token_used": False,
        "terms_accepted": False,
        "snapshot_downloaded": False,
        "asset_load_attempted": False,
    }
    cache = Path("/tmp/szm-10.015-provider-cache")
    cache.mkdir(parents=True, exist_ok=True)
    api = HfApi(endpoint="https://huggingface.co", token=False)
    try:
        info = api.dataset_info(
            "nvidia/simready-assets",
            revision=NVIDIA_BEARING_REVISION,
            timeout=5.0,
            files_metadata=False,
            token=False,
        )
        card = getattr(info, "card_data", None) or {}
        result["repository"] = {
            "status": "metadata_received",
            "sha": getattr(info, "sha", None),
            "private": getattr(info, "private", None),
            "gated": getattr(info, "gated", None),
            "disabled": getattr(info, "disabled", None),
            "card_data_keys": sorted(card.keys()) if isinstance(card, dict) else [],
            "card_license": card.get("license") if isinstance(card, dict) else None,
            "library_name": getattr(info, "library_name", None),
        }
    except Exception as exc:
        result["repository"] = failure(exc)

    try:
        result["manifest"] = resolve_nvidia_bearing(cache_dir=cache, timeout=5.0)
    except Exception as exc:
        result["manifest"] = {
            "status": "rejected",
            "manifest_url": NVIDIA_BEARING_URL,
            **failure(exc),
        }
    result["single_asset_load"] = {
        "status": "not_run",
        "reason": "Requires separate explicit payload permission and nested rights; no asset payload was requested.",
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    manifest = result["manifest"]
    return 0 if manifest.get("manifest_status") == "verified" else 2


if __name__ == "__main__":
    raise SystemExit(main())
