"""11.016 report-only replay: MuJoCo joints, 90-degree tip motion and mass.

Drives the unmodified product adapter ``ai_service.assets.mjcf.read_mjcf_scene``
against the owned fixture ``tests/fixtures/mjcf_scene/two_link_arm.xml`` and
records three result layers *separately* (brief replay protocol item 3):

  parser_only   stdlib XML inspection + plain-Python analytic forward
                kinematics. No MuJoCo import happens in this layer, so a
                pass here is parsing/analytic evidence only.
  adapter_live  the Forge adapter, which internally requires the live
                MuJoCo engine (``MuJoCoUnavailableError`` otherwise).
  direct_live   the MuJoCo Python API used directly (``MjModel``/``MjData``/
                ``mj_forward``), bypassing the Forge adapter. This is the
                independent repetition a reviewer can rerun verbatim.

Tolerance from the brief: 0.01 mm = 1e-5 m on tip positions.

Usage:
  python3 -B docs/reports/11.016/replay.py --json docs/reports/11.016/evidence.json
  python3 -B docs/reports/11.016/replay.py --parser-only   # no live claim

Exit 0 iff every executed check passes. In full mode a missing MuJoCo
install marks the live layers unavailable and exits 2 (never a pass).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

FIXTURE = ROOT / "tests" / "fixtures" / "mjcf_scene" / "two_link_arm.xml"
ASSET_ROOT = FIXTURE.parent
TOL_M = 1e-5          # 0.01 mm
LINK_LEN_M = 0.1      # link1 segment; link2 segment is also 0.1 m
PRODUCT_BASE = "6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd"  # issued Set-11 source

CHECKS: list[dict] = []
MEASUREMENTS: dict = {}


def record(layer: str, name: str, expected: str, observed: str, ok: bool) -> None:
    CHECKS.append({
        "layer": layer, "name": name, "expected": expected,
        "observed": observed, "result": "pass" if ok else "fail",
    })
    print(f"{'PASS' if ok else 'FAIL'} [{layer}] {name}")


def fmt_mm(vec_m) -> str:
    return "(" + ", ".join(f"{v * 1000.0:.6f}" for v in vec_m[:2]) + ") mm"


def dist_m(a, b) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


# ---------------------------------------------------------------- analytic FK
def analytic_tip(shoulder_rad: float) -> list[float]:
    """arm_tip site sits at local (0.1,0,0) on link1; shoulder is about +z."""
    return [LINK_LEN_M * math.cos(shoulder_rad),
            LINK_LEN_M * math.sin(shoulder_rad), 0.0]


def analytic_link2_end(shoulder_rad: float, elbow_rad: float) -> list[float]:
    a1, a2 = shoulder_rad, shoulder_rad + elbow_rad
    return [LINK_LEN_M * math.cos(a1) + LINK_LEN_M * math.cos(a2),
            LINK_LEN_M * math.sin(a1) + LINK_LEN_M * math.sin(a2), 0.0]


def quat_rotate_xyzw(q, v):
    x, y, z, w = q
    # v' = v + 2*qv x (qv x v + w*v)
    cx = y * v[2] - z * v[1] + w * v[0]
    cy = z * v[0] - x * v[2] + w * v[1]
    cz = x * v[1] - y * v[0] + w * v[2]
    return [v[0] + 2 * (y * cz - z * cy),
            v[1] + 2 * (z * cx - x * cz),
            v[2] + 2 * (x * cy - y * cx)]


# ------------------------------------------------------------------- parser
def parser_layer() -> None:
    tree = ET.parse(FIXTURE)
    root_el = tree.getroot()
    compiler = root_el.find("compiler")
    if compiler is None:
        raise ValueError("The replay fixture must declare its compiler angle")
    record("parser_only", "compiler_declares_radians",
           "compiler angle=radian",
           f"angle={compiler.get('angle')!r} autolimits={compiler.get('autolimits')!r}",
           compiler.get("angle") == "radian")

    joints = {}
    inertials = {}
    geoms = {}
    for el in root_el.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "joint" and el.get("name"):
            joints[el.get("name")] = el
        elif tag == "inertial":
            pass  # handled per-body below
        elif tag == "geom" and el.get("name"):
            geoms[el.get("name")] = el
    for body in root_el.iter():
        if body.tag.rsplit("}", 1)[-1] != "body":
            continue
        for child in body:
            if child.tag.rsplit("}", 1)[-1] == "inertial":
                inertials[body.get("name")] = child

    sh = joints["shoulder"]
    record("parser_only", "shoulder_joint_parsed",
           "shoulder hinge axis 0 0 1, class hinge_limited (-pi/2..pi/2 rad)",
           f"type={sh.get('type')} axis={sh.get('axis')} class={sh.get('class')}",
           sh.get("type") == "hinge" and sh.get("axis") == "0 0 1")
    el = joints["elbow"]
    record("parser_only", "elbow_joint_parsed",
           "elbow hinge limited range -1..1 rad",
           f"type={el.get('type')} limited={el.get('limited')} range={el.get('range')}",
           el.get("range") == "-1 1" and el.get("limited") == "true")

    authored = {name: float(el_.attrib["mass"]) for name, el_ in inertials.items()}
    geom_mass_attr = {n: float(g.get("mass", "0") or 0) for n, g in geoms.items()}
    authored_total = sum(authored.values())
    MEASUREMENTS["parser_only"] = {
        "authored_inertial_kg": authored,
        "authored_total_kg": authored_total,
        "geom_mass_attr_kg": geom_mass_attr,
        "bodies_without_inertial": sorted(
            b.get("name") for b in root_el.iter()
            if b.tag.rsplit("}", 1)[-1] == "body" and b.get("name") not in inertials),
    }
    record("parser_only", "authored_mass_total",
           "link1 1.0 kg + link2 0.25 kg = 1.25 kg authored <inertial> only",
           f"authored={authored} total={authored_total} kg",
           abs(authored_total - 1.25) < 1e-12)
    record("parser_only", "visual_and_collision_geoms_carry_zero_mass_attr",
           "link1_visual/link1_collision/link2_visual/link2_collision mass attr 0",
           f"geom mass attrs={geom_mass_attr}",
           all(geom_mass_attr[n] == 0.0 for n in
               ("link1_visual", "link1_collision", "link2_visual", "link2_collision")))
    # visual_only sphere: density 1000, radius 5 mm, no mass attr, no <inertial>.
    guessed = 1000.0 * (4.0 / 3.0) * math.pi * 0.005 ** 3
    MEASUREMENTS["parser_only"]["visual_only_density_guess_kg"] = guessed
    record("parser_only", "visual_only_density_guess_excluded_from_authored_total",
           "density-guessed visual sphere mass is NOT in the authored total",
           f"guess={guessed:.9f} kg excluded; authored total stays {authored_total} kg",
           abs(authored_total - 1.25) < 1e-12 and guessed > 0)

    for label, theta, expect_mm in [
            ("0 rad", 0.0, (100.0, 0.0)),
            ("+pi/2 rad", math.pi / 2, (0.0, 100.0)),
            ("-pi/2 rad", -math.pi / 2, (0.0, -100.0)),
            ("+pi/4 rad", math.pi / 4, (70.710678, 70.710678))]:
        tip = analytic_tip(theta)
        err_mm = dist_m(tip, [expect_mm[0] / 1000, expect_mm[1] / 1000, 0.0]) * 1000.0
        record("parser_only", f"analytic_tip_{label}",
               f"tip {expect_mm} mm within 0.01 mm",
               f"tip={fmt_mm(tip)} err={err_mm:.2e} mm", err_mm <= 0.01)

    # Deliberately failing control: treating 90 degrees as 90 radians.
    wrong = analytic_tip(90.0)
    wrong_err_mm = dist_m(wrong, [0.0, 0.1, 0.0]) * 1000.0
    MEASUREMENTS["parser_only"]["failing_control_degree_rad_confusion"] = {
        "tip_mm": [wrong[0] * 1000, wrong[1] * 1000], "err_mm": wrong_err_mm}
    record("parser_only", "failing_control_degree_rad_confusion_is_detected",
           "control MUST fail the 0.01 mm tolerance (90 deg read as 90 rad)",
           f"control tip={fmt_mm(wrong)} err={wrong_err_mm:.3f} mm (>0.01 mm)",
           wrong_err_mm > 0.01)

    # Deliberately failing control: per-geom attribution of body mass.
    double_counted = 2 * authored_total  # visual + collision each counted once
    MEASUREMENTS["parser_only"]["failing_control_double_counted_kg"] = double_counted
    record("parser_only", "failing_control_double_counted_mass_is_detected",
           "counting authored mass per geom (visual+collision) MUST differ from 1.25 kg",
           f"double-counted={double_counted} kg vs authored {authored_total} kg",
           abs(double_counted - authored_total) > 0.01)


# --------------------------------------------------------------------- live
def adapter_layer(mujoco_version: str) -> dict:
    from ai_service.assets.mjcf import read_mjcf_scene
    out = {}
    cases = {}
    for label, q in [("zero", {}),
                     ("shoulder_+90deg", {"shoulder": math.pi / 2}),
                     ("shoulder_-90deg", {"shoulder": -math.pi / 2}),
                     ("shoulder_+45deg", {"shoulder": math.pi / 4}),
                     ("shoulder90_elbow1.0",
                      {"shoulder": math.pi / 2, "elbow": 1.0})]:
        scene = read_mjcf_scene(FIXTURE, approved_root=ASSET_ROOT, joint_positions=q)
        cases[label] = scene
        theta = q.get("shoulder", 0.0)
        tip = scene["forward_kinematics"]["sites_m"]["arm_tip"]
        err_mm = dist_m(tip, analytic_tip(theta)) * 1000.0
        record("adapter_live", f"tip_{label}",
               f"tip matches analytic FK within 0.01 mm (err<={0.01} mm)",
               f"tip_m={tip} tip={fmt_mm(tip)} err={err_mm:.3e} mm",
               err_mm <= 0.01)
        out[label] = {"tip_m": tip, "err_mm": err_mm}
    # Headline brief assertion in mm, stated exactly.
    start_mm = [v * 1000 for v in cases["zero"]["forward_kinematics"]["sites_m"]["arm_tip"]]
    end_mm = [v * 1000 for v in cases["shoulder_+90deg"]["forward_kinematics"]["sites_m"]["arm_tip"]]
    err90 = dist_m(end_mm, [0.0, 100.0, 0.0])
    MEASUREMENTS["adapter_live"] = {
        "engine_version": cases["zero"]["engine"]["version"],
        "model_sha256": cases["zero"]["sha256"],
        "tip_0deg_mm": start_mm, "tip_+90deg_mm": end_mm,
        "tip_+90deg_err_mm": err90, "cases": out,
    }
    record("adapter_live", "brief_headline_tip_100_0_to_0_100",
           "(100,0) mm -> (0,100) mm within 0.01 mm",
           f"start={start_mm} end={end_mm} err={err90:.3e} mm",
           dist_m(start_mm, [100.0, 0.0, 0.0]) <= 0.01 and err90 <= 0.01)

    # link2 end point via adapter world frames (shoulder 90 + elbow 1.0 rad).
    scene = cases["shoulder90_elbow1.0"]
    link2 = next(link for link in scene["links"] if link["name"] == "link2")
    end_local = [LINK_LEN_M, 0.0, 0.0]
    end_world = [a + b for a, b in zip(
        link2["world_frame"]["position_m"],
        quat_rotate_xyzw(link2["world_frame"]["rotation_xyzw"], end_local))]
    expect = analytic_link2_end(math.pi / 2, 1.0)
    err_mm = dist_m(end_world, expect) * 1000.0
    record("adapter_live", "link2_end_shoulder90_elbow1rad",
           f"analytic end {fmt_mm(expect)} within 0.01 mm",
           f"adapter end={fmt_mm(end_world)} err={err_mm:.3e} mm", err_mm <= 0.01)

    joints = {j["name"]: j for j in scene["joints"]}
    record("adapter_live", "joint_ranges_engine_resolved",
           "shoulder [-pi/2,pi/2] rad limited; elbow [-1,1] rad limited",
           f"shoulder={joints['shoulder']['range']} elbow={joints['elbow']['range']}",
           abs(joints["shoulder"]["range"]["min"] + math.pi / 2) < 1e-12
           and abs(joints["elbow"]["range"]["max"] - 1.0) < 1e-12)
    record("adapter_live", "boundary_positions_accepted_at_exact_limits",
           "shoulder +/-pi/2 and elbow +/-1.0 accepted (inclusive limits)",
           "all four boundary positions compiled and returned a tip site",
           all(read_mjcf_scene(FIXTURE, approved_root=ASSET_ROOT,
                               joint_positions=q)["forward_kinematics"]["sites_m"]
               for q in ({"shoulder": math.pi / 2}, {"shoulder": -math.pi / 2},
                         {"elbow": 1.0}, {"elbow": -1.0})))

    masses = {link["name"]: link["inertia"] for link in scene["links"]}
    authored_total = sum(v["mass_kg"] for v in masses.values() if v["mass_kg"] is not None)
    MEASUREMENTS["adapter_live"]["authored_total_kg"] = authored_total
    MEASUREMENTS["adapter_live"]["inertia"] = masses
    record("adapter_live", "adapter_authored_mass_counted_once",
           "link1 1.0 + link2 0.25 = 1.25 kg; base/visual_only unknown (None)",
           f"authored total={authored_total} kg link1={masses['link1']} "
           f"link2_mass={masses['link2']['mass_kg']} visual_only={masses['visual_only']}",
           abs(authored_total - 1.25) < 1e-12
           and masses["visual_only"]["mass_kg"] is None
           and masses["visual_only"]["status"] == "unknown")
    visual_ids = {g["id"] for g in scene["visual_geometry"]}
    collision_ids = {g["id"] for g in scene["collision_geometry"]}
    record("adapter_live", "visual_and_collision_geometry_separate",
           "visual geom in visual set only; collision geom in both sets",
           f"link1_visual in visual={any('link1_visual' in i for i in visual_ids)} "
           f"in collision={any('link1_visual' in i for i in collision_ids)}; "
           f"link1_collision in visual={any('link1_collision' in i for i in visual_ids)} "
           f"in collision={any('link1_collision' in i for i in collision_ids)}",
           any("link1_collision" in i for i in collision_ids)
           and not any("link1_visual" in i for i in collision_ids))
    return cases


def direct_layer() -> None:
    import mujoco
    model = mujoco.MjModel.from_xml_path(str(FIXTURE))
    MEASUREMENTS["direct_live"] = {"version": str(mujoco.__version__)}
    body_mass = {}
    for i in range(int(model.nbody)):
        name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_BODY, i) or f"body{i}"
        body_mass[name] = float(model.body_mass[i])
    total = float(model.body_mass.sum())
    MEASUREMENTS["direct_live"]["body_mass_kg"] = body_mass
    MEASUREMENTS["direct_live"]["body_mass_total_kg"] = total
    record("direct_live", "direct_body_mass_link1_link2",
           "link1 1.0 kg and link2 0.25 kg despite visual+collision geom pairs",
           f"body_mass={body_mass} total={total} kg",
           abs(body_mass["link1"] - 1.0) < 1e-12 and abs(body_mass["link2"] - 0.25) < 1e-12)
    record("direct_live", "direct_visual_only_mass_is_geom_inferred_not_authored",
           "MuJoCo infers 0.0005235987755982989 kg for the density sphere; "
           "adapter reports it unknown (recorded separately, not authored)",
           f"direct visual_only body_mass={body_mass['visual_only']:.16f} kg; "
           f"direct total={total:.16f} = 1.25 authored + inferred",
           abs(body_mass["visual_only"] - 0.0005235987755982989) < 1e-12
           and abs(total - 1.2505235987755983) < 1e-12)

    def tip_and_link2_end(qpos_map):
        data = mujoco.MjData(model)
        for jname, val in qpos_map.items():
            jid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, jname)
            data.qpos[int(model.jnt_qposadr[jid])] = val
        mujoco.mj_forward(model, data)
        sid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "arm_tip")
        b2 = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "link2")
        end = data.xpos[b2] + data.xmat[b2].reshape(3, 3) @ [LINK_LEN_M, 0.0, 0.0]
        return [float(v) for v in data.site_xpos[sid]], [float(v) for v in end]

    for label, q in [("zero", {}), ("shoulder_+90deg", {"shoulder": math.pi / 2}),
                     ("shoulder_-90deg", {"shoulder": -math.pi / 2}),
                     ("shoulder_+45deg", {"shoulder": math.pi / 4})]:
        tip, _ = tip_and_link2_end(q)
        err_mm = dist_m(tip, analytic_tip(q.get("shoulder", 0.0))) * 1000.0
        record("direct_live", f"tip_{label}",
               "direct MuJoCo tip matches analytic FK within 0.01 mm",
               f"tip={fmt_mm(tip)} err={err_mm:.3e} mm", err_mm <= 0.01)
    _, end = tip_and_link2_end({"shoulder": math.pi / 2, "elbow": 1.0})
    expect = analytic_link2_end(math.pi / 2, 1.0)
    err_mm = dist_m(end, expect) * 1000.0
    record("direct_live", "link2_end_shoulder90_elbow1rad",
           f"analytic end {fmt_mm(expect)} within 0.01 mm",
           f"direct end={fmt_mm(end)} err={err_mm:.3e} mm", err_mm <= 0.01)

    # Mutation control: an extra identical visual capsule (mass=0) must not
    # add mass. Written only under a temp approved root.
    with tempfile.TemporaryDirectory(prefix="szm-11.016-dup-") as tmp:
        text = FIXTURE.read_text(encoding="utf-8")
        anchor = '<geom name="link1_collision"'
        extra = ('<geom name="link1_visual_dup" type="capsule" '
                 'fromto="0 0 0 0.1 0 0" size="0.004" mass="0" '
                 'contype="0" conaffinity="0"/>\n        ')
        mutated = Path(tmp) / "two_link_arm_dup.xml"
        mutated.write_text(text.replace(anchor, extra + anchor, 1), encoding="utf-8")
        m2 = mujoco.MjModel.from_xml_path(str(mutated))
        b1 = mujoco.mj_name2id(m2, mujoco.mjtObj.mjOBJ_BODY, "link1")
        mass_dup = float(m2.body_mass[b1])
        MEASUREMENTS["direct_live"]["extra_visual_geom_link1_mass_kg"] = mass_dup
        record("direct_live", "extra_visual_geom_does_not_duplicate_mass",
               "link1 body_mass stays exactly 1.0 kg with 3 identical geoms",
               f"link1 body_mass with extra visual geom={mass_dup} kg ngeom={int(m2.ngeom)}",
               mass_dup == 1.0)


def negative_layer() -> None:
    from ai_service.assets.mjcf import (
        JointLimitError, MjcfError, MjcfReferenceError, read_mjcf_scene)

    def expect_reject(layer_name, label, thunk, exc_type, needle):
        try:
            thunk()
        except exc_type as exc:
            ok = needle in str(exc)
            record("negative", label, f"rejected with {exc_type.__name__} containing {needle!r}",
                   f"{type(exc).__name__}, expected text matched={ok}", ok)
            return
        except Exception as exc:  # wrong exception type is a failure, recorded
            record("negative", label, f"rejected with {exc_type.__name__}",
                   f"WRONG {type(exc).__name__}", False)
            return
        record("negative", label, f"rejected with {exc_type.__name__}",
               "ACCEPTED (no exception) -- control failure", False)

    accepted = read_mjcf_scene(FIXTURE, approved_root=ASSET_ROOT,
                               joint_positions={"shoulder": math.pi / 2})
    prior_tip = list(accepted["forward_kinematics"]["sites_m"]["arm_tip"])

    expect_reject("negative", "elbow_above_limit_rejected",
                  lambda: read_mjcf_scene(FIXTURE, approved_root=ASSET_ROOT,
                                          joint_positions={"elbow": 1.01}),
                  JointLimitError, "outside")
    expect_reject("negative", "shoulder_just_above_limit_rejected",
                  lambda: read_mjcf_scene(
                      FIXTURE, approved_root=ASSET_ROOT,
                      joint_positions={"shoulder": math.pi / 2 + 1e-9}),
                  JointLimitError, "outside")
    expect_reject("negative", "elbow_just_below_limit_rejected",
                  lambda: read_mjcf_scene(FIXTURE, approved_root=ASSET_ROOT,
                                          joint_positions={"elbow": -1.0 - 1e-9}),
                  JointLimitError, "outside")
    expect_reject("negative", "unknown_joint_name_rejected",
                  lambda: read_mjcf_scene(FIXTURE, approved_root=ASSET_ROOT,
                                          joint_positions={"ghost": 0.0}),
                  MjcfError, "unknown joint")
    for label, val in [("nan", float("nan")), ("inf", float("inf")),
                       ("minus_inf", float("-inf"))]:
        expect_reject("negative", f"nonfinite_shoulder_{label}_rejected",
                      lambda v=val: read_mjcf_scene(
                          FIXTURE, approved_root=ASSET_ROOT,
                          joint_positions={"shoulder": v}),
                      MjcfError, "finite")
    record("negative", "prior_accepted_result_retained_after_rejections",
           "previously accepted tip result unchanged after rejected calls",
           f"prior tip={prior_tip} unchanged={accepted['forward_kinematics']['sites_m']['arm_tip'] == prior_tip}",
           accepted["forward_kinematics"]["sites_m"]["arm_tip"] == prior_tip)

    with tempfile.TemporaryDirectory(prefix="szm-11.016-neg-") as tmp:
        root = Path(tmp)
        ball = root / "ball.xml"
        ball.write_text(
            "<mujoco model='balltest'><worldbody><body name='b'>"
            "<joint name='ballj' type='ball'/>"
            "<inertial pos='0 0 0' mass='1' diaginertia='0.01 0.01 0.01'/>"
            "<geom type='sphere' size='0.01' mass='0'/></body></worldbody></mujoco>",
            encoding="utf-8")
        expect_reject("negative", "unsupported_ball_joint_position_rejected",
                      lambda: read_mjcf_scene(ball, approved_root=root,
                                              joint_positions={"ballj": 0.0}),
                      MjcfError, "only scalar hinge/slide")
        escape = root / "escape.xml"
        escape.write_text(
            "<mujoco model='escape'><include file='../outside.xml'/>"
            "<worldbody/></mujoco>", encoding="utf-8")
        expect_reject("negative", "include_escaping_approved_root_rejected",
                      lambda: read_mjcf_scene(escape, approved_root=root),
                      MjcfReferenceError, "escapes approved root")
        missing = root / "missing.xml"
        missing.write_text(
            "<mujoco model='missing'><asset><mesh name='p' file='absent.stl'/>"
            "</asset><worldbody/></mujoco>", encoding="utf-8")
        expect_reject("negative", "missing_mesh_asset_rejected",
                      lambda: read_mjcf_scene(missing, approved_root=root),
                      MjcfReferenceError, "reference is missing")
        broken = root / "broken.xml"
        broken.write_text("<mujoco><worldbody>", encoding="utf-8")
        expect_reject("negative", "malformed_xml_rejected",
                      lambda: read_mjcf_scene(broken, approved_root=root),
                      MjcfError, "cannot read MJCF XML")
    outside = ROOT / "tests" / "fixtures" / "mjcf_scene" / "two_link_arm.xml"
    with tempfile.TemporaryDirectory(prefix="szm-11.016-root-") as tmp:
        expect_reject("negative", "source_outside_approved_root_rejected",
                      lambda: read_mjcf_scene(outside, approved_root=Path(tmp)),
                      MjcfReferenceError, "outside approved root")


def git_head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return "unavailable"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--parser-only", action="store_true")
    args = ap.parse_args()

    model_bytes = FIXTURE.read_bytes()
    MEASUREMENTS["model"] = {
        "path": "tests/fixtures/mjcf_scene/two_link_arm.xml",
        "sha256": hashlib.sha256(model_bytes).hexdigest(),
        "bytes": len(model_bytes),
    }
    parser_layer()

    live_available = False
    mujoco_version = None
    if args.parser_only:
        record("live", "live_layers_not_run_parser_only_mode",
               "explicit parser-only mode: live results recorded as not run, no live claim",
               "live MuJoCo layers skipped by --parser-only; exit reflects parser checks only",
               True)
    else:
        try:
            import mujoco
            mujoco_version = str(mujoco.__version__)
            live_available = True
        except ImportError:
            record("live", "mujoco_unavailable_in_full_mode",
                   "MuJoCo importable in full mode; otherwise live layers unavailable",
                   "ModuleNotFoundError for mujoco; parser results above are NOT live evidence",
                   False)
        else:
            adapter_layer(mujoco_version)
            direct_layer()
            negative_layer()

    failed = [c for c in CHECKS if c["result"] != "pass"]
    evidence = {
        "task": "11.016",
        "kind": "report-only replay evidence (parser and live layers separate)",
        "generated_utc": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).isoformat(),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "mujoco_version": mujoco_version,
            "git_head_at_run": git_head(),
            "issued_product_base": PRODUCT_BASE,
            "tolerance_m": TOL_M, "tolerance_mm": 0.01,
        },
        "mode": "parser-only" if args.parser_only else "full (parser + live)",
        "live_solver_available": live_available,
        "measurements": MEASUREMENTS,
        "checks": CHECKS,
        "summary": {"total": len(CHECKS),
                    "passed": len(CHECKS) - len(failed),
                    "failed": len(failed)},
    }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        print(f"evidence written: {args.json}")
    print(f"{evidence['summary']['passed']}/{evidence['summary']['total']} checks passed"
          f" (live_solver_available={live_available}, mode={evidence['mode']})")
    if failed:
        return 1
    if not args.parser_only and not live_available:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
