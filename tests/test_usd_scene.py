"""Regression tests for the local OpenUSD scene adapter.

The numerical oracle is the separately authored provider_result.json. Its
100 mm box dimensions, axes and translations are analytically derived from the
owned USDA stages, not read back from the adapter or its OpenUSD bounds.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import pytest

pytest.importorskip("pxr", reason="OpenUSD runtime (usd-core) is optional")
from pxr import Sdf, Usd, UsdGeom  # noqa: E402

from ai_service.assets.usd_scene import ProviderResult, import_usd_scene  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures" / "usd_scene"
REFERENCE = json.loads((FIXTURES / "provider_result.json").read_text(encoding="utf-8"))
RIGHTS = {"view": "allowed", "collision": "allowed"}


def _near(actual, expected, tolerance: float) -> None:
    assert len(actual) == len(expected)
    for observed, reference in zip(actual, expected):
        assert math.isclose(
            float(observed), float(reference), rel_tol=0.0, abs_tol=tolerance
        ), (actual, expected)


def _find_occurrence(result: ProviderResult, path: str):
    matches = [
        occurrence for occurrence in result.occurrences if occurrence.path == path
    ]
    assert len(matches) == 1, (
        f"expected one occurrence at {path}, got {[o.path for o in result.occurrences]}"
    )
    return matches[0]


def _reference_geometry(occurrence, field: str):
    records = getattr(occurrence, field)
    assert len(records) == 1
    return records[0]


def test_two_units_axes_rotation_and_nested_instances_match_independent_provider_result():
    tolerance = REFERENCE["tolerance_m"]
    stage_cases = (
        (FIXTURES / "engineering_scale_y_up.usda", 1.0, "Y"),
        (FIXTURES / "engineering_scale_z_up_cm.usda", 0.01, "Z"),
    )
    measured_bounds = []
    occurrence_ids = []

    for stage_path, expected_mpu, expected_up in stage_cases:
        result = import_usd_scene(
            stage_path, package_id=REFERENCE["package_id"], rights=RIGHTS
        )
        assert result.status == "complete", result.to_json()
        assert result.provider == REFERENCE["provider"]
        assert result.source == {
            "metres_per_unit": expected_mpu,
            "up": expected_up,
            "hand": "right",
        }
        assert result.sha256 and len(result.sha256) == 64
        assert result.revision == result.sha256
        assert result.unresolved == ()
        assert result.eligible["preview"] is True
        assert result.eligible["collision"] is True
        assert result.eligible["dynamics"] is False
        assert result.eligible["manufacture"] is False

        assembly = _find_occurrence(result, "/World/Assembly")
        _near(assembly.translation_m, [0.2, 0.0, 0.03], tolerance)
        assert assembly.parent == "/World"
        occurrence = _find_occurrence(result, REFERENCE["occurrence_path"])
        assert occurrence.prototype == REFERENCE["prototype"]
        assert list(occurrence.prototype_chain) == REFERENCE["prototype_chain"]
        assert occurrence.parent == "/World/Assembly"
        _near(occurrence.translation_m, REFERENCE["translation_m"], tolerance)
        _near(occurrence.rotation_xyzw, REFERENCE["rotation_xyzw"], tolerance)
        _near(occurrence.scale, REFERENCE["scale"], tolerance)
        occurrence_ids.append(occurrence.id)

        visible_occurrence = _find_occurrence(
            result, f"{REFERENCE['occurrence_path']}/Visible"
        )
        collider_occurrence = _find_occurrence(
            result, f"{REFERENCE['occurrence_path']}/Collider"
        )
        assert visible_occurrence.prototype == f"{REFERENCE['prototype']}::Visible"
        assert collider_occurrence.prototype == f"{REFERENCE['prototype']}::Collider"
        _near(visible_occurrence.translation_m, [0.0, 0.0, 0.0], tolerance)
        _near(visible_occurrence.rotation_xyzw, [0.0, 0.0, 0.0, 1.0], tolerance)
        _near(visible_occurrence.scale, [1.0, 3.0, 2.0], tolerance)

        visible = _reference_geometry(visible_occurrence, "visible_geometry")
        collider = _reference_geometry(collider_occurrence, "collision_geometry")
        assert visible.prim_path.endswith("/Visible")
        assert collider.prim_path.endswith("/Collider")
        assert visible.purpose == "default"
        assert collider.purpose == "guide"
        assert visible_occurrence.collision_geometry == ()
        assert collider_occurrence.visible_geometry == ()
        _near(visible.bounds_min_m, REFERENCE["visible_bounds_min_m"], tolerance)
        _near(visible.bounds_max_m, REFERENCE["visible_bounds_max_m"], tolerance)
        _near(collider.bounds_min_m, REFERENCE["collision_bounds_min_m"], tolerance)
        _near(collider.bounds_max_m, REFERENCE["collision_bounds_max_m"], tolerance)
        measured_bounds.append(
            (
                visible.bounds_min_m,
                visible.bounds_max_m,
                collider.bounds_min_m,
                collider.bounds_max_m,
            )
        )

        encoded = json.loads(result.to_json())
        assert encoded["provider"] == "local-usd"
        assert encoded["rights"]["redistribute"] == "unknown"
        assert encoded["dependencies"] == []

    # Both independently authored stages describe one physical object and have
    # identical project IDs despite different source units and up axes.
    assert occurrence_ids[0] == occurrence_ids[1]
    for first, second in zip(measured_bounds[0], measured_bounds[1]):
        _near(first, second, tolerance)


def test_unknown_rights_do_not_enable_preview_or_collision():
    result = import_usd_scene(
        FIXTURES / "engineering_scale_y_up.usda", package_id="unlicensed"
    )
    assert result.status == "complete"
    assert result.rights["view"] == "unknown"
    assert result.eligible["preview"] is False
    assert result.eligible["collision"] is False


def test_missing_scale_declaration_requires_review_instead_of_usd_fallback():
    result = import_usd_scene(
        FIXTURES / "missing_scale.usda", package_id="no-units", rights=RIGHTS
    )
    assert result.status == "review_required"
    assert result.occurrences == ()
    assert "missing_meters_per_unit_metadata" in result.diagnostics
    # The public OpenUSD API supplies a fallback for this stage; the adapter must
    # not silently mistake that default for source-authored engineering units.
    stage = Usd.Stage.Open(
        str(FIXTURES / "missing_scale.usda"), load=Usd.Stage.LoadNone
    )
    assert stage is not None
    assert stage.HasAuthoredMetadata("metersPerUnit") is False
    assert UsdGeom.GetStageMetersPerUnit(stage) == pytest.approx(0.01)


def test_missing_dependency_returns_incomplete_and_authored_identifier():
    stage_path = FIXTURES / "missing_layer.usda"
    digest_before = hashlib.sha256(stage_path.read_bytes()).hexdigest()
    result = import_usd_scene(stage_path, package_id="missing-layer", rights=RIGHTS)
    digest_after = hashlib.sha256(stage_path.read_bytes()).hexdigest()
    assert result.status == "incomplete"
    assert result.occurrences == ()
    assert result.unresolved == ("./not_shipped.usda",)
    assert "dependency_missing" in result.diagnostics
    # Rejected composition is read-only and does not corrupt the source file.
    assert digest_after == digest_before


def _write_payload_stage(root: Path) -> tuple[Path, Path]:
    payload_path = root / "permitted_payload.usda"
    payload = Usd.Stage.CreateNew(str(payload_path))
    UsdGeom.SetStageUpAxis(payload, UsdGeom.Tokens.z)
    payload.SetMetadata("metersPerUnit", 0.01)
    UsdGeom.Cube.Define(payload, "/Payload/Box").GetSizeAttr().Set(10.0)
    payload.GetRootLayer().Save()

    root_path = root / "payload_root.usda"
    stage = Usd.Stage.CreateNew(str(root_path))
    stage.SetMetadata("metersPerUnit", 0.01)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    world = UsdGeom.Xform.Define(stage, "/World").GetPrim()
    stage.SetDefaultPrim(world)
    payload_prim = UsdGeom.Xform.Define(stage, "/World/Part").GetPrim()
    payload_prim.GetPayloads().AddPayload(
        "permitted_payload.usda", Sdf.Path("/Payload")
    )
    stage.GetRootLayer().Save()
    return root_path, payload_path


def test_payload_is_not_loaded_unless_its_exact_layer_is_allowed(tmp_path):
    root_path, payload_path = _write_payload_stage(tmp_path)

    refused = import_usd_scene(root_path, package_id="payload")
    assert refused.status == "incomplete"
    assert refused.unresolved == ("permitted_payload.usda",)

    safe_default = import_usd_scene(
        root_path,
        package_id="payload",
        permitted_dependencies=(payload_path,),
        rights=RIGHTS,
    )
    assert safe_default.status == "complete", safe_default.to_json()
    assert not any(o.visible_geometry for o in safe_default.occurrences)

    loaded = import_usd_scene(
        root_path,
        package_id="payload",
        permitted_dependencies=(payload_path,),
        load_payloads=True,
        rights=RIGHTS,
    )
    assert loaded.status == "complete", loaded.to_json()
    assert loaded.dependencies == (
        {
            "path": "permitted_payload.usda",
            "sha256": hashlib.sha256(payload_path.read_bytes()).hexdigest(),
            "rights_view": "unknown",
            "rights_collision": "unknown",
            "rights_dynamics": "unknown",
            "rights_manufacture": "unknown",
            "rights_redistribute": "unknown",
        },
    )
    payload_geometry = [g for o in loaded.occurrences for g in o.visible_geometry]
    assert len(payload_geometry) == 1
    assert payload_geometry[0].prim_path.endswith("/Box")


def test_non_local_dependency_is_rejected_without_resolver_access(tmp_path):
    path = tmp_path / "remote.usda"
    path.write_text(
        "#usda 1.0\n"
        '(\n    defaultPrim = "World"\n    metersPerUnit = 1\n    upAxis = "Z"\n)\n'
        'def Xform "World"\n{\n'
        '    def Xform "Remote" (prepend references = @https://example.invalid/part.usda@</Part>) {}\n'
        "}\n",
        encoding="utf-8",
    )
    result = import_usd_scene(path, package_id="remote")
    assert result.status == "incomplete"
    assert result.unresolved == ("https://example.invalid/part.usda",)
    assert "non_local_dependency_rejected" in result.diagnostics


def test_missing_openusd_runtime_is_visible_as_unavailable(monkeypatch):
    import builtins

    original_import = builtins.__import__

    def without_pxr(name, *args, **kwargs):
        if name == "pxr":
            raise ImportError("runtime intentionally hidden for control")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_pxr)
    result = import_usd_scene(
        FIXTURES / "engineering_scale_y_up.usda", package_id="no-runtime"
    )
    assert result.status == "unavailable"
    assert (
        "OpenUSD_python_runtime_unavailable:install_optional_usd_core"
        in result.diagnostics
    )


def test_isolated_fastapi_import_hook_returns_provider_result():
    """Exercise the importer through a product-shaped local HTTP action."""
    from fastapi import Body, FastAPI, HTTPException
    from fastapi.testclient import TestClient

    allowed_root = FIXTURES.resolve()
    overlay = FastAPI()

    def safe_stage_path(raw: str) -> Path:
        candidate = Path(raw).expanduser().resolve(strict=True)
        if not candidate.is_relative_to(allowed_root):
            raise HTTPException(
                status_code=403, detail="path outside allowed import root"
            )
        return candidate

    @overlay.post("/api/import/usd")
    def import_scene(request: dict = Body(...)):
        root = safe_stage_path(request["stage_path"])
        dependencies = [
            safe_stage_path(item) for item in request.get("permitted_dependencies", [])
        ]
        result = import_usd_scene(
            root,
            package_id=request["package_id"],
            permitted_dependencies=dependencies,
            load_payloads=request.get("load_payloads", False),
            rights=request.get("rights", {}),
        )
        return result.to_dict()

    client = TestClient(overlay)
    response = client.post(
        "/api/import/usd",
        json={
            "stage_path": str(FIXTURES / "engineering_scale_y_up.usda"),
            "package_id": REFERENCE["package_id"],
            "rights": RIGHTS,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "complete"
    assert body["provider"] == REFERENCE["provider"]
    assert body["source"]["metres_per_unit"] == 1.0
    assert any(
        item["path"] == REFERENCE["occurrence_path"] for item in body["occurrences"]
    )

    rejected = client.post(
        "/api/import/usd",
        json={"stage_path": "/etc/passwd", "package_id": "rejected"},
    )
    assert rejected.status_code == 403
