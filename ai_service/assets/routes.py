"""Service routes for the local asset catalogue: query, inspect and stage.

11.002 registers three operations through the existing FastAPI service entry
point (``ai_service.main``):

* ``GET  /api/assets/providers`` — registered providers and their availability;
* ``POST /api/assets/query``     — one local catalogue query (SQLite FTS5);
* ``POST /api/assets/inspect``   — import preview: source revision, required
                                   bytes, availability, missing dependencies and
                                   restrictions;
* ``POST /api/assets/stage``     — immutable import receipt after hashing and
                                   deduplicating every required byte;
* ``GET  /api/assets/receipts``  — persisted receipts (reopenable);
* ``GET  /api/assets/store``     — blob/receipt counters for the local store;
* ``POST /api/assets/transfer-preview`` — receipt-authoritative bundled versus
                                   referenced project metadata (never payload bytes).

Registration (the shared ``ai_service/main.py`` is outside this assignment's
scope; the exact patch lives in ``docs/reports/11.002/registration.patch``)::

    from assets.routes import register_asset_routes
    register_asset_routes(app)

Path inputs are confined to the project root, the system temp directory and any
``SZM_ASSET_PATHS`` entries — a traversal target is refused before it reaches a
provider.

Replay (from the product root, project environment)::

    python3 -B -m pytest -q tests/test_asset_registry.py
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError

from ai_service.assets.registry import AssetRegistry, default_registry, validate_exchange
from ai_service.assets.qualification import audit_package
from ai_service.assets.transfer import preview_assets, preview_staged_project, receipt_asset_record

router = APIRouter(prefix="/api/assets", tags=["asset-registry"])

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _allowed_roots() -> List[Path]:
    roots = [_PROJECT_ROOT, Path(tempfile.gettempdir()).resolve()]
    extra = os.environ.get("SZM_ASSET_PATHS", "")
    for entry in extra.split(os.pathsep):
        if entry.strip():
            roots.append(Path(entry.strip()).expanduser().resolve())
    return roots


def _safe_path(raw: Optional[str], *, must_exist: bool) -> Optional[Path]:
    if raw is None:
        return None
    if not raw or "\x00" in raw:
        raise HTTPException(status_code=400, detail="Invalid filesystem path")
    try:
        candidate = Path(raw).expanduser().resolve(strict=must_exist)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Path not found: {raw}") from exc
    except OSError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid path: {exc}") from exc
    if not any(candidate.is_relative_to(root) for root in _allowed_roots()):
        raise HTTPException(status_code=403, detail="Path outside allowed workspace directories")
    return candidate


def _registry_for(request: Request) -> AssetRegistry:
    override = getattr(request.app.state, "asset_registry", None)
    if override is not None:
        return override
    return default_registry()


class QueryRequest(BaseModel):
    root: str
    text: Optional[str] = Field(default=None, max_length=512)
    providers: Optional[List[str]] = None


class AssetRequest(BaseModel):
    path: str
    approved_root: Optional[str] = None
    package_id: Optional[str] = None
    expected_package_id: Optional[str] = None
    reuse_receipt_id: Optional[str] = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    rights: Optional[Dict[str, str]] = None
    permitted_dependencies: List[str] = Field(default_factory=list)
    revision: str = Field(default="local", min_length=1)


class QualificationRequest(BaseModel):
    record: Dict[str, Any]
    approved_root: Optional[str] = None


class TransferPreviewRequest(BaseModel):
    project: Dict[str, Any]
    action: str = Field(default="redistribute", min_length=1)


def _resolve_target(body: AssetRequest, *, must_exist: bool) -> tuple[Path, Optional[Path]]:
    approved = _safe_path(body.approved_root, must_exist=True)
    # Catalogue rows are relative to the resolved query root. An absolute
    # path remains subject to both workspace and approved-root confinement.
    path = str(approved / body.path) if approved is not None and body.path else body.path
    target = _safe_path(path, must_exist=must_exist)
    assert target is not None
    if approved is not None and not approved.is_dir():
        raise HTTPException(status_code=422, detail="approved_root is not a directory")
    if approved is not None and not target.is_relative_to(approved):
        raise HTTPException(
            status_code=403,
            detail="asset path is outside the approved root",
        )
    if must_exist and not target.is_file():
        raise HTTPException(status_code=404, detail=f"Not a file: {target}")
    return target, approved


@router.get("/providers")
def list_providers(request: Request) -> Dict[str, Any]:
    """Every registered provider with its offline availability verdict."""
    return {"providers": _registry_for(request).providers_info()}


@router.post("/query")
def query_catalogue(body: QueryRequest, request: Request) -> Dict[str, Any]:
    """One local catalogue query over *root*, optionally filtered by FTS text."""
    root = _safe_path(body.root, must_exist=True)
    assert root is not None
    if not root.is_dir():
        raise HTTPException(status_code=404, detail=f"Not a directory: {root}")
    try:
        entries = _registry_for(request).query(
            root, text=body.text, providers=body.providers
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"root": str(root), "count": len(entries), "entries": entries}


@router.post("/inspect")
def inspect_asset(body: AssetRequest, request: Request) -> Dict[str, Any]:
    """Import preview: source revision, required bytes, availability, missing
    dependencies and restrictions. Read-only — the store is untouched."""
    target, approved = _resolve_target(body, must_exist=False)
    try:
        return _registry_for(request).inspect(
            target,
            approved_root=approved,
            package_id=body.package_id,
            rights=None,  # The HTTP caller cannot grant permissions.
            permitted_dependencies=body.permitted_dependencies,
            revision=body.revision,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/stage")
def stage_asset(body: AssetRequest, request: Request) -> Dict[str, Any]:
    """Stage an asset and return its immutable import receipt.

    A rejected or blocked input (traversal, conflicting ID, contract
    violation) is refused with 422 and leaves the store untouched.
    """
    target, approved = _resolve_target(body, must_exist=True)
    try:
        registry = _registry_for(request)
        if body.reuse_receipt_id is not None:
            # A placement of an existing definition keeps its immutable receipt.
            # Reinspect the selected source. Never follow a stored source path.
            prior = registry.receipt(body.reuse_receipt_id)
            if (not isinstance(prior, dict) or prior.get("receipt_id") != body.reuse_receipt_id
                    or prior.get("store_root") != str(registry.store.root)):
                raise ValueError("unavailable or mismatched placement receipt")
            record = receipt_asset_record(prior)
            current = registry.inspect(
                target, approved_root=approved, package_id=body.package_id,
                permitted_dependencies=body.permitted_dependencies, revision=body.revision,
            )
            fields = ("provider", "package_id", "revision", "sha256", "path", "restrictions")
            if (not current["stageable"] or any(current[k] != prior.get(k) for k in fields)
                    or body.expected_package_id not in (None, record["package_id"])):
                raise ValueError("staged source or permissions changed")
            def identities(files):
                return sorted((f["path"], f["sha256"], f["role"]) for f in files)

            if identities(current["required_bytes"]["files"]) != identities(prior["required_bytes"]):
                raise ValueError("staged dependencies changed")
            return {**prior, "asset_record": record}
        receipt = registry.stage(
            target,
            approved_root=approved,
            package_id=body.package_id,
            expected_package_id=body.expected_package_id,
            rights=None,  # The HTTP caller cannot grant permissions.
            permitted_dependencies=body.permitted_dependencies,
            revision=body.revision,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if receipt.status in ("blocked", "rejected"):
        raise HTTPException(
            status_code=422,
            detail={
                "status": receipt.status,
                "reasons": list(receipt.reasons),
                "missing_dependencies": list(receipt.missing_dependencies),
                "stage_reason": receipt.stage_reason,
            },
        )
    result = receipt.to_dict()
    if receipt.status == "complete":
        try:
            # The normalized record is derived by the service, not supplied by
            # the browser.  Staging has already succeeded; a conversion problem
            # is reported without turning it into a false rejected write.
            result["asset_record"] = receipt_asset_record(result)
        except (TypeError, ValueError) as exc:
            result["asset_record_error"] = str(exc)
    return result


@router.post("/transfer-preview")
def transfer_preview(body: TransferPreviewRequest, request: Request) -> Dict[str, Any]:
    """Preview a project using only persisted receipt rights and staged blobs.

    The request may contain the whole exported project for convenience.  Only
    its ``assetRefs`` section is used.  Receipt IDs select server-side records;
    browser-provided rights, dependency bytes and filesystem paths never become
    authorization or resolver input.
    """
    try:
        refs = body.project.get("assetRefs")
        if not isinstance(refs, dict):
            raise ValueError("project.assetRefs must be an object")
        raw_assets = preview_assets(refs)
        registry = _registry_for(request)
        receipts: Dict[str, Dict[str, Any]] = {}
        for asset in raw_assets:
            if not isinstance(asset, dict):
                continue
            receipt_id = asset.get("receiptId", asset.get("receipt_id"))
            if not isinstance(receipt_id, str) or receipt_id in receipts:
                continue
            receipt = registry.receipt(receipt_id)
            if receipt is None:
                continue
            # A receipt is authoritative only in the store that persisted
            # it.  Never follow its store_root or any other supplied path.
            try:
                same_store = Path(receipt.get("store_root", "")).resolve() == registry.store.root.resolve()
            except (OSError, TypeError, ValueError):
                same_store = False
            if not same_store:
                raise ValueError("receipt store identity conflict")
            receipts[receipt_id] = receipt
        return preview_staged_project(
            refs,
            receipts=receipts,
            read_blob=registry.read_blob,
            action=body.action,
        )
    except (TypeError, ValueError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/qualify")
def qualify_asset(body: QualificationRequest) -> JSONResponse:
    """Audit a normalized package and gate the physics action on its verdict.

    The route returns 200 only when dynamics is independently qualified.  A
    missing/invalid physical result returns 409 with the complete verdicts and
    diagnostics; malformed records and unsafe paths return 422/403 as above.
    """
    raw = body.record
    raw_path = raw.get("path")
    if not isinstance(raw_path, str) or not raw_path:
        raise HTTPException(status_code=422, detail="record.path must be a non-empty string")
    try:
        target, approved = _resolve_target(
            AssetRequest(path=raw_path, approved_root=body.approved_root),
            must_exist=True,
        )
        record = dict(raw)
        record["path"] = str(target)
        record = validate_exchange(record)
        result = audit_package(record, base=str(approved or target.parent))
    except (ValidationError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return JSONResponse(
        status_code=200 if result["eligible"]["dynamics"] else 409,
        content=result,
    )


@router.get("/receipts")
def list_receipts(request: Request, limit: Optional[int] = None) -> Dict[str, Any]:
    """Persisted receipts, reopenable from another process."""
    receipts = _registry_for(request).receipts(limit=limit)
    return {"count": len(receipts), "receipts": receipts}


@router.get("/store")
def store_stats(request: Request) -> Dict[str, Any]:
    """Blob and receipt counters for the content-addressed local store."""
    return _registry_for(request).stats()


def register_asset_routes(app: Any, *, registry: Optional[AssetRegistry] = None) -> Any:
    """Mount the asset registry on an existing FastAPI application.

    Used by ``ai_service/main.py`` (see the registration patch in
    ``docs/reports/11.002/``) and by the isolated overlay in
    ``tests/test_asset_registry.py``. Idempotent: registering twice does not
    duplicate routes.
    """
    if registry is not None:
        app.state.asset_registry = registry
    # FastAPI may retain an included router as a single deferred route.
    if not getattr(app.state, "asset_routes_registered", False):
        app.include_router(router)
        app.state.asset_routes_registered = True
    return router


__all__ = ["router", "register_asset_routes"]
