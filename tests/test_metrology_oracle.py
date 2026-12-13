"""Assignment 002: independent fixture and service verification (not generator tests)."""
import copy
import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_metrology import PACK, run  # noqa: E402


def issues(report):
    return {d["path"] for d in report["discrepancies"]}


def sample_measurements():
    manifest = json.loads((PACK / "manifest.json").read_text())
    plate = manifest["plate"]
    assembly = manifest["assembly"]
    return {
        "unit": "mm",
        "parts": {
            "control": {"bounds_mm": plate["control_bounds_mm"], "volume_mm3": 36000, "method": "exact"},
            "drilled": {"bounds_mm": plate["drilled_bounds_mm"], "method": "exact",
                        "volume_mm3": 36000 - math.pi * 4.5**2 * 6},
        },
        "assembly": {"item_count": 6, "world_bounds_mm": assembly["world_bounds_mm"],
                     "items": assembly["items"],
                     "placements_mm": {item["id"]: item["origin_mm"] for item in assembly["items"]}},
    }


def test_reference_pack_and_usd_reader():
    report = run(PACK, usd=PACK / "square_100mm.usda")
    assert report["ok"], report["discrepancies"]
    assert abs(report["measurements"]["cube_10mm.step"]["volume_mm3"] - 1000) < 1e-4
    assert report["measurements"]["square_1inch.dxf"]["bounds_mm"][1] == [25.4, 25.4]


def test_metre_label_on_100mm_usd_fails_with_measured_world_bounds(tmp_path):
    stage = (PACK / "square_100mm.usda").read_text().replace(
        "metersPerUnit = 0.001", "metersPerUnit = 1"
    )
    wrong = tmp_path / "wrong.usda"
    wrong.write_text(stage)
    report = run(PACK, usd=wrong)
    assert not report["ok"]
    assert "usd.meters_per_unit" in issues(report)
    assert "usd.world_bounds_mm[1][0]" in issues(report)
    assert report["measurements"]["usd"]["world_bounds_mm"][1][0] == 100000


def test_usd_world_transform_not_only_authored_extent(tmp_path):
    source = (PACK / "square_100mm.usda").read_text()
    shifted = source.replace('def Xform "Scene"\n{',
                             'def Xform "Scene"\n{\n    double3 xformOp:translate = (10, 0, 0)\n'
                             '    uniform token[] xformOpOrder = ["xformOp:translate"]')
    path = tmp_path / "shifted.usda"
    path.write_text(shifted)
    report = run(PACK, usd=path)
    assert "usd.world_bounds_mm[0][0]" in issues(report)
    assert report["measurements"]["usd"]["world_bounds_mm"][0][0] == 10


def test_step_declared_metres_caught_even_after_hash_update(tmp_path):
    pack = tmp_path / "pack"
    shutil.copytree(PACK, pack)
    path = pack / "cube_10mm.step"
    path.write_text(path.read_text().replace('SI_UNIT(.MILLI.,.METRE.)', 'SI_UNIT($,.METRE.)'))
    manifest = json.loads((pack / "manifest.json").read_text())
    manifest["inputs"][path.name]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    (pack / "manifest.json").write_text(json.dumps(manifest))
    report = run(pack)
    assert not report["ok"]
    assert "cube_10mm.step.bounds_mm[1][0]" in issues(report)
    assert "cube_10mm.step.volume_mm3" in issues(report)


def test_dxf_unit_mislabel_and_tampering_report_discrepancies(tmp_path):
    pack = tmp_path / "pack"
    shutil.copytree(PACK, pack)
    file = pack / "square_100mm.dxf"
    file.write_text(file.read_text().replace('$INSUNITS\n70\n4\n', '$INSUNITS\n70\n6\n'))
    report = run(pack)
    assert "square_100mm.dxf.sha256" in issues(report)
    assert "square_100mm.dxf.unit_code" in issues(report)
    assert "square_100mm.dxf.bounds_mm[1][0]" in issues(report)
    assert report["measurements"]["square_100mm.dxf"]["bounds_mm"][1][0] == 100000


def test_reported_dimensions_volume_count_and_placement(tmp_path):
    measured = sample_measurements()
    path = tmp_path / "observed.json"
    path.write_text(json.dumps(measured))
    assert run(PACK, measurements=path)["ok"]
    broken = copy.deepcopy(measured)
    broken["parts"]["drilled"]["volume_mm3"] = 36000
    broken["assembly"]["item_count"] = 5
    broken["assembly"]["placements_mm"]["plate_upper"] = [0, 0, 0]
    path.write_text(json.dumps(broken))
    result = run(PACK, measurements=path)
    assert not result["ok"]
    assert {"reported.parts.drilled.volume_mm3", "reported.assembly.item_count",
            "reported.assembly.placements_mm.plate_upper[2]"} <= issues(result)


def test_missing_inputs_fail_closed(tmp_path):
    report = run(tmp_path)
    assert not report["ok"] and "pack" in issues(report)


def test_cli_failure_is_machine_readable_with_nan_and_exit_one(tmp_path):
    measured = sample_measurements()
    measured["parts"]["control"]["volume_mm3"] = float('nan')
    path = tmp_path / "nonfinite.json"
    path.write_text(json.dumps(measured))
    proc = subprocess.run([sys.executable, str(ROOT / 'scripts/check_metrology.py'),
                           '--measurements', str(path)], capture_output=True, text=True)
    assert proc.returncode == 1, proc.stderr
    report = json.loads(proc.stdout)
    assert "reported.parts.control.volume_mm3" in issues(report)
    assert any(d.get("actual") == "nan" for d in report["discrepancies"])


def test_cad_service_control_and_drilled_cases_against_oracle(tmp_path):
    # Select the expected result from the active kernel, independently of
    # the HTTP payload. A fallback must never loosen the exact tolerance.
    from fastapi.testclient import TestClient
    from cad_service.main import STEP_CAPABLE, app
    cases = json.loads((PACK / "cad_service_cases.json").read_text())["cases"]
    observed = sample_measurements()
    client = TestClient(app)
    for name in ("control", "drilled"):
        response = client.post('/cad/mass-properties', json=cases[name])
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["exact"] is STEP_CAPABLE
        if STEP_CAPABLE:
            assert body["geometry_representation"] == "exact_brep"
            assert body["measurement_method"] == "OpenCascade_GProp"
            assert body["brep_valid"] is True
            assert body["solid_count"] == 1
        else:
            assert body["geometry_representation"] == "triangulated_solid"
            assert body["measurement_method"] == "mesh_integration"
            assert body["watertight"] is True
        observed["parts"][name] = {
            "bounds_mm": [body["bounding_box_mm"]["min"], body["bounding_box_mm"]["max"]],
            "volume_mm3": body["volume_mm3"],
            "method": "exact" if STEP_CAPABLE else "tessellated",
        }
    path = tmp_path / "service_observed.json"
    path.write_text(json.dumps(observed))
    report = run(PACK, measurements=path)
    assert report["ok"], report["discrepancies"]
    assert abs(observed["parts"]["control"]["volume_mm3"] - 36000) < 1e-5
    tolerance = 1e-5 if STEP_CAPABLE else 3.0
    assert abs(observed["parts"]["drilled"]["volume_mm3"] - (36000 - math.pi * 4.5**2 * 6)) < tolerance
