"""SZM Forge asset permissions — offline enforcement.

Re-exports the public API from :mod:`ai_service.assets.permissions`.
"""

from ai_service.assets.permissions import (
    ACTIONS,
    PERMISSION_VALUES,
    approval_fingerprint,
    build_notice_bundle,
    check_cached_approval,
    dependency_tree_digest,
    compute_effective_permissions,
    evaluate_bundle,
    is_valid_sha256,
    most_restrictive,
    read_packaging_manifest,
    sha256_hex,
    validate_spdx_expression,
    verify_content_hash,
)

__all__ = [
    "ACTIONS",
    "PERMISSION_VALUES",
    "approval_fingerprint",
    "build_notice_bundle",
    "check_cached_approval",
    "dependency_tree_digest",
    "compute_effective_permissions",
    "evaluate_bundle",
    "is_valid_sha256",
    "most_restrictive",
    "read_packaging_manifest",
    "sha256_hex",
    "validate_spdx_expression",
    "verify_content_hash",
]
