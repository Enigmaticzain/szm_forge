"""HTTP surface of the authoritative CAD kernel.

The router is mounted by ``cad_service`` (port 8010) and can also be mounted on
any other FastAPI app. Documents are held in memory and are fully serialisable,
so a client can save and reopen a parametric model without the kernel keeping
state across restarts.

Error mapping is deliberate: :class:`KernelUnavailable` becomes HTTP 503 with
``code="kernel_unavailable"``; geometry/user errors become 422 with their
diagnostics. Success payloads never contain placeholder geometry.
"""

from __future__ import annotations

import tempfile
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, HTTPException, Query
from fastapi.responses import JSONResponse

from . import exchange, occt, properties, tessellate
from .document import KernelDocument
from .errors import KernelError
from .sketch import Sketch

_DOCUMENTS: Dict[str, KernelDocument] = {}


def _as_response(callable_, *args, **kwargs):
    try:
        return callable_(*args, **kwargs)
    except KernelError as exc:
        return JSONResponse(status_code=exc.http_status, content=exc.to_dict())


def _document(document_id: str) -> KernelDocument:
    try:
        return _DOCUMENTS[document_id]
    except KeyError:
        raise HTTPException(status_code=404, detail=f"unknown document '{document_id}'") from None


def create_router() -> APIRouter:
    router = APIRouter(prefix="/cad/kernel", tags=["cad-kernel"])

    # -- capability ------------------------------------------------------

    @router.get("/info")
    def info() -> Dict[str, Any]:
        report = occt.kernel_capability_report()
        report["documents"] = len(_DOCUMENTS)
        report["supported_features"] = [
            "box", "cylinder", "sphere", "torus", "cone", "extrude", "revolve",
            "boolean", "fillet", "chamfer", "shell", "hole", "sweep", "loft",
        ]
        report["supported_exports"] = ["step", "stl"]
        report["constrained_sketch"] = True
        report["history_declaration"] = exchange.assembly_export_declaration(1)
        return report

    # -- documents -------------------------------------------------------

    @router.post("/documents")
    def create_document(payload: Dict[str, Any] = Body(default={})):
        if isinstance(payload, dict) and payload.get("schema_version"):
            document = _as_response(KernelDocument.from_dict, payload)
            if isinstance(document, JSONResponse):
                return document
        else:
            document = KernelDocument(name=payload.get("name", "Document"),
                                      units=payload.get("units", "mm"))
        document_id = uuid.uuid4().hex[:12]
        _DOCUMENTS[document_id] = document
        return {"document_id": document_id, "document": document.to_dict(include_state=False)}

    @router.get("/documents/{document_id}")
    def get_document(document_id: str):
        document = _document(document_id)
        return {"document_id": document_id, "document": document.to_dict()}

    @router.get("/documents/{document_id}/save")
    def save_document(document_id: str):
        return _document(document_id).to_dict()

    # -- features --------------------------------------------------------

    @router.post("/documents/{document_id}/features")
    def add_feature(document_id: str, payload: Dict[str, Any] = Body(...)):
        document = _document(document_id)
        kind = payload.get("kind")
        if not kind:
            raise HTTPException(status_code=422, detail="feature payload needs a 'kind'")
        params = payload.get("params") or {}
        if kind in ("extrude", "revolve") and isinstance(params.get("sketch"), dict):
            params = dict(params)
            params["sketch"] = Sketch.from_dict(params["sketch"]).to_dict()
        feature = _as_response(document.add_feature, kind, params, payload.get("inputs"),
                               payload.get("name", ""))
        if isinstance(feature, JSONResponse):
            return feature
        report = document.recompute(feature.id)
        return {"feature": feature.to_dict(), "recompute": report}

    @router.patch("/documents/{document_id}/features/{feature_id}")
    def edit_feature(document_id: str, feature_id: str, payload: Dict[str, Any] = Body(...)):
        document = _document(document_id)
        params = payload.get("params", payload)
        if isinstance(params.get("sketch"), dict):
            params = dict(params)
            params["sketch"] = Sketch.from_dict(params["sketch"]).to_dict()
        report = _as_response(document.edit_parameter, feature_id, params)
        if isinstance(report, JSONResponse):
            return report
        return {"feature": document.feature(feature_id).to_dict(), "recompute": report}

    @router.post("/documents/{document_id}/features/{feature_id}/suppress")
    def suppress_feature(document_id: str, feature_id: str,
                         payload: Dict[str, Any] = Body(default={"suppressed": True})):
        document = _document(document_id)
        report = _as_response(document.set_suppressed, feature_id, bool(payload.get("suppressed", True)))
        if isinstance(report, JSONResponse):
            return report
        return {"feature": document.feature(feature_id).to_dict(), "recompute": report}

    @router.delete("/documents/{document_id}/features/{feature_id}")
    def delete_feature(document_id: str, feature_id: str):
        document = _document(document_id)
        result = _as_response(document.delete_feature, feature_id)
        if isinstance(result, JSONResponse):
            return result
        document.recompute()
        return result

    @router.post("/documents/{document_id}/recompute")
    def recompute(document_id: str, payload: Dict[str, Any] = Body(default={})):
        document = _document(document_id)
        report = _as_response(document.recompute, payload.get("feature_id"))
        if isinstance(report, JSONResponse):
            return report
        return report

    @router.get("/documents/{document_id}/features")
    def list_features(document_id: str):
        document = _document(document_id)
        return {
            "document_id": document_id,
            "features": [feature.to_dict() for feature in document.features],
            "last_recompute": document.last_recompute(),
            "recompute_order": _as_response(document.recompute_order),
        }

    @router.get("/documents/{document_id}/features/{feature_id}/dependencies")
    def dependencies(document_id: str, feature_id: str):
        document = _document(document_id)
        return {
            "feature_id": feature_id,
            "inputs": document.dependencies(feature_id),
            "dependents": document.dependents(feature_id),
            "downstream": document.downstream(feature_id),
        }

    # -- results ---------------------------------------------------------

    @router.get("/documents/{document_id}/features/{feature_id}/properties")
    def feature_properties(document_id: str, feature_id: str,
                           density_kg_m3: Optional[float] = Query(default=None)):
        document = _document(document_id)
        report = _as_response(properties.mass_properties, document.body(feature_id), density_kg_m3) \
            if occt.occt_available() else _unavailable()
        return report

    @router.get("/documents/{document_id}/features/{feature_id}/mesh")
    def feature_mesh(document_id: str, feature_id: str,
                     deflection: float = Query(default=0.1, gt=0),
                     angular_deflection: float = Query(default=0.5, gt=0)):
        document = _document(document_id)
        mesh = _as_response(tessellate.tessellate, document.body(feature_id), deflection, angular_deflection)
        if isinstance(mesh, JSONResponse):
            return mesh
        mesh["quality"] = tessellate.tessellation_quality(mesh)
        return mesh

    @router.get("/documents/{document_id}/features/{feature_id}/topology")
    def feature_topology(document_id: str, feature_id: str):
        document = _document(document_id)
        report = _as_response(document.topology_report, feature_id)
        if isinstance(report, JSONResponse):
            return report
        if report.get("geometry_available", True):
            report["validity"] = _as_response(occt.check_shape, document.body(feature_id))
        else:
            state = document.feature(feature_id).state
            report["validity"] = {"valid": False, "available": False}
            report["stale"] = True
            report["message"] = state.get("message", "feature has no computed geometry")
            report["diagnostics"] = state.get("diagnostics", [])
        return report

    # -- exchange --------------------------------------------------------

    @router.post("/documents/{document_id}/export")
    def export_document(document_id: str, payload: Dict[str, Any] = Body(...)):
        document = _document(document_id)
        fmt = str(payload.get("format", "step")).lower()
        feature_id = payload.get("feature_id")
        target = payload.get("path")
        if not target:
            suffix = ".step" if fmt == "step" else f".{fmt}"
            target = str(Path(tempfile.mkdtemp(prefix="szm_cad_")) / f"{document.name.replace(' ', '_')}{suffix}")
        result = _as_response(document.export, target, fmt, feature_id)
        return result

    @router.post("/import")
    def import_file(payload: Dict[str, Any] = Body(...)):
        path = payload.get("path")
        if not path:
            raise HTTPException(status_code=422, detail="import needs a 'path'")
        result = _as_response(exchange.import_file, path)
        if isinstance(result, JSONResponse):
            return result
        shape = result.pop("shape")
        if payload.get("tessellate"):
            mesh = _as_response(tessellate.tessellate, shape,
                               float(payload.get("deflection", 0.1)),
                               float(payload.get("angular_deflection", 0.5)))
            if isinstance(mesh, JSONResponse):
                return mesh
            result["mesh"] = mesh
        if payload.get("create_document"):
            document = KernelDocument(name=Path(path).stem)
            document._shapes["imported"] = shape  # imported body, no feature graph
            document_id = uuid.uuid4().hex[:12]
            _DOCUMENTS[document_id] = document
            result["document_id"] = document_id
        return result

    @router.get("/step/header")
    def step_header(path: str = Query(...)):
        return _as_response(exchange.read_step_header, path)

    @router.post("/step/round-trip")
    def step_round_trip(payload: Dict[str, Any] = Body(...)):
        path = payload.get("path")
        if not path:
            raise HTTPException(status_code=422, detail="round trip needs a 'path'")
        return _as_response(exchange.round_trip_check, path, payload.get("output_path"))

    # -- sketches --------------------------------------------------------

    @router.post("/sketch/solve")
    def solve_sketch(payload: Dict[str, Any] = Body(...)):
        try:
            sketch = Sketch.from_dict(payload.get("sketch", payload))
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=422, detail=f"invalid sketch payload: {exc}") from exc
        result = _as_response(sketch.solve)
        if isinstance(result, JSONResponse):
            return result
        face_area = None
        if payload.get("build_face", False):
            face = _as_response(sketch.to_face)
            if isinstance(face, JSONResponse):
                return face
            face_area = properties.surface_area(face)
        return {"solution": result, "profile": sketch.validate_profile(), "face_area_mm2": face_area}

    @router.post("/sketch/extrude")
    def extrude_sketch(payload: Dict[str, Any] = Body(...)):
        sketch = Sketch.from_dict(payload.get("sketch", {}))
        height = float(payload.get("height", 1.0))
        solution = _as_response(sketch.solve)
        if isinstance(solution, JSONResponse):
            return solution
        face = _as_response(sketch.to_face)
        if isinstance(face, JSONResponse):
            return face
        from . import operations

        solid = _as_response(operations.extrude, face, height)
        if isinstance(solid, JSONResponse):
            return solid
        return {
            "solution": solution,
            "mass_properties": properties.mass_properties(solid),
            "mesh": tessellate.tessellate(solid, float(payload.get("deflection", 0.1))),
        }

    return router


def _unavailable() -> JSONResponse:
    return JSONResponse(status_code=503, content={
        "status": "error",
        "code": "kernel_unavailable",
        "message": "OpenCascade (OCP) is not importable in this environment",
    })
