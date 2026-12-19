"""10.013 — qualify contact classification under transformed geometry.

Controls the ported classification core (cad_service/contact_classification.py,
ported from PR #85 ab6bd780f) on the real assembly specification:

  * the same named occurrence pair after translation and rotation;
  * the exact (OpenCascade) and mesh (manifold3d) responses independently,
    each labelled with its representation, method and approximate flag;
  * a report that retains pair IDs, transforms, revision, numeric tolerance
    and units;
  * the native src/Assembly/InterferenceChecker classification path, compiled
    and exercised here when a C++ toolchain is present.

Run from the product root with the project environment:

    python3 -B -m pytest -q tests/test_contact_classification.py

Exact-kernel tests skip (visibly) when cadquery/OCP cannot load on the host;
the mesh controls always run. The native test skips only when no C++ compiler
is available.
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest

from cad_service import main
from cad_service.contact_classification import (
    CLASSIFY_INTERSECTING,
    CLASSIFY_SEPARATED,
    CLASSIFY_TOUCHING,
    ClassificationInputError,
    LENGTH_UNIT,
    REPRESENTATION_EXACT,
    REPRESENTATION_MESH,
    VOLUME_UNIT,
    classify_assembly,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
TOLERANCE_MM = 0.01

CUBE_A = {"label": "cube-a", "spec": {"kind": "box", "length": 10, "width": 10, "height": 10}}


def two_cubes(spacing: float, *, b_rz: float = 0.0) -> dict:
    """Two 10 mm cubes on the x axis, centres `spacing` mm apart."""
    return {
        "kind": "assembly",
        "items": [
            dict(CUBE_A),
            {
                "label": "cube-b",
                "spec": {"kind": "box", "length": 10, "width": 10, "height": 10},
                "x": spacing,
                "rz": b_rz,
            },
        ],
    }


def only_row(report: dict) -> dict:
    rows = report["clashes"] or report["contacts"] or report["near_contacts"]
    assert report["pairs_tested"] == 1, report["pairs_tested"]
    assert not report["errors"], report["errors"]
    assert len(rows) == 1, rows
    return rows[0]


def state_of(report: dict) -> str:
    if report["clashes"]:
        return CLASSIFY_INTERSECTING
    if report["contacts"]:
        return CLASSIFY_TOUCHING
    if report["near_contacts"]:
        return CLASSIFY_SEPARATED
    raise AssertionError(f"no classified pair in {report}")


# ---------------------------------------------------------------------------
# Mesh path — always executed (the live fallback on hosts without OCP)
# ---------------------------------------------------------------------------

def test_cube_sweep_gap_touch_and_overlap():
    gap = classify_assembly(two_cubes(10.5), ids=["cube-a", "cube-b"],
                            tolerance_mm=TOLERANCE_MM)
    row = only_row(gap)
    assert row["classification"] == CLASSIFY_SEPARATED
    assert row["clearance_mm"] == pytest.approx(0.5, abs=1e-4)
    assert "overlap_volume_mm3" not in row

    touch = classify_assembly(two_cubes(10.0), ids=["cube-a", "cube-b"],
                              tolerance_mm=TOLERANCE_MM)
    row = only_row(touch)
    assert row["classification"] == CLASSIFY_TOUCHING
    assert row["distance_mm"] == pytest.approx(0.0, abs=1e-4)

    overlap = classify_assembly(two_cubes(9.5), ids=["cube-a", "cube-b"],
                                tolerance_mm=TOLERANCE_MM)
    row = only_row(overlap)
    assert row["classification"] == CLASSIFY_INTERSECTING
    assert row["overlap_volume_mm3"] == pytest.approx(50.0, abs=1e-3)
    assert overlap["clash_count"] == 1


def test_report_retains_pair_ids_transforms_units_and_tolerance():
    report = classify_assembly(two_cubes(9.5), ids=["cube-a", "cube-b"],
                               tolerance_mm=TOLERANCE_MM, revision=7)
    row = only_row(report)
    assert row["occurrence_id_i"] == "cube-a"
    assert row["occurrence_id_j"] == "cube-b"
    assert row["label_i"] == "cube-a"
    assert row["label_j"] == "cube-b"
    assert row["revision"] == 7
    assert row["transform_i"][0][3] == pytest.approx(0.0)
    assert row["transform_j"][0][3] == pytest.approx(9.5)
    assert row["tolerance_mm"] == TOLERANCE_MM
    assert row["units"] == {"length": LENGTH_UNIT, "volume": VOLUME_UNIT}
    assert row["geometry_representation"] in (REPRESENTATION_EXACT, REPRESENTATION_MESH)
    assert set(row["responses"]) == {"exact", "mesh"}
    for response in row["responses"].values():
        assert "available" in response
        if response["available"]:
            assert response["representation"] in (REPRESENTATION_EXACT, REPRESENTATION_MESH)
            assert isinstance(response["approximate"], bool)
    assert report["units"] == {"length": LENGTH_UNIT, "volume": VOLUME_UNIT}
    assert report["tolerance_mm"] == TOLERANCE_MM
    assert report["revision"] == 7


def test_same_pair_after_common_translation_and_rotation():
    """One rigid world motion of the whole pair must not change the verdict."""
    theta = math.radians(30.0)
    tx, ty, tz = 120.0, -40.0, 25.0

    def moved(spacing: float) -> dict:
        def place(item: dict) -> dict:
            x, y = float(item.get("x", 0.0)), float(item.get("y", 0.0))
            out = dict(item)
            out["x"] = x * math.cos(theta) - y * math.sin(theta) + tx
            out["y"] = x * math.sin(theta) + y * math.cos(theta) + ty
            out["z"] = float(item.get("z", 0.0)) + tz
            out["rz"] = float(item.get("rz", 0.0)) + 30.0
            return out

        spec = two_cubes(spacing)
        return {"kind": "assembly", "items": [place(it) for it in spec["items"]]}

    for spacing, expected_state in ((10.5, CLASSIFY_SEPARATED),
                                    (10.0, CLASSIFY_TOUCHING),
                                    (9.5, CLASSIFY_INTERSECTING)):
        before = classify_assembly(two_cubes(spacing), ids=["cube-a", "cube-b"],
                                   tolerance_mm=TOLERANCE_MM)
        after = classify_assembly(moved(spacing), ids=["cube-a", "cube-b"],
                                  tolerance_mm=TOLERANCE_MM)
        assert state_of(before) == expected_state
        assert state_of(after) == expected_state
        row_before, row_after = only_row(before), only_row(after)
        assert row_after["occurrence_id_i"] == row_before["occurrence_id_i"]
        assert row_after["occurrence_id_j"] == row_before["occurrence_id_j"]
        assert row_after["distance_mm"] == pytest.approx(row_before["distance_mm"], abs=1e-4)
        if expected_state == CLASSIFY_INTERSECTING:
            assert row_after["overlap_volume_mm3"] == pytest.approx(
                row_before["overlap_volume_mm3"], abs=1e-3
            )


def test_rotated_cube_approach_matches_analytic_gap():
    """Cube B rotated 45 deg about z: gap = spacing - 5 - 5*sqrt(2)."""
    half_diag = 5.0 * math.sqrt(2.0)

    separated = classify_assembly(two_cubes(5.0 + half_diag + 0.5, b_rz=45.0),
                                  ids=["cube-a", "cube-b"], tolerance_mm=TOLERANCE_MM)
    row = only_row(separated)
    assert row["classification"] == CLASSIFY_SEPARATED
    assert row["clearance_mm"] == pytest.approx(0.5, abs=1e-4)

    touching = classify_assembly(two_cubes(5.0 + half_diag, b_rz=45.0),
                                 ids=["cube-a", "cube-b"], tolerance_mm=TOLERANCE_MM)
    row = only_row(touching)
    assert row["classification"] == CLASSIFY_TOUCHING
    assert row["distance_mm"] == pytest.approx(0.0, abs=1e-4)

    overlap = classify_assembly(two_cubes(5.0 + half_diag - 0.5, b_rz=45.0),
                                ids=["cube-a", "cube-b"], tolerance_mm=TOLERANCE_MM)
    row = only_row(overlap)
    assert row["classification"] == CLASSIFY_INTERSECTING
    assert row["overlap_volume_mm3"] > 0.0


def test_clearance_hole_nominal_and_offset():
    def inspect(bolt_x: float) -> dict:
        return classify_assembly(
            {
                "kind": "assembly",
                "items": [
                    {"id": "hole-plate", "label": "9 mm bore",
                     "spec": {"kind": "tube", "outer_radius": 10,
                              "inner_radius": 4.5, "height": 10}},
                    {"id": "bolt", "label": "8 mm bolt", "x": bolt_x,
                     "spec": {"kind": "cylinder", "radius": 4, "height": 10}},
                ],
            },
            tolerance_mm=TOLERANCE_MM,
            search_length_mm=2.0,
        )

    centered = only_row(inspect(0.0))
    assert centered["classification"] == CLASSIFY_SEPARATED
    # Tessellated 64-gon cylinders: within 0.08 mm of the analytic 0.5 mm.
    assert centered["clearance_mm"] == pytest.approx(0.5, abs=0.08)

    offset = only_row(inspect(1.0))
    assert offset["classification"] == CLASSIFY_INTERSECTING
    assert offset["overlap_volume_mm3"] > 0.0


def test_tolerance_boundary_touching_vs_separated():
    within = classify_assembly(two_cubes(10.005), ids=["cube-a", "cube-b"],
                               tolerance_mm=TOLERANCE_MM)
    assert state_of(within) == CLASSIFY_TOUCHING
    beyond = classify_assembly(two_cubes(10.02), ids=["cube-a", "cube-b"],
                               tolerance_mm=TOLERANCE_MM)
    assert state_of(beyond) == CLASSIFY_SEPARATED


def test_swapped_pair_preserves_classification_and_volume():
    forward = classify_assembly(two_cubes(9.5), ids=["cube-a", "cube-b"],
                                tolerance_mm=TOLERANCE_MM)
    swapped_spec = two_cubes(9.5)
    swapped_spec["items"].reverse()
    swapped = classify_assembly(swapped_spec, ids=["cube-b", "cube-a"],
                                tolerance_mm=TOLERANCE_MM)
    row_f, row_s = only_row(forward), only_row(swapped)
    assert row_f["classification"] == row_s["classification"] == CLASSIFY_INTERSECTING
    assert row_s["overlap_volume_mm3"] == pytest.approx(
        row_f["overlap_volume_mm3"], abs=1e-6
    )
    assert row_s["occurrence_id_i"] == "cube-b"
    assert row_s["occurrence_id_j"] == "cube-a"


def test_aabb_broad_phase_prunes_distant_pairs():
    report = classify_assembly(two_cubes(60.0), ids=["cube-a", "cube-b"],
                               tolerance_mm=TOLERANCE_MM, search_length_mm=5.0)
    assert report["pairs_tested"] == 0
    assert report["clashes"] == []
    assert report["contacts"] == []
    assert report["near_contacts"] == []
    # ...while the same pair inside the search length is reported.
    near = classify_assembly(two_cubes(12.0), ids=["cube-a", "cube-b"],
                             tolerance_mm=TOLERANCE_MM, search_length_mm=5.0)
    assert near["pairs_tested"] == 1
    assert state_of(near) == CLASSIFY_SEPARATED


def test_rejected_input_is_visible_and_prior_result_survives():
    before = classify_assembly(two_cubes(9.5), ids=["cube-a", "cube-b"],
                               tolerance_mm=TOLERANCE_MM)
    snapshot = json.dumps(before, sort_keys=True)

    with pytest.raises(ClassificationInputError):
        classify_assembly(two_cubes(9.5), ids=["cube-a", "cube-b"], tolerance_mm=0.0)
    with pytest.raises(ClassificationInputError):
        classify_assembly(two_cubes(9.5), ids=["cube-a", "cube-b"], tolerance_mm=5.0)
    with pytest.raises(ClassificationInputError):
        classify_assembly(two_cubes(9.5), ids=["cube-a", "cube-b"],
                          search_length_mm=600.0)
    with pytest.raises(ClassificationInputError):
        classify_assembly(two_cubes(9.5), ids=["cube-a", "cube-b"],
                          mate_rules=[("cube-a", "missing-occurrence")])
    with pytest.raises(ClassificationInputError):
        classify_assembly(two_cubes(9.5), ids=["cube-a"])
    # A rejected input must not corrupt the previously computed result.
    after = classify_assembly(two_cubes(9.5), ids=["cube-a", "cube-b"],
                              tolerance_mm=TOLERANCE_MM)
    assert json.dumps(after, sort_keys=True) == snapshot


def test_mesh_response_is_labelled_approximate():
    row = only_row(classify_assembly(two_cubes(10.5), ids=["cube-a", "cube-b"],
                                     tolerance_mm=TOLERANCE_MM))
    mesh = row["responses"]["mesh"]
    assert mesh["available"] is True
    assert mesh["representation"] == REPRESENTATION_MESH
    assert mesh["approximate"] is True
    assert mesh["method"]
    assert mesh["distance_mm"] == pytest.approx(0.5, abs=1e-4)
    if row["geometry_representation"] == REPRESENTATION_MESH:
        assert row["approximate"] is True


@pytest.mark.skipif(
    main.STEP_CAPABLE,
    reason="exact kernel active on this host; exact assertions live in the "
           "skipif-not-STEP_CAPABLE tests",
)
def test_exact_unavailable_reason_stays_visible():
    report = classify_assembly(two_cubes(9.5), ids=["cube-a", "cube-b"],
                               tolerance_mm=TOLERANCE_MM)
    assert report["geometry_representation"] == REPRESENTATION_MESH
    assert report["responses_available"]["exact"] is False
    assert report["exact_unavailable_reason"]
    row = only_row(report)
    exact = row["responses"]["exact"]
    assert exact["available"] is False
    assert exact["reason"]


# ---------------------------------------------------------------------------
# Exact path — executed when cadquery/OCP loads (skipped visibly otherwise)
# ---------------------------------------------------------------------------

requires_exact = pytest.mark.skipif(
    not main.STEP_CAPABLE,
    reason="cadquery/OCP unavailable on this host (libGL.so.1 missing); "
           "exact response cannot be executed here",
)


@requires_exact
def test_exact_response_runs_independently_and_agrees_with_mesh():
    for spacing, expected in ((10.5, CLASSIFY_SEPARATED),
                              (10.0, CLASSIFY_TOUCHING),
                              (9.5, CLASSIFY_INTERSECTING)):
        report = classify_assembly(two_cubes(spacing), ids=["cube-a", "cube-b"],
                                   tolerance_mm=TOLERANCE_MM)
        row = only_row(report)
        exact, mesh = row["responses"]["exact"], row["responses"]["mesh"]
        assert exact["available"] is True
        assert exact["representation"] == REPRESENTATION_EXACT
        assert exact["approximate"] is False
        assert mesh["available"] is True
        # Both responses were computed independently and agree on the state.
        assert row["geometry_representation"] == REPRESENTATION_EXACT
        assert row["approximate"] is False
        assert exact["distance_mm"] == pytest.approx(mesh["distance_mm"], abs=1e-4)
        assert exact["overlap_volume_mm3"] == pytest.approx(
            mesh["overlap_volume_mm3"], abs=1e-3
        )
        if expected == CLASSIFY_INTERSECTING:
            assert exact["overlap_volume_mm3"] == pytest.approx(50.0, abs=1e-6)
        if expected == CLASSIFY_SEPARATED:
            assert exact["distance_mm"] == pytest.approx(0.5, abs=1e-6)


@requires_exact
def test_exact_clearance_hole_and_offset_interference():
    def inspect(bolt_x: float) -> dict:
        return classify_assembly(
            {
                "kind": "assembly",
                "items": [
                    {"id": "hole-plate", "label": "9 mm bore",
                     "spec": {"kind": "tube", "outer_radius": 10,
                              "inner_radius": 4.5, "height": 10}},
                    {"id": "bolt", "label": "8 mm bolt", "x": bolt_x,
                     "spec": {"kind": "cylinder", "radius": 4, "height": 10}},
                ],
            },
            tolerance_mm=TOLERANCE_MM,
            search_length_mm=2.0,
        )

    centered = only_row(inspect(0.0))
    assert centered["classification"] == CLASSIFY_SEPARATED
    exact = centered["responses"]["exact"]
    assert exact["available"] is True
    assert exact["distance_mm"] == pytest.approx(0.5, abs=1e-6)

    offset = only_row(inspect(1.0))
    assert offset["classification"] == CLASSIFY_INTERSECTING
    assert offset["responses"]["exact"]["overlap_volume_mm3"] > 0.0


@requires_exact
def test_exact_pair_after_translation_and_rotation_still_agrees():
    theta = math.radians(30.0)
    spec = two_cubes(9.5)

    def place(item: dict) -> dict:
        x, y = float(item.get("x", 0.0)), float(item.get("y", 0.0))
        out = dict(item)
        out["x"] = x * math.cos(theta) - y * math.sin(theta)
        out["y"] = x * math.sin(theta) + y * math.cos(theta)
        out["rz"] = float(item.get("rz", 0.0)) + 30.0
        return out

    moved = {"kind": "assembly", "items": [place(it) for it in spec["items"]]}
    row = only_row(classify_assembly(moved, ids=["cube-a", "cube-b"],
                                     tolerance_mm=TOLERANCE_MM))
    assert row["classification"] == CLASSIFY_INTERSECTING
    assert row["responses"]["exact"]["overlap_volume_mm3"] == pytest.approx(50.0, abs=1e-3)
    assert row["responses"]["mesh"]["overlap_volume_mm3"] == pytest.approx(50.0, abs=1e-3)


# ---------------------------------------------------------------------------
# Native path — src/Assembly/InterferenceCheck.cpp, compiled from this test
# ---------------------------------------------------------------------------

NATIVE_HARNESS = r"""
#include "Assembly/InterferenceCheck.hpp"
#include "Geometry/SolidBody.hpp"
#include "Geometry/AABB.hpp"
#include <cstdio>
#include <cmath>
#include <memory>
#include <vector>

using namespace SZM::Assembly;
using SZM::Geometry::SolidBody;
using SZM::Geometry::Vector3;

static std::shared_ptr<SolidBody> MakeBox(double x0,double y0,double z0,
                                          double x1,double y1,double z1){
    auto b=std::make_shared<SolidBody>();
    Vector3 v[8]={{x0,y0,z0},{x1,y0,z0},{x1,y1,z0},{x0,y1,z0},
                  {x0,y0,z1},{x1,y0,z1},{x1,y1,z1},{x0,y1,z1}};
    auto f=[&](int i,int j,int k){ b->AddFace({v[i],v[j],v[k]}); };
    f(0,2,1); f(0,3,2); f(4,5,6); f(4,6,7); f(0,1,5); f(0,5,4);
    f(1,2,6); f(1,6,5); f(2,3,7); f(2,7,6); f(3,0,4); f(3,4,7);
    b->Stitch(1e-9);
    return b;
}
// Centred box, optional rotation about z through its centre; same corner
// order and winding as MakeBox so the shell stitches closed.
static std::shared_ptr<SolidBody> MakeBoxC(double cx,double cy,double cz,
                                           double hx,double hy,double hz,
                                           double rotZ_deg){
    const double th = rotZ_deg * M_PI / 180.0;
    const double c = std::cos(th), s = std::sin(th);
    const double lx[2]={-hx,hx}, ly[2]={-hy,hy}, lz[2]={-hz,hz};
    Vector3 v[8];
    for (int k=0;k<8;++k){
        const double x = lx[((k+1)&2)>>1];
        const double y = ly[(k&2)>>1];
        const double z = lz[(k>>2)&1];
        v[k] = {cx + x*c - y*s, cy + x*s + y*c, cz + z};
    }
    auto b=std::make_shared<SolidBody>();
    auto f=[&](int i,int j,int k){ b->AddFace({v[i],v[j],v[k]}); };
    f(0,2,1); f(0,3,2); f(4,5,6); f(4,6,7); f(0,1,5); f(0,5,4);
    f(1,2,6); f(1,6,5); f(2,3,7); f(2,7,6); f(3,0,4); f(3,4,7);
    b->Stitch(1e-9);
    return b;
}

static PartInstance Inst(uint32_t id, std::shared_ptr<SolidBody> g, bool withGeom){
    PartInstance p;
    p.InstanceID = id;
    p.Material = MaterialType::Metal;
    p.Geometry = withGeom ? g : nullptr;
    SZM::Geometry::AABB box;
    if (g) { for (auto& v : g->GetVertices()) box.Expand(v.position); }
    else { box.Min = {0,0,0}; box.Max = {1,1,1}; }
    p.BoundingBox = {box.Min.x, box.Min.y, box.Min.z, box.Max.x, box.Max.y, box.Max.z};
    return p;
}

static void Dump(const char* cfg, const ContactReport& rep){
    std::printf("REP cfg=%s repr=%s units=%s,%s tol=%.6e rows=%zu\n",
                cfg, rep.Representation.c_str(), rep.LengthUnit.c_str(),
                rep.VolumeUnit.c_str(), rep.Tolerance_m, rep.Rows.size());
    for (const auto& r : rep.Rows) {
        std::printf("ROW cfg=%s a=%u b=%u state=%s dist=%.9e approx=%d vol=",
                    cfg, r.PartA_ID, r.PartB_ID, ToString(r.State),
                    r.MinDistance_m, (int)r.DistanceApproximate);
        if (r.InterferenceVolume_m3.has_value())
            std::printf("%.9e", *r.InterferenceVolume_m3);
        else
            std::printf("na");
        std::printf(" method=%s tol=%.3e note=\"%s\"\n",
                    r.Method == DistanceMethod::TriangleMesh ? "triangle_mesh"
                                                             : "aabb",
                    r.Tolerance_m, r.VolumeNote.c_str());
    }
}

int main(){
    InterferenceChecker checker;
    const double tol = 1e-5;     // 0.01 mm
    const double search = 0.05;  // 50 mm

    for (double off : {0.0105, 0.0100, 0.0095}) {
        auto A = MakeBox(0,0,0, 0.01,0.01,0.01);
        auto B = MakeBox(off,0,0, off+0.01,0.01,0.01);
        char name[64];
        std::snprintf(name, sizeof name, "translated_%.4f", off);
        Dump(name, checker.ClassifyContacts({Inst(1,A,true), Inst(2,B,true)},
                                            tol, search));
    }
    {
        const double s = 0.01 + 0.005*std::sqrt(2.0) + 0.0005;
        auto A = MakeBoxC(0.005,0.005,0.005, 0.005,0.005,0.005, 0.0);
        auto B = MakeBoxC(s,0.005,0.005, 0.005,0.005,0.005, 45.0);
        Dump("rotated45", checker.ClassifyContacts({Inst(1,A,true), Inst(2,B,true)},
                                                   tol, search));
    }
    {
        auto A = MakeBox(0,0,0, 0.01,0.01,0.01);
        auto B = MakeBox(1.0,0,0, 1.01,0.01,0.01);
        Dump("far_pruned", checker.ClassifyContacts({Inst(1,A,true), Inst(2,B,true)},
                                                    tol, search));
    }
    {
        auto A = MakeBox(0,0,0, 0.01,0.01,0.01);
        PartInstance a = Inst(1, A, true);
        PartInstance b = Inst(2, A, false);
        b.BoundingBox = a.BoundingBox;
        Dump("missing_geometry",
             checker.ClassifyContacts({a, b}, tol, search));
    }
    try {
        checker.ClassifyContacts({}, 0.0, search);
        std::printf("REJ invalid_tolerance=no\n");
    } catch (const std::invalid_argument&) {
        std::printf("REJ invalid_tolerance=yes\n");
    }
    return 0;
}
"""

NATIVE_SOURCES = [
    "src/Assembly/InterferenceCheck.cpp",
    "src/Geometry/SolidBody.cpp",
    "src/Geometry/operations/BooleanOp.cpp",
    "src/Geometry/BRepQueries.cpp",
    "src/Geometry/AABB.cpp",
    "src/Geometry/TopologyValidator.cpp",
]


@pytest.mark.skipif(shutil.which("g++") is None,
                    reason="no g++ on this host; native classification not compiled")
def test_native_interference_checker_classifies_transformed_pairs(tmp_path):
    """Compile and exercise the scoped native checker from this suite."""
    harness = tmp_path / "contact_harness.cpp"
    harness.write_text(textwrap.dedent(NATIVE_HARNESS), encoding="utf-8")
    binary = tmp_path / "contact_harness"
    compile_cmd = [
        shutil.which("g++"), "-std=c++20", "-O1",
        "-I", str(REPO_ROOT / "src"),
        str(harness),
        *(str(REPO_ROOT / rel) for rel in NATIVE_SOURCES),
        "-o", str(binary),
    ]
    built = subprocess.run(compile_cmd, capture_output=True, text=True, timeout=300)
    assert built.returncode == 0, built.stderr[-4000:]

    ran = subprocess.run([str(binary)], capture_output=True, text=True, timeout=120)
    assert ran.returncode == 0, ran.stderr

    reps: dict[str, dict] = {}
    rows: dict[str, list[dict]] = {}
    rejections: dict[str, str] = {}
    for line in ran.stdout.splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "REP":
            fields = dict(p.split("=", 1) for p in parts[1:])
            reps[fields["cfg"]] = fields
        elif parts[0] == "ROW":
            fields = {}
            for token in parts[1:]:
                if "=" in token:
                    key, value = token.split("=", 1)
                    fields[key] = value.strip('"')
            rows.setdefault(fields["cfg"], []).append(fields)
        elif parts[0] == "REJ":
            key, value = parts[1].split("=", 1)
            rejections[key] = value

    # Report metadata: representation, units and the applied tolerance.
    for cfg, rep in reps.items():
        assert rep["repr"] == "triangle_mesh_solid"
        assert rep["units"] == "m,m3"
        assert float(rep["tol"]) == pytest.approx(1e-5, rel=1e-12)

    # Same named pair (IDs 1, 2) after translation: 0.5 mm gap, touch, overlap.
    gap = rows["translated_0.0105"][0]
    assert (gap["a"], gap["b"]) == ("1", "2")
    assert gap["state"] == "separated"
    assert float(gap["dist"]) == pytest.approx(5e-4, abs=1e-12)
    assert gap["approx"] == "0"
    assert gap["method"] == "triangle_mesh"
    assert float(gap["tol"]) == pytest.approx(1e-5, rel=1e-12)

    touch = rows["translated_0.0100"][0]
    assert touch["state"] == "touching"
    assert float(touch["dist"]) == pytest.approx(0.0, abs=1e-12)

    overlap = rows["translated_0.0095"][0]
    assert overlap["state"] == "intersecting"
    # Boolean common solid currently yields an open shell: the volume stays
    # visibly unavailable instead of being guessed.
    assert overlap["vol"] == "na"
    assert overlap["note"]

    # Same pair after a 45 deg rotation of B: analytic gap 0.5 mm.
    rotated = rows["rotated45"][0]
    assert (rotated["a"], rotated["b"]) == ("1", "2")
    assert rotated["state"] == "separated"
    assert float(rotated["dist"]) == pytest.approx(5e-4, abs=1e-12)

    # AABB broad phase prunes the far pair; missing geometry stays visible.
    assert reps["far_pruned"]["rows"] == "0"
    assert "far_pruned" not in rows
    missing = rows["missing_geometry"][0]
    assert missing["state"] == "indeterminate"
    assert missing["approx"] == "1"
    assert missing["method"] == "aabb"
    assert missing["note"]

    assert rejections.get("invalid_tolerance") == "yes"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
