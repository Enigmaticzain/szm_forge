"""
FastAPI routes for the Plan 03A mechanical component library.

Endpoints (mounted under /api/mechanical-library):

  GET  /api/mechanical-library/catalogue          — sources + parts (schema 1.0.0)
  GET  /api/mechanical-library/categories         — category names
  GET  /api/mechanical-library/parts/{part_id}    — one record
  POST /api/mechanical-library/compatibility      — check two part ports

Honesty contract
----------------
* Unsupported data (mass, load ratings) is returned as JSON `null` with an
  explicit `unsupported` list — never guessed.
* Compatibility failures come back as HTTP 200 with a machine-readable
  `verdict` / `issues` payload, because an incompatible pair is a *valid
  answer*, not a server error. Only malformed requests (404/422) are errors.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

try:  # package (ai_service.x) and top-level (uvicorn cwd) import styles
    from . import mechanical_library as lib
except ImportError:  # pragma: no cover
    import mechanical_library as lib  # type: ignore

router = APIRouter(prefix="/api/mechanical-library", tags=["mechanical-library"])


class CompatibilityRequest(BaseModel):
    part_a: str = Field(..., min_length=1)
    port_a: str = Field(..., min_length=1)
    part_b: str = Field(..., min_length=1)
    port_b: str = Field(..., min_length=1)
    accept_transition_fit: bool = False


@router.get("/catalogue")
def get_catalogue(category: str = "") -> Dict[str, Any]:
    """Return the versioned catalogue payload mirroring the C++ JSON schema."""
    return lib.catalogue_payload(category)


@router.get("/categories")
def get_categories() -> Dict[str, Any]:
    return {"schema": lib.SCHEMA_VERSION, "categories": lib.categories()}


@router.get("/parts/{part_id}")
def get_part(part_id: str) -> Dict[str, Any]:
    part = lib.find_part(part_id)
    if part is None:
        raise HTTPException(status_code=404, detail=f"Unknown part '{part_id}'")
    return {"schema": lib.SCHEMA_VERSION, "part": lib.part_payload(part)}


@router.post("/compatibility")
def post_compatibility(request: CompatibilityRequest) -> Dict[str, Any]:
    part_a = lib.find_part(request.part_a)
    part_b = lib.find_part(request.part_b)
    if part_a is None:
        raise HTTPException(status_code=404, detail=f"Unknown part '{request.part_a}'")
    if part_b is None:
        raise HTTPException(status_code=404, detail=f"Unknown part '{request.part_b}'")

    port_a = part_a.find_port(request.port_a)
    port_b = part_b.find_port(request.port_b)
    if port_a is None:
        raise HTTPException(
            status_code=404, detail=f"Part '{request.part_a}' has no port '{request.port_a}'"
        )
    if port_b is None:
        raise HTTPException(
            status_code=404, detail=f"Part '{request.part_b}' has no port '{request.port_b}'"
        )

    result = lib.check_compatibility(
        port_a, port_b, accept_transition_fit=request.accept_transition_fit
    )
    result.update(
        schema=lib.SCHEMA_VERSION,
        portA={"part": part_a.part_id, "id": port_a.id, "kind": port_a.kind},
        portB={"part": part_b.part_id, "id": port_b.id, "kind": port_b.kind},
    )
    return result
