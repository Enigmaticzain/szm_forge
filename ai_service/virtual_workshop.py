"""Virtual Workshop API routes (thin FastAPI layer over virtual_workshop_engine).

The browser engine is authoritative and offline-first; this router mirrors the
catalogue, evaluates acceptance tests server-side and persists workshop sessions
so a layout can be shared or fed to the digital twin.

Endpoints
---------
GET  /api/workshop/health
GET  /api/workshop/catalog
GET  /api/workshop/profiles
POST /api/workshop/evaluate        {catalogId, profileId, seed, fault, sampleHz, ambientC}
POST /api/workshop/inventory       {session}
GET  /api/workshop/sessions
POST /api/workshop/sessions        session -> {id}
GET  /api/workshop/sessions/{id}
DELETE /api/workshop/sessions/{id}
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

try:  # works both as a flat module and as ai_service.virtual_workshop
    from virtual_workshop_engine import (
        TelemetrySimulator,
        catalog_items,
        catalog_map,
        inventory_summary,
        profiles,
        profiles_map,
    )
except ImportError:  # pragma: no cover - package-style import
    from .virtual_workshop_engine import (
        TelemetrySimulator,
        catalog_items,
        catalog_map,
        inventory_summary,
        profiles,
        profiles_map,
    )

_DATA_DIR = Path(__file__).resolve().parent / "data"
_SESSIONS_PATH = _DATA_DIR / "workshop_sessions.json"

_session_lock = threading.Lock()
router = APIRouter(prefix="/api/workshop", tags=["virtual-workshop"])


def _read_sessions() -> Dict[str, Dict[str, Any]]:
    if not _SESSIONS_PATH.exists():
        return {}
    try:
        data = json.loads(_SESSIONS_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _write_sessions(sessions: Dict[str, Dict[str, Any]]) -> None:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = _SESSIONS_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(sessions), encoding="utf-8")
    tmp.replace(_SESSIONS_PATH)


# ── Request models ───────────────────────────────────────────────────────────

class EvaluateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    catalogId: str = Field(alias="catalogId")
    profileId: str = Field(alias="profileId")
    seed: int | None = 1337
    fault: str = "none"
    sampleHz: float = Field(default=1.0, alias="sampleHz")
    ambientC: float = Field(default=22.0, alias="ambientC")


class InventoryRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    session: Dict[str, Any]


# ── Routes ───────────────────────────────────────────────────────────────────

@router.get("/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "virtual-workshop",
        "catalog": len(catalog_items()),
        "profiles": len(profiles()),
    }


@router.get("/catalog")
def get_catalog() -> Dict[str, Any]:
    return {"items": catalog_items()}


@router.get("/profiles")
def get_profiles() -> Dict[str, Any]:
    return {"profiles": profiles()}


@router.post("/evaluate")
def evaluate(request: EvaluateRequest) -> Dict[str, Any]:
    item = catalog_map().get(request.catalogId)
    profile = profiles_map().get(request.profileId)
    if item is None or profile is None:
        raise HTTPException(status_code=404, detail="Unknown catalogue item or test profile")
    if not item.get("machine"):
        raise HTTPException(status_code=422, detail=f"{item['name']} is not a machine")

    sim = TelemetrySimulator(
        item,
        profile,
        seed=request.seed if request.seed is not None else 1337,
        fault=request.fault,
        sample_hz=request.sampleHz,
        ambient_c=request.ambientC,
    )
    samples = sim.run_to_end()
    return {"samples": samples, "evaluation": sim.evaluate()}


@router.post("/inventory")
def inventory(request: InventoryRequest) -> Dict[str, Any]:
    return inventory_summary(request.session)


@router.get("/sessions")
def list_sessions() -> List[Dict[str, Any]]:
    with _session_lock:
        return list(_read_sessions().values())


@router.post("/sessions")
def save_session(session: Dict[str, Any]) -> Dict[str, str]:
    if not isinstance(session, dict) or not isinstance(session.get("placed"), list):
        raise HTTPException(status_code=422, detail="Invalid workshop session")
    session_id = str(session.get("id") or f"ws-{len(session.get('placed', []))}")
    session["id"] = session_id
    with _session_lock:
        sessions = _read_sessions()
        sessions[session_id] = session
        _write_sessions(sessions)
    return {"id": session_id}


@router.get("/sessions/{session_id}")
def get_session(session_id: str) -> Dict[str, Any]:
    with _session_lock:
        session = _read_sessions().get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str) -> Dict[str, Any]:
    with _session_lock:
        sessions = _read_sessions()
        if session_id not in sessions:
            raise HTTPException(status_code=404, detail="Session not found")
        del sessions[session_id]
        _write_sessions(sessions)
    return {"deleted": session_id}
