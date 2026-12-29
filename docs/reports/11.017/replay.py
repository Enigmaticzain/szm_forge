#!/usr/bin/env python3
"""11.017 independent replay: Gazebo SDF visual / collider / inertial separation.

Parser-only replay of the owned fixture (tests/fixtures/sdf_scene/
owned_offset_scene/model.sdf) through ai_service/assets/sdf.py.

Expected values are recomputed here from first principles (math.cos/sin
rotation matrix, solid-box inertia m/12*(b^2+c^2), triangle inequality),
NOT by calling the adapter's quaternion helpers for the expectation.
Adapter output is then compared against those independent values.

Tolerance: 1e-9 m for translations (1e-6 mm); 1e-12 kg.m^2 for inertia.

Deliberate failing controls are built in and reported, they do not make
this script fail when they behave as expected:
  * yaw mutated 90deg -> 0deg: the "100 mm in +Y" check MUST fail.
  * empty mesh URI / non-positive mass / triangle-violating inertia in a
    mutated copy MUST be diagnosed (missing_uri / invalid_mass /
    invalid_inertia) and must not become a valid dynamics record.

No live Gazebo run is performed or claimed: this script only exercises
the Forge parser. `gz`/`gazebo`/`ign` availability is reported verbatim.

Usage (from a product checkout at the issued revision):
    python3 -B docs/reports/11.017/replay.py
    python3 -B docs/reports/11.017/replay.py --json-out /tmp/11.017.json
Exit 0 = all main checks pass and controls behaved as expected.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

TOL_M = 1e-9
TOL_INERTIA = 1e-12
YAW90 = math.pi / 2.0  # fixture declares 1.5707963267948966 rad


def find_root() -> Path:
    here = Path(__file__).resolve()
    candidates = list(here.parents) + [Path.cwd(), *Path.cwd().parents]
    for cand in candidates:
        if (cand / "ai_service" / "assets" / "sdf.py").is_file():
            return cand
    raise SystemExit("cannot locate product root (ai_service/assets/sdf.py)")


ROOT = find_root()
sys.path.insert(0, str(ROOT))
from ai_service.assets import sdf  # noqa: E402

FIXTURE_ROOT = ROOT / "tests" / "fixtures" / "sdf_scene"
FIXTURE_MODEL = FIXTURE_ROOT / "owned_offset_scene" / "model.sdf"


def occ(record, path):
    for o in record["occurrences"]:
        if o["path"] == path:
            return o
    raise AssertionError(f"missing occurrence {path}")


def rz_rotate(yaw, v):
    """Independent Rz(yaw) * v using only math.cos/sin."""
    c, s = math.cos(yaw), math.sin(yaw)
    return [c * v[0] - s * v[1], s * v[0] + c * v[1], v[2]]


def main() -> int:
    failures = []
    controls = []

    def check(name, ok, detail):
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
        if not ok:
            failures.append(name)
        return ok

    record = sdf.load_scene(
        FIXTURE_MODEL, FIXTURE_ROOT, provider="owned",
        package_id="owned_offset_scene", revision="r1",
        rights={"view": "allowed", "redistribute": "allowed"},
        attribution={"notice": "SZM Forge owned fixture for 10.018", "license": "repository terms"},
    )
    world = sdf.world_transforms(record)

    # --- digests: record sha must be the real fixture bytes -----------------
    sdf_sha = hashlib.sha256(FIXTURE_MODEL.read_bytes()).hexdigest()
    check("record_sha256_is_fixture_bytes", record["sha256"] == sdf_sha, sdf_sha)

    # --- transform: 0.1 m local +X under model yaw 90deg -> 100 mm in +Y ---
    expected = rz_rotate(YAW90, [0.1, 0.0, 0.0])  # independent expectation
    shift = world["/owned_offset_scene/plate"]["translation_m"]
    err_m = max(abs(a - b) for a, b in zip(shift, expected))
    print(f"  plate world translation_m = {shift}")
    print(f"  independent Rz(90deg)*(0.1,0,0) = {expected}")
    print(f"  shift = ({sdf.to_mm(shift[0]):.9f}, {sdf.to_mm(shift[1]):.9f}, "
          f"{sdf.to_mm(shift[2]):.9f}) mm; |shift| = {sdf.to_mm(math.dist(shift, [0, 0, 0])):.9f} mm")
    check("transform_matches_independent_Rz", err_m <= TOL_M, f"max_err={err_m:.3e} m (tol {TOL_M:g} m)")
    check("shift_is_100mm_perpendicular_in_Y",
          abs(sdf.to_mm(shift[1]) - 100.0) <= 1e-6 and abs(sdf.to_mm(shift[0])) <= 1e-6
          and abs(sdf.to_mm(math.dist(shift, [0, 0, 0])) - 100.0) <= 1e-6,
          f"Y={sdf.to_mm(shift[1]):.9f} mm, X={sdf.to_mm(shift[0]):.3e} mm")

    # Deliberate failing control: same offset, yaw 0 -> check MUST fail.
    wrong = rz_rotate(0.0, [0.1, 0.0, 0.0])
    control_err_mm = abs(sdf.to_mm(wrong[1]) - 100.0)
    control_behaved = control_err_mm > 1.0  # >1 mm away from the 100 mm-in-Y expectation
    controls.append({"name": "yaw0_control_fails_100mm_check", "behaved_as_expected": control_behaved,
                     "detail": f"yaw=0 gives Y={sdf.to_mm(wrong[1]):.1f} mm, error vs 100 mm = {control_err_mm:.1f} mm"})
    print(f"{'PASS' if control_behaved else 'FAIL'}  control/yaw0: {controls[-1]['detail']}")
    if not control_behaved:
        failures.append("control/yaw0")

    # --- separate geometry roles per link -----------------------------------
    links = [o for o in record["occurrences"] if o["kind"] == "link"]
    print("\n  per-link separation (display_mesh | collider | mass | com | inertia):")
    for o in links:
        print(f"    {o['path']}: display={o['display_mesh'].get('approximation')}/{o['display_mesh']['status']}"
              f" collider={o['collider'].get('approximation')}/{o['collider']['status']}"
              f" mass={o['mass_kg']['value']}/{o['mass_kg']['status']}({o['mass_kg']['source']})"
              f" com={o['com_m']['value']}/{o['com_m']['status']}"
              f" inertia={o['inertia_kgm2']['status']}")

    plate = occ(record, "/owned_offset_scene/plate")
    mesh_sha = hashlib.sha256((FIXTURE_ROOT / "owned_offset_scene/meshes/plate.stl").read_bytes()).hexdigest()
    check("plate_display_mesh_resolved_with_digest",
          plate["display_mesh"]["approximation"] == "mesh"
          and plate["display_mesh"]["status"] == "resolved"
          and plate["display_mesh"]["sha256"] == mesh_sha,
          f"uri={plate['display_mesh']['uri']} sha256={mesh_sha}")
    check("plate_collider_is_primitive_box_not_display_mesh",
          plate["collider"]["approximation"] == "primitive_box"
          and plate["collider"]["status"] == "resolved"
          and plate["collider"]["size_m"] == [0.2, 0.1, 0.01]
          and plate["collider"] is not plate["display_mesh"],
          f"size_m={plate['collider']['size_m']}")

    # --- inertial: mass used exactly once; box inertia recomputed -----------
    dyn = [o for o in links if o["mass_kg"]["status"] == "valid" and o["inertia_kgm2"]["status"] == "valid"]
    dyn_mass = sum(o["mass_kg"]["value"] for o in dyn)
    # Solid box 0.2 x 0.1 x 0.01 m, m=2 kg: Ixx=m/12*(0.1^2+0.01^2) etc.
    m, (a, b, c) = 2.0, (0.2, 0.1, 0.01)
    exp_inertia = {"ixx": m / 12 * (b * b + c * c), "iyy": m / 12 * (a * a + c * c), "izz": m / 12 * (a * a + b * b)}
    got = plate["inertia_kgm2"]["value"]
    ierr = max(abs(got[k] - v) for k, v in exp_inertia.items())
    print(f"  plate inertia declared={got}")
    print(f"  plate inertia independent solid-box={exp_inertia} max_err={ierr:.3e}")
    check("plate_mass_once_and_inertia_matches_solid_box",
          dyn_mass == 2.0 and [o["path"] for o in dyn] == ["/owned_offset_scene/plate"]
          and plate["mass_kg"]["value"] == 2.0 and plate["mass_kg"]["source"] == "declared"
          and plate["mass_kg"]["status"] == "valid" and ierr <= TOL_INERTIA
          and abs(got["ixy"]) + abs(got["ixz"]) + abs(got["iyz"]) == 0.0,
          f"dynamics_mass={dyn_mass} kg from {[o['path'] for o in dyn]}, inertia_err={ierr:.3e}")
    check("plate_com_is_declared_link_frame_offset",
          plate["com_m"]["value"] == [0.0, 0.0, 0.005] and plate["com_m"]["frame"] == "link"
          and plate["com_m"]["status"] == "valid",
          f"com_m={plate['com_m']['value']} frame={plate['com_m']['frame']}")

    # --- negative fixture cases (already in the owned fixture) --------------
    broken, ghost = occ(record, "/owned_offset_scene/broken"), occ(record, "/owned_offset_scene/ghost")
    codes = [d["code"] for d in record["diagnostics"]]
    print(f"\n  diagnostics codes = {codes}")
    check("broken_missing_collider_uri_diagnosed_not_substituted",
          broken["display_mesh"]["status"] == "resolved"
          and broken["collider"]["status"] == "unavailable"
          and broken["collider"].get("resolved") is None
          and "missing_uri" in codes and "collision_unavailable" in codes
          and any("missing_collider.stl" in d["message"] for d in record["diagnostics"] if d["code"] == "missing_uri"),
          f"collider={broken['collider']['status']} uri={broken['collider'].get('uri')}")
    check("broken_invalid_inertia_diagnosed_and_dynamics_false",
          broken["inertia_kgm2"]["status"] == "invalid"
          and broken["inertia_kgm2"]["value"]["izz"] == 3.0  # 1+1 < 3 violates triangle inequality
          and "invalid_inertia" in codes and record["eligible"]["dynamics"] is False,
          "ixx+iyy=2 < izz=3 -> invalid_inertia; eligible.dynamics=False")
    check("ghost_missing_visual_and_unknown_mass_stay_unknown",
          ghost["display_mesh"]["status"] == "unavailable"
          and ghost["mass_kg"]["status"] == "unknown" and ghost["mass_kg"]["value"] is None
          and any("missing_visual.stl" in d["message"] for d in record["diagnostics"] if d["code"] == "missing_uri"),
          f"display={ghost['display_mesh']['status']} mass={ghost['mass_kg']['status']}/{ghost['mass_kg']['value']}")

    # --- mutated-copy controls: empty URI, bad mass, bad inertia ------------
    mutated = FIXTURE_MODEL.read_bytes().replace(
        b"<uri>model://owned_offset_scene/meshes/plate.stl</uri>",
        b"<uri></uri>", 1).replace(b"<mass>2.0</mass>", b"<mass>-2.0</mass>", 1).replace(
        b"<izz>0.008333333333333333</izz>", b"<izz>9.0</izz>", 1)
    mrec = sdf.load_scene(mutated, FIXTURE_ROOT, provider="owned", package_id="mutated")
    mcodes = {d["code"] for d in mrec["diagnostics"]}
    mpl = occ(mrec, "/owned_offset_scene/plate")  # model name in bytes beats package_id
    mut_behaved = ("missing_uri" in mcodes and "invalid_mass" in mcodes and "invalid_inertia" in mcodes
                   and mpl["mass_kg"]["status"] == "invalid" and mpl["inertia_kgm2"]["status"] == "invalid"
                   and mpl["display_mesh"]["status"] in ("unavailable", "rejected"))
    controls.append({"name": "mutated_empty_uri_negative_mass_invalid_inertia",
                     "behaved_as_expected": mut_behaved,
                     "detail": f"codes={sorted(mcodes)} mass={mpl['mass_kg']['status']} inertia={mpl['inertia_kgm2']['status']} display={mpl['display_mesh']['status']}"})
    print(f"{'PASS' if mut_behaved else 'FAIL'}  control/mutated: {controls[-1]['detail']}")
    if not mut_behaved:
        failures.append("control/mutated")

    esc = sdf.resolve_model_uri("https://example.com/a.stl", FIXTURE_ROOT)
    esc_behaved = esc["status"] != "resolved" and esc["resolved"] is None
    controls.append({"name": "foreign_scheme_uri_rejected", "behaved_as_expected": esc_behaved,
                     "detail": f"https URI -> status={esc['status']} code={esc['code']}"})
    print(f"{'PASS' if esc_behaved else 'FAIL'}  control/https_uri: {controls[-1]['detail']}")
    if not esc_behaved:
        failures.append("control/https_uri")

    # --- parser-only honesty -------------------------------------------------
    gazebo_bins = {n: shutil.which(n) for n in ("gz", "gazebo", "ign")}
    print(f"\n  live Gazebo binaries found: {gazebo_bins} (gzexe on PATH is gzip, not Gazebo)")
    print("  PARSER-ONLY evidence: no live Gazebo/simulator run was performed or is claimed.")

    summary = {
        "fixture": "tests/fixtures/sdf_scene/owned_offset_scene/model.sdf",
        "fixture_sha256": sdf_sha,
        "plate_world_translation_m": shift,
        "plate_world_translation_mm": [sdf.to_mm(v) for v in shift],
        "independent_expected_m": expected,
        "transform_max_err_m": err_m,
        "dynamics_mass_kg": dyn_mass,
        "dynamics_links": [o["path"] for o in dyn],
        "diagnostic_codes": codes,
        "eligible": record["eligible"],
        "controls": controls,
        "gazebo_binaries": gazebo_bins,
        "live_gazebo_run": False,
        "failures": failures,
    }
    print("\nSUMMARY_JSON_BEGIN")
    print(json.dumps(summary, indent=2, sort_keys=True))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("RESULT:", "FAIL " + ",".join(failures) if failures else "PASS (parser-only; independent reviewer replay still required)")
    return 1 if failures else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--json-out", default="")
    args = parser.parse_args()
    raise SystemExit(main())
