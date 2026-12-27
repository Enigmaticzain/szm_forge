"""Deterministic provenance and selective-validity helpers for CAD results.

The document store owns persistence. This module only defines the contract for
fingerprinting its authored inputs, capturing an in-flight request and
verifying a result when it is published or displayed. Its migration helper is
additive: it preserves every historical value while refusing to trust results
that predate verifiable fingerprints and request provenance.
"""
from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from copy import deepcopy
from dataclasses import dataclass, replace
import hashlib
import json
import math
import sys
import threading
import uuid
from typing import Any, Optional

from .bom_validation import validate_bom
from . import measurement_validation as checks


SUPPORTED_DOCUMENT_SCHEMA_VERSION = 3
RESULT_VALIDITY_VERSION = 1
FINGERPRINT_ALGORITHM = "sha256-canonical-json-v1"
INPUT_DOMAINS = frozenset({"geometry", "material", "pose"})

# Geometry includes assembly membership/count. A rigid occurrence transform is
# tracked separately so it can invalidate bounds/contact without invalidating
# volume, mass or BOM quantities.
RESULT_DEPENDENCIES: dict[str, tuple[str, ...]] = {
    "volume": ("geometry",),
    "mass": ("geometry", "material"),
    "bom": ("geometry", "material"),
    "bounds": ("geometry", "pose"),
    "envelope": ("geometry", "pose"),
    "contact": ("geometry", "pose"),
    "assembly_report": ("geometry", "material", "pose"),
}

_MATERIAL_KEYS = frozenset({
    "material",
    "material_id",
    "material_snapshot",
    "material_properties",
    "materials",
    "density",
    "density_kg_m3",
})
_DOCUMENT_POSE_KEYS = (
    "pose",
    "placement",
    "placements",
    "transform",
    "transform_matrix",
    "translation",
    "rotation",
    "orientation",
    "position",
)
_ITEM_POSE_KEYS = frozenset({
    *_DOCUMENT_POSE_KEYS,
    "x",
    "y",
    "z",
    "rx",
    "ry",
    "rz",
})
_TRANSLATE_KEYS = frozenset({"x", "y", "z"})
_PATTERN_LAYOUT_KEYS = frozenset({
    "mode",
    "radius",
    "start_deg",
    "dx",
    "dy",
    "dz",
    "offset",
    "translation",
    "rotation",
    "transform",
})
_TRANSFORM_COMPONENTS = ("x", "y", "z", "rx", "ry", "rz")


class ResultValidityError(ValueError):
    """The input or result does not satisfy the validity contract."""


class UnsupportedDocumentSchema(ResultValidityError):
    """The result helper will not interpret an unknown future document schema."""


class UnsupportedValidityVersion(ResultValidityError):
    """The result helper will not rewrite unknown future validity metadata."""


class StaleResultError(ResultValidityError):
    """A completion no longer belongs to the active document inputs/request."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True)
class ResultRequest:
    """Immutable capture of the exact inputs used by one computation."""

    document_id: str
    kind: str
    request_id: str
    source_revision: int
    dependencies: tuple[str, ...]
    fingerprints: tuple[tuple[str, str], ...]
    session_id: Optional[str] = None
    validity_version: int = RESULT_VALIDITY_VERSION

    def to_record(self) -> dict[str, Any]:
        """Return the JSON-safe, immutable request provenance."""
        return {
            "validity_version": self.validity_version,
            "document_id": self.document_id,
            "kind": self.kind,
            "request_id": self.request_id,
            "source_revision": self.source_revision,
            "dependencies": list(self.dependencies),
            "fingerprint_algorithm": FINGERPRINT_ALGORITHM,
            "fingerprints": dict(self.fingerprints),
        }


def _document_schema_version(document: Mapping[str, Any]) -> int:
    raw = document.get("schema_version", 0)
    if type(raw) is not int or raw < 0:
        raise ResultValidityError("document schema_version must be a non-negative integer")
    if raw > SUPPORTED_DOCUMENT_SCHEMA_VERSION:
        raise UnsupportedDocumentSchema(
            f"document schema {raw} is newer than supported schema "
            f"{SUPPORTED_DOCUMENT_SCHEMA_VERSION}"
        )
    raw_version = document.get("result_validity_version", 0)
    if type(raw_version) is not int or raw_version < 0:
        raise ResultValidityError("result_validity_version must be a non-negative integer")
    if raw_version > RESULT_VALIDITY_VERSION:
        raise UnsupportedValidityVersion(
            f"result validity version {raw_version} is newer than supported version "
            f"{RESULT_VALIDITY_VERSION}"
        )
    return raw


def _plain_json(value: Any, path: str = "$") -> Any:
    """Validate and copy JSON-shaped input without accepting NaN or objects."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ResultValidityError(f"non-finite number at {path}")
        return value
    if isinstance(value, Mapping):
        result: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise ResultValidityError(f"non-string object key at {path}")
            result[key] = _plain_json(item, f"{path}.{key}")
        return result
    if isinstance(value, (list, tuple)):
        return [_plain_json(item, f"{path}[{index}]") for index, item in enumerate(value)]
    raise ResultValidityError(f"non-JSON value at {path}: {type(value).__name__}")


def _canonical_bytes(value: Any) -> bytes:
    normalized = _plain_json(value)
    try:
        encoded = json.dumps(
            normalized,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:  # defensive; _plain_json checks first
        raise ResultValidityError(f"cannot canonicalize result inputs: {exc}") from exc
    return encoded.encode("utf-8")


def _geometry_assembly_item(value: Any) -> Any:
    if not isinstance(value, Mapping):
        return _geometry_projection(value, root=True)
    projected: dict[str, Any] = {}
    for key, item in value.items():
        if key in _MATERIAL_KEYS or key in _ITEM_POSE_KEYS:
            continue
        if key == "spec":
            # An item definition's own root translate moves the occurrence but
            # does not change its mass. A translate nested in a Boolean remains
            # part of the geometry projection and therefore remains mass-aware.
            projected[key] = _geometry_projection(item, root=True)
        elif key == "pattern":
            projected[key] = _geometry_projection(item, context="assembly_pattern")
        else:
            projected[key] = _geometry_projection(item, root=False)
    return projected


_REVISED_GENERATORS = ("gear", "gear_pair")


def requires_generator_evidence(value: Any) -> bool:
    """Only affected old measurement summaries need a new geometry fingerprint."""
    if isinstance(value, Mapping):
        return (value.get("kind") in _REVISED_GENERATORS
                or any(requires_generator_evidence(item) for item in value.values()))
    return isinstance(value, (list, tuple)) and any(map(requires_generator_evidence, value))


def _geometry_projection(value: Any, *, root: bool = False, context: Optional[str] = None) -> Any:
    if isinstance(value, Mapping):
        kind = value.get("kind")
        if root and kind == "translate":
            return _geometry_projection(value.get("spec"), root=True)
        projected: dict[str, Any] = {}
        for key, item in value.items():
            if key in _MATERIAL_KEYS:
                continue
            if context == "assembly_pattern" and key in _PATTERN_LAYOUT_KEYS:
                # Count is intentionally retained: it changes quantity/mass.
                continue
            if root and kind == "assembly" and key == "items" and isinstance(item, list):
                projected[key] = [_geometry_assembly_item(row) for row in item]
                continue
            projected[key] = _geometry_projection(item, root=False, context=key)
        if kind in _REVISED_GENERATORS:
            # Persisted parameters alone cannot identify the revised tooth generator.
            return ["involute-radial-root-v2", projected]
        return projected
    if isinstance(value, (list, tuple)):
        return [_geometry_projection(item, root=False) for item in value]
    return value


def _material_projection(value: Any) -> Any:
    if isinstance(value, Mapping):
        selected = {key: _plain_json(value[key]) for key in _MATERIAL_KEYS if key in value}
        nested: dict[str, Any] = {}
        for key, item in value.items():
            if key in _MATERIAL_KEYS:
                continue
            child = _material_projection(item)
            if child is not None:
                nested[key] = child
        if nested:
            selected["children"] = nested
        return selected or None
    if isinstance(value, (list, tuple)):
        projected = [_material_projection(item) for item in value]
        return projected if any(item is not None for item in projected) else None
    return None


def _pose_spec_projection(value: Any, *, root: bool = False) -> Any:
    if not isinstance(value, Mapping):
        return None
    kind = value.get("kind")
    if kind == "assembly":
        rows: list[Any] = []
        for item in value.get("items", []):
            if not isinstance(item, Mapping):
                rows.append(None)
                continue
            placement = {key: item.get(key, 0) for key in _TRANSFORM_COMPONENTS}
            for key in _DOCUMENT_POSE_KEYS:
                if key in item:
                    placement[key] = item[key]
            row: dict[str, Any] = {"placement": placement}
            if "pattern" in item:
                row["pattern"] = item["pattern"]
            child_pose = _pose_spec_projection(item.get("spec"), root=True)
            if child_pose is not None:
                row["spec_pose"] = child_pose
            rows.append(row)
        return {"kind": "assembly", "items": rows}
    if root and kind == "translate":
        return {
            "kind": "translate",
            "translation": {key: value.get(key, 0) for key in _TRANSLATE_KEYS},
            "child": _pose_spec_projection(value.get("spec"), root=True),
        }
    return None


def _domain_payload(document: Mapping[str, Any], domain: str) -> dict[str, Any]:
    spec = document.get("spec")
    if not isinstance(spec, Mapping):
        raise ResultValidityError("document spec must be a JSON object")
    if domain == "geometry":
        return {
            # v0–v2 service documents were authored in mm; schema 3 persists
            # this default explicitly. Unknown explicit units remain distinct.
            "unit": document.get("unit", document.get("model_unit", "mm")),
            "coordinate_frame": document.get("coordinate_frame", "definition-local"),
            "spec": _geometry_projection(spec, root=True),
        }
    if domain == "material":
        document_material = {
            key: _plain_json(document[key])
            for key in _MATERIAL_KEYS
            if key in document
        }
        return {
            "document": document_material,
            "spec": _material_projection(spec),
        }
    if domain == "pose":
        document_pose = {
            key: _plain_json(document[key])
            for key in _DOCUMENT_POSE_KEYS
            if key in document
        }
        return {
            "document": document_pose,
            "spec": _pose_spec_projection(spec, root=True),
        }
    raise ResultValidityError(f"unknown input domain {domain!r}")


def _normalize_domains(domains: Sequence[str]) -> tuple[str, ...]:
    if isinstance(domains, (str, bytes)):
        raise ResultValidityError("dependencies must be a sequence of input domains")
    normalized: set[str] = set()
    aliases = {"placement": "pose", "membership": "geometry"}
    for domain in domains:
        if not isinstance(domain, str):
            raise ResultValidityError("dependency names must be strings")
        canonical = aliases.get(domain, domain)
        if canonical not in INPUT_DOMAINS:
            raise ResultValidityError(f"unknown input dependency {domain!r}")
        normalized.add(canonical)
    if not normalized:
        raise ResultValidityError("derived results must declare at least one input dependency")
    return tuple(sorted(normalized))


def fingerprints_for(
    document: Mapping[str, Any], dependencies: Sequence[str] = INPUT_DOMAINS,
) -> dict[str, str]:
    """Fingerprint only the requested geometry/material/pose domains."""
    if not isinstance(document, Mapping):
        raise ResultValidityError("document must be a mapping")
    _document_schema_version(document)
    normalized = _normalize_domains(dependencies)
    fingerprints: dict[str, str] = {}
    for domain in normalized:
        payload = _domain_payload(document, domain)
        digest = hashlib.sha256(
            FINGERPRINT_ALGORITHM.encode("ascii")
            + b"\0"
            + domain.encode("ascii")
            + b"\0"
            + _canonical_bytes(payload)
        ).hexdigest()
        fingerprints[domain] = digest
    return fingerprints


def document_fingerprints(document: Mapping[str, Any]) -> dict[str, str]:
    """Return stable fingerprints for all source domains."""
    return fingerprints_for(document, tuple(sorted(INPUT_DOMAINS)))


def _dependencies_for_kind(kind: str, dependencies: Optional[Sequence[str]]) -> tuple[str, ...]:
    if not isinstance(kind, str) or not kind.strip() or len(kind) > 80:
        raise ResultValidityError("result kind must be a non-empty string of at most 80 characters")
    kind = kind.strip()
    required = RESULT_DEPENDENCIES.get(kind)
    if required is None:
        if dependencies is None:
            raise ResultValidityError(f"result kind {kind!r} needs explicit dependencies")
        return _normalize_domains(dependencies)
    canonical = tuple(sorted(required))
    if dependencies is not None and _normalize_domains(dependencies) != canonical:
        raise ResultValidityError(
            f"result kind {kind!r} depends on {', '.join(canonical)}; "
            "caller-supplied dependencies do not match"
        )
    return canonical


def document_revision(document: Mapping[str, Any]) -> int:
    revision = document.get("revision")
    if type(revision) is not int or revision < 1:
        raise ResultValidityError("document revision must be a positive integer")
    return revision


def _request_id(value: Optional[str]) -> str:
    if value is None:
        return uuid.uuid4().hex
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        raise ResultValidityError("request_id must be a non-empty string of at most 200 characters")
    return value.strip()


def capture_result_request(
    document: Mapping[str, Any],
    kind: str,
    *,
    request_id: Optional[str] = None,
    dependencies: Optional[Sequence[str]] = None,
) -> ResultRequest:
    """Capture source revision and dependency fingerprints before computation."""
    if not isinstance(document, Mapping):
        raise ResultValidityError("document must be a mapping")
    _document_schema_version(document)
    document_id = document.get("id")
    if not isinstance(document_id, str) or not document_id.strip():
        raise ResultValidityError("document id must be a non-empty string")
    revision = document_revision(document)
    resolved_dependencies = _dependencies_for_kind(kind, dependencies)
    fingerprints = fingerprints_for(document, resolved_dependencies)
    return ResultRequest(
        document_id=document_id,
        kind=kind.strip(),
        request_id=_request_id(request_id),
        source_revision=revision,
        dependencies=resolved_dependencies,
        fingerprints=tuple(sorted(fingerprints.items())),
    )


def _request_stale_reason(
    document: Mapping[str, Any],
    request: ResultRequest,
    *,
    active_request_id: Optional[str],
    active_session_id: Optional[str],
) -> Optional[str]:
    if (
        not isinstance(request, ResultRequest)
        or type(request.validity_version) is not int
        or request.validity_version != RESULT_VALIDITY_VERSION
    ):
        return "unsupported_request_version"
    try:
        _document_schema_version(document)
    except ResultValidityError:
        return "unsupported_document_schema"
    if request.session_id is not None and request.session_id != active_session_id:
        return "request_session_closed"
    if active_request_id is None:
        return "request_not_active"
    if active_request_id != request.request_id:
        return "request_superseded"
    if document.get("id") != request.document_id:
        return "document_changed"
    current_revision = document.get("revision")
    if type(current_revision) is not int or current_revision != request.source_revision:
        return "source_revision_changed"
    try:
        current = fingerprints_for(document, request.dependencies)
    except ResultValidityError:
        return "invalid_current_inputs"
    if current != dict(request.fingerprints):
        return "input_fingerprint_changed"
    return None


def _number(value: Any) -> bool:
    return type(value) in (float, int) and -sys.float_info.max <= value <= sys.float_info.max


def _positive(value: Any) -> bool:
    return _number(value) and value > 0


def _checked_value(kind: str, value: Any, document: Mapping[str, Any]) -> Any:
    """Check built-in CAD measurements on both publication and historical reads."""
    value = _plain_json(value, "$.value")
    if kind not in RESULT_DEPENDENCIES:
        return value  # Other solvers own their payload contracts.
    if not isinstance(value, dict):
        raise ResultValidityError(f"{kind} requires a result object")
    if "result_id" in value and (
        not isinstance(value["result_id"], str) or not value["result_id"].strip()
    ):
        raise ResultValidityError("result_id must be a non-empty string")

    if kind in ("volume", "mass"):
        field, unit = ("volume_mm3", "mm^3") if kind == "volume" else ("mass_kg", "kg")
        # Earlier records encode the unit solely in the field name.
        if not _positive(value.get(field)) or value.get("units", unit) != unit:
            raise ResultValidityError(f"{field} must be positive and expressed in {unit}")
    elif kind in ("bounds", "envelope"):
        lo, hi = value.get("min_mm"), value.get("max_mm")
        if (value.get("units", "mm") != "mm"
                or not all(isinstance(v, list) and len(v) == 3 and all(map(_number, v)) for v in (lo, hi))
                or any(a > b for a, b in zip(lo, hi))):
            raise ResultValidityError("bounds require ordered min/max XYZ coordinates in mm")
    try:
        if kind == "bom":
            validate_bom(value, document)
        elif kind == "assembly_report":
            checks.assembly(value, document)
        elif kind == "contact":
            checks.contact(value, document)
        elif kind in ("bounds", "envelope"):
            checks.bounds(value)
        else:
            checks.check_scalar(kind, value, document)
    except (KeyError, ValueError, TypeError, OverflowError, IndexError) as exc:
        raise ResultValidityError(f"invalid {kind}: {exc}") from exc
    return value


def _value_digest(kind: str, value: Any) -> str:
    return hashlib.sha256(_canonical_bytes([kind, value])).hexdigest()


def result_record_from_request(
    document: Mapping[str, Any],
    request: ResultRequest,
    value: Any,
    *,
    active_request_id: Optional[str],
    active_session_id: Optional[str] = None,
) -> dict[str, Any]:
    """Build a result record only when the captured request is still active."""
    reason = _request_stale_reason(
        document,
        request,
        active_request_id=active_request_id,
        active_session_id=active_session_id,
    )
    if reason is not None:
        raise StaleResultError(reason)
    normalized_value = _checked_value(request.kind, value, document)
    record = {
        "id": request.request_id,
        "document_id": request.document_id,
        "kind": request.kind,
        "value": normalized_value,
        "validity_version": RESULT_VALIDITY_VERSION,
        "source_revision": request.source_revision,
        "request_id": request.request_id,
        "dependencies": list(request.dependencies),
        "fingerprint_algorithm": FINGERPRINT_ALGORITHM,
        "fingerprints": dict(request.fingerprints),
        "validity": {"state": "current"},
        "value_sha256": _value_digest(request.kind, normalized_value),
    }
    # A damaged payload can lose its label. Keep the original grouping key
    # so a successful recomputation of that label can supersede it.
    if isinstance(normalized_value, dict) and "result_id" in normalized_value:
        record["result_id"] = normalized_value["result_id"]
    return record


def result_stale_reason(document: Mapping[str, Any], result: Mapping[str, Any]) -> Optional[str]:
    """Return why a persisted result is stale, or ``None`` if it is verified."""
    if not isinstance(document, Mapping) or not isinstance(result, Mapping):
        return "invalid_result_record"
    try:
        _document_schema_version(document)
        current_revision = document_revision(document)
    except ResultValidityError:
        return "unsupported_document_schema_or_revision"
    if (
        type(result.get("validity_version")) is not int
        or result.get("validity_version") != RESULT_VALIDITY_VERSION
    ):
        return "missing_validity_version"
    if result.get("fingerprint_algorithm") != FINGERPRINT_ALGORITHM:
        return "unknown_fingerprint_algorithm"
    document_id = document.get("id")
    if not isinstance(document_id, str) or result.get("document_id") != document_id:
        return "document_id_mismatch"
    request_id = result.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip() or result.get("id") != request_id:
        return "missing_or_mismatched_request_id"
    source_revision = result.get("source_revision")
    if type(source_revision) is not int or source_revision < 1 or source_revision > current_revision:
        return "invalid_source_revision"
    validity = result.get("validity")
    if not isinstance(validity, Mapping) or validity.get("state") != "current":
        return "result_not_current"
    kind = result.get("kind")
    if not isinstance(kind, str) or not kind.strip() or kind != kind.strip():
        return "missing_result_kind"
    if "value" not in result:
        return "missing_result_value"
    dependencies = result.get("dependencies")
    if not isinstance(dependencies, list):
        return "missing_dependencies"
    try:
        normalized_dependencies = _normalize_domains(dependencies)
        expected_dependencies = _dependencies_for_kind(kind, None)
    except ResultValidityError:
        # A custom result kind must still declare a valid non-empty dependency
        # list; the built-in kinds must match their fixed contract exactly.
        try:
            normalized_dependencies = _normalize_domains(dependencies)
        except ResultValidityError:
            return "invalid_dependencies"
        expected_dependencies = normalized_dependencies
    if normalized_dependencies != expected_dependencies:
        return "dependency_contract_mismatch"
    fingerprints = result.get("fingerprints")
    if not isinstance(fingerprints, Mapping) or set(fingerprints) != set(normalized_dependencies):
        return "missing_or_incomplete_fingerprints"
    if any(not isinstance(value, str) or len(value) != 64 for value in fingerprints.values()):
        return "invalid_fingerprint"
    try:
        current = fingerprints_for(document, normalized_dependencies)
    except ResultValidityError:
        return "invalid_current_inputs"
    for domain in normalized_dependencies:
        if fingerprints.get(domain) != current.get(domain):
            return f"input_fingerprint_changed:{domain}"
    try:
        value = _checked_value(kind, result["value"], document)
        if "value_sha256" in result and result["value_sha256"] != _value_digest(kind, value):
            return "invalid_result_value"
        if "result_id" in result and (
            not isinstance(value, dict) or result["result_id"] != value.get("result_id")
        ):
            return "invalid_result_value"
    except ResultValidityError:
        return "invalid_result_value"
    return None


def result_is_current(document: Mapping[str, Any], result: Mapping[str, Any]) -> bool:
    """A historical/current-looking flag is insufficient without provenance."""
    return result_stale_reason(document, result) is None


def _is_result_record(value: Mapping[str, Any]) -> bool:
    if isinstance(value.get("state"), str) or (
        isinstance(value.get("validity"), Mapping) and "state" in value["validity"]
    ):
        return True
    if any(key in value for key in (
        "validity_version",
        "request_id",
        "fingerprint_algorithm",
        "fingerprints",
        "summary",
        "authority",
        "measured_at",
    )):
        return True
    if "source_revision" in value and "state" in value:
        return True
    return "kind" in value and any(key in value for key in ("value", "dependencies", "input_revisions"))


def _mark_historical_record_stale(document: Mapping[str, Any], record: MutableMapping[str, Any]) -> None:
    version = record.get("validity_version", 0)
    if type(version) is int and version > RESULT_VALIDITY_VERSION:
        raise UnsupportedValidityVersion(f"unknown result record validity version {version}")
    if version == RESULT_VALIDITY_VERSION:
        validity = record.get("validity")
        if isinstance(validity, Mapping) and validity.get("state") == "stale" and validity.get("reason"):
            return
        reason = result_stale_reason(document, record)
        if reason is None:
            return
        record["validity"] = {"state": "stale", "reason": reason}
        return

    legacy_state = record.get("state")
    if legacy_state == "stale" and record.get("stale_reason"):
        return
    # A not-generated/not-measured/invalidation marker is not an old result.
    # Preserve it exactly; only current-looking state is eligible for stale
    # conversion. Per-result records without an envelope still get a stale tag.
    if legacy_state is not None and legacy_state != "current":
        return
    reason = result_stale_reason(document, record) or "unverified_historical_result"
    if legacy_state == "current":
        record.setdefault("legacy_state", legacy_state)
        record["state"] = "stale"
        record["stale_reason"] = reason
    else:
        record["validity"] = {"state": "stale", "reason": reason}


def migrate_result_validity(document: Mapping[str, Any]) -> dict[str, Any]:
    """Return an idempotently migrated copy, leaving unverified results stale.

    This is deliberately not a document-schema migration. The owning
    ``DocumentStore`` continues to migrate v0/v1/v2 documents to its current
    schema. The helper only adds the result-validity marker and marks legacy
    results stale without deleting their measurements or input-revision data.
    """
    if not isinstance(document, Mapping):
        raise ResultValidityError("document must be a mapping")
    _document_schema_version(document)


    migrated = deepcopy(dict(document))
    for container_key in ("derived_results", "derived_result_records"):
        results = migrated.get(container_key)
        records: list[MutableMapping[str, Any]] = []
        if isinstance(results, MutableMapping):
            if container_key == "derived_results" and _is_result_record(results):
                records.append(results)
            else:
                records.extend(
                    value for value in results.values()
                    if isinstance(value, MutableMapping)
                )
                if not records and results:
                    # A flat legacy summary has no typed record envelope; preserve
                    # its fields but add an explicit stale validity marker.
                    records.append(results)
        elif isinstance(results, list):
            records.extend(value for value in results if isinstance(value, MutableMapping))

        for record in records:
            _mark_historical_record_stale(migrated, record)
    migrated["result_validity_version"] = RESULT_VALIDITY_VERSION
    return migrated


class ResultRequestRegistry:
    """Ephemeral request registry; a new instance rejects pre-reopen results.

    The current CAD result routes run synchronously. The registry is local to a
    ``DocumentStore`` instance, and deliberately starts empty after reopen or
    service restart. An asynchronous multi-process job queue must share this
    token state transactionally instead of weakening the checks here.
    """

    def __init__(self) -> None:
        self._session_id = uuid.uuid4().hex
        self._active: dict[tuple[str, str], ResultRequest] = {}
        self._issued: set[tuple[str, str, str]] = set()
        self._lock = threading.RLock()

    def begin(
        self,
        document: Mapping[str, Any],
        kind: str,
        *,
        request_id: Optional[str] = None,
        dependencies: Optional[Sequence[str]] = None,
    ) -> ResultRequest:
        request = capture_result_request(
            document,
            kind,
            request_id=request_id,
            dependencies=dependencies,
        )
        key = (request.document_id, request.kind)
        issued_key = (*key, request.request_id)
        with self._lock:
            if issued_key in self._issued:
                raise ResultValidityError("request_id must be unique within a service session")
            self._issued.add(issued_key)
            request = replace(request, session_id=self._session_id)
            self._active[key] = request
        return request

    def publish(
        self,
        document: Mapping[str, Any],
        request: ResultRequest,
        value: Any,
    ) -> dict[str, Any]:
        key = (request.document_id, request.kind)
        with self._lock:
            active = self._active.get(key)
            active_id = active.request_id if active is not None else None
            try:
                result = result_record_from_request(
                    document,
                    request,
                    value,
                    active_request_id=active_id,
                    active_session_id=self._session_id,
                )
            except StaleResultError:
                if active == request:
                    self._active.pop(key, None)
                raise
            if active != request:
                raise StaleResultError("request_superseded")
            self._active.pop(key, None)
            return result

    def cancel(
        self,
        document_id: str,
        kind: str,
        request_id: Optional[str] = None,
    ) -> bool:
        key = (document_id, kind)
        with self._lock:
            active = self._active.get(key)
            if active is None or (request_id is not None and active.request_id != request_id):
                return False
            self._active.pop(key, None)
            return True

    def invalidate_document(self, document_id: str) -> int:
        """Reject every pending completion after any committed source edit."""
        with self._lock:
            keys = [key for key in self._active if key[0] == document_id]
            for key in keys:
                self._active.pop(key, None)
            return len(keys)

    def active_request_id(self, document_id: str, kind: str) -> Optional[str]:
        with self._lock:
            request = self._active.get((document_id, kind))
            return request.request_id if request is not None else None

    @property
    def session_id(self) -> str:
        return self._session_id
