#!/usr/bin/env python3
"""SZM Forge 1.011 — datum hole adapter check (design evidence, not product code).

Maps the submitted PlateSpec/PlateHistory payload (PR #37 @ a9474cdcc) onto the
product ExtrusionSpec / sketch_ref / feature_id / revision contract (PR #48 @
86967f4b9) and back, without changing either model. The conversion functions
below ARE the proposed adapter; they are pure dict transforms and import
neither service.

Modes
-----
  convert    --direction plate2extrusion|extrusion2plate --in P --out P
                    [--document-id UUID] [--revision N] [--sidecar P]
  validate   --model 37|48 --worktree PATH payload.json
                    exit 0 = payload valid under that model, 1 = invalid
  storeprobe --model 37|48 --worktree PATH
                    revision/invalidation/conflict behaviour of one store
  control    --wt37 PATH --wt48 PATH [--payloads DIR]
                    runs the full evidence suite; exit 0 iff every expectation
                    in report.md holds

Run inside a venv carrying each PR's cad_service/requirements.txt pins
(cadquery import is expected to fail here: no libGL.so.1).
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import uuid
from pathlib import Path

# --------------------------------------------------------------------------- #
# Shared constants (documented in adapter.md)                                  #
# --------------------------------------------------------------------------- #

# Deterministic namespace for minting product feature_ids from #37 string ids.
PLATE_NAMESPACE = uuid.uuid5(
    uuid.NAMESPACE_URL,
    "https://github.com/Enigmaticzain/szm_forge/blob/main/agent_plans/sets/1/1.011.md",
)

# Bore-centring tolerance; mirrors plate.py measure_bore(abs_tol=1e-6 mm).
CENTER_TOL_MM = 1e-6

# Geometry-control tolerance for the tessellated builds (mm^3).
VOLUME_TOL_MM3 = 0.5


class AdapterError(Exception):
    """A structured refusal: the payload has no faithful representation."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    def payload(self) -> dict:
        return {"error": self.code, "message": self.message, "adapter": "1.011"}


# --------------------------------------------------------------------------- #
# Helpers                                                                      #
# --------------------------------------------------------------------------- #

def _rectangle(points: list) -> tuple[list[list[float]], tuple[float, float, float, float]]:
    """Return canonical CCW 4-corner rectangle or raise AdapterError."""
    if len(points) < 4:
        raise AdapterError("non_rectangular_profile", "profile needs 4 corners")
    corners = [(float(p[0]), float(p[1])) for p in points]
    if any(len(p) != 2 for p in points):
        raise AdapterError("non_rectangular_profile", "profile points are 2D [x, y] mm")
    xs, ys = sorted({c[0] for c in corners}), sorted({c[1] for c in corners})
    if len(xs) != 2 or len(ys) != 2:
        raise AdapterError("non_rectangular_profile", "profile is not an axis-aligned rectangle")
    # Every corner must be one of the 4 rectangle vertices (no extra vertices).
    expected = {(x, y) for x in xs for y in ys}
    if set(corners) != expected or len(corners) != 4:
        raise AdapterError(
            "non_rectangular_profile",
            "profile must be exactly the 4 distinct rectangle corners (mm)",
        )
    x0, x1, y0, y1 = xs[0], xs[1], ys[0], ys[1]
    if not (x1 > x0 and y1 > y0):
        raise AdapterError("non_rectangular_profile", "degenerate rectangle")
    ordered = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    return ordered, (x0, y0, x1, y1)


def _center_of(bounds: tuple[float, float, float, float]) -> list[float]:
    x0, y0, x1, y1 = bounds
    return [(x0 + x1) / 2.0, (y0 + y1) / 2.0]


# --------------------------------------------------------------------------- #
# Direction A: PlateSpec/PlateHistory (#37) -> ExtrusionSpec (#48)             #
# --------------------------------------------------------------------------- #

def plate_to_extrusion(
    plate: dict,
    document_id: str,
    revision: int,
) -> tuple[dict, dict]:
    """Convert a validated #37 plate payload to a #48 ExtrusionSpec payload.

    Returns (extrusion_payload, sidecar). The sidecar carries every identity or
    reference the product model cannot express; it is adapter-local state, not
    part of either model.
    """
    if plate.get("kind") != "plate":
        raise AdapterError("not_a_plate", f"expected kind=plate, got {plate.get('kind')!r}")
    try:
        uuid.UUID(str(document_id))
    except (ValueError, TypeError) as exc:
        raise AdapterError("bad_document_id", f"sketch_ref.document_id must be a UUID: {exc}") from exc
    if not isinstance(revision, int) or revision < 1:
        raise AdapterError("bad_revision", "sketch_ref.revision must be an int >= 1")

    sketch = plate.get("extrusion") or {}
    history = plate.get("history") or {}
    if sketch.get("kind") != "sketch":
        raise AdapterError("bad_extrusion", "plate.extrusion must be a sketch")
    if sketch.get("holes"):
        raise AdapterError(
            "drilled_source_sketch",
            "#37 requires an undrilled source sketch; holes live in history only",
        )
    points, bounds = _rectangle(sketch.get("points") or [])
    height = float(sketch.get("height", 0.0))
    if not (height > 0 and math.isfinite(height)):
        raise AdapterError("bad_height", "plate.extrusion.height must be > 0 mm")

    extrusion_id = history.get("extrusion_id")
    if not isinstance(extrusion_id, str) or not (
        1 <= len(extrusion_id) <= 64 and all(c.isalnum() or c in "_:-" for c in extrusion_id)
    ):
        raise AdapterError("bad_feature_id", "history.extrusion_id must match ^[a-zA-Z0-9_:-]{1,64}$")

    features = history.get("features") or []
    if len(features) > 2:
        raise AdapterError("too_many_features", "PlateHistory supports at most 2 features")
    known = {extrusion_id: "extrusion"}
    kinds_seen: dict[str, str] = {}
    for feature in features:
        fid, kind = feature.get("id"), feature.get("kind")
        if fid in known:
            raise AdapterError("duplicate_feature_id", f"duplicate feature ID: {fid}")
        if kind in kinds_seen.values():
            raise AdapterError("duplicate_feature_kind", f"only one {kind} per plate is supported")
        known[fid] = kind
        kinds_seen[fid] = kind

    datum = next((f for f in features if f.get("kind") == "center_datum"), None)
    hole = next((f for f in features if f.get("kind") == "hole"), None)

    holes_out: list[dict] = []
    sidecar: dict = {
        "source_model": "#37 PlateSpec @ a9474cdcc",
        "target_model": "#48 ExtrusionSpec @ 86967f4b9",
        "extrusion_id_str": extrusion_id,
        "minted_feature_id": str(uuid.uuid5(PLATE_NAMESPACE, extrusion_id)),
        "dropped_identities": [],
        "notes": [],
    }

    if hole is not None:
        inputs = hole.get("inputs") or []
        if len(inputs) != 2:
            raise AdapterError("bad_hole_inputs", "hole.inputs must be [extrusion, datum]")
        if inputs[0] != extrusion_id:
            raise AdapterError("bad_hole_inputs", f"hole target {inputs[0]!r} is not the extrusion")
        if datum is None or inputs[1] != datum.get("id"):
            raise AdapterError(
                "unresolved_datum",
                f"hole support {inputs[1]!r} is not a resolvable center_datum in this history",
            )
        # #37 semantics: the datum resolves to the live solid midplane centre,
        # which for a prismatic rectangle extrusion is the profile centre.
        center = _center_of(bounds)
        diameter = float(hole.get("diameter_mm", 0.0))
        if not (diameter > 0 and math.isfinite(diameter)):
            raise AdapterError("bad_diameter", "hole.diameter_mm must be > 0 mm")
        width, depth = bounds[2] - bounds[0], bounds[3] - bounds[1]
        if diameter >= min(width, depth):
            raise AdapterError(
                "hole_consumes_plate",
                f"diameter {diameter} mm must leave material on every side of "
                f"{width}x{depth} mm",
            )
        if hole.get("extent") != "through_all":
            raise AdapterError("unsupported_extent", "only extent=through_all exists in #37")
        if hole.get("suppressed"):
            sidecar["notes"].append(
                f"hole {hole['id']} is suppressed in #37; the product payload omits "
                "it from profile.holes (suppression is expressed as absence)"
            )
        else:
            holes_out.append({"center": center, "radius": diameter / 2.0})
        sidecar["dropped_identities"].append(
            {"role": "hole", "id": hole["id"], "reason": "ExtrusionSpec has no per-feature id"}
        )

    if datum is not None:
        sidecar["dropped_identities"].append(
            {"role": "center_datum", "id": datum["id"],
             "reason": "ExtrusionSpec has no datum features; resolved to absolute centre"}
        )
    if hole is None and datum is not None:
        sidecar["notes"].append("lone center_datum has no product counterpart; dropped")

    profile = {"kind": "sketch", "points": points, "height": height, "closed": True}
    if holes_out:
        profile["holes"] = holes_out

    payload = {
        "kind": "extrusion",
        "feature_id": sidecar["minted_feature_id"],
        "sketch_ref": {"document_id": str(document_id), "revision": int(revision)},
        "profile": profile,
        "thickness": height,          # #48 builds from thickness, not profile.height
        "direction": "positive",      # #37 always extrudes +Z from z=0
        "suppressed": False,          # #37 has no extrusion-level suppression
    }
    sidecar["notes"].append(
        "sketch_ref.revision is reconstructed as the document revision at "
        "conversion time; #37 stores no pre-feature sketch snapshot"
    )
    return payload, sidecar


# --------------------------------------------------------------------------- #
# Direction B: ExtrusionSpec (#48) -> PlateSpec/PlateHistory (#37)             #
# --------------------------------------------------------------------------- #

def extrusion_to_plate(extrusion: dict) -> tuple[dict, dict]:
    """Convert a #48 ExtrusionSpec payload to a #37 PlateSpec payload.

    Raises AdapterError whenever the product payload has no faithful #37
    representation (direction, suppression, off-centre or multiple holes,
    non-rectangular profiles).
    """
    if extrusion.get("kind") != "extrusion":
        raise AdapterError("not_an_extrusion", f"expected kind=extrusion, got {extrusion.get('kind')!r}")

    direction = extrusion.get("direction", "positive")
    if direction != "positive":
        raise AdapterError(
            "unsupported_direction",
            f"direction={direction!r}: #37 has no direction field and always "
            "extrudes +Z over [0, height] mm; the solid would move",
        )
    if extrusion.get("suppressed"):
        raise AdapterError(
            "extrusion_suppressed_unrepresentable",
            "#37 has no extrusion-level suppression (only per-feature hole suppression)",
        )

    profile = extrusion.get("profile") or {}
    if profile.get("kind") != "sketch":
        raise AdapterError("bad_profile", "ExtrusionSpec.profile must be a sketch")
    points, bounds = _rectangle(profile.get("points") or [])

    thickness = float(extrusion.get("thickness", 0.0))
    if not (thickness > 0 and math.isfinite(thickness)):
        raise AdapterError("bad_thickness", "thickness must be > 0 mm")
    profile_height = float(profile.get("height", thickness))
    if not math.isclose(profile_height, thickness, rel_tol=0, abs_tol=CENTER_TOL_MM):
        # #48 builds with thickness; profile.height is a carried snapshot value.
        # #37 has only one depth number, so the ignored value must be flagged.
        pass  # recorded below as a warning, not a refusal

    holes = profile.get("holes") or []
    if len(holes) > 1:
        raise AdapterError(
            "too_many_holes",
            f"PlateHistory holds one hole (max 2 features incl. datum); got {len(holes)}",
        )

    feature_id = str(extrusion.get("feature_id", ""))
    try:
        uuid.UUID(feature_id)
    except (ValueError, TypeError) as exc:
        raise AdapterError(
            "bad_feature_id",
            f"ExtrusionSpec.feature_id must be a UUID string, got {feature_id!r}",
        ) from exc

    features: list[dict] = []
    sidecar: dict = {
        "source_model": "#48 ExtrusionSpec @ 86967f4b9",
        "target_model": "#37 PlateSpec @ a9474cdcc",
        "minted_extrusion_id": feature_id,
        "minted_ids": {},
        "notes": [],
    }

    if holes:
        hole = holes[0]
        center = [float(hole.get("center", [math.nan, math.nan])[0]),
                  float(hole.get("center", [math.nan, math.nan])[1])]
        radius = float(hole.get("radius", 0.0))
        if not (radius > 0 and math.isfinite(radius)):
            raise AdapterError("bad_radius", "hole.radius must be > 0 mm")
        expected = _center_of(bounds)
        shift = math.dist(center, expected)
        if shift > CENTER_TOL_MM:
            raise AdapterError(
                "offcenter_hole_unrepresentable",
                "PlateHistory pins the bore to the live bbox centre "
                f"(measure_bore abs_tol {CENTER_TOL_MM} mm); hole centre "
                f"({center[0]:g}, {center[1]:g}) mm is {shift:.6f} mm from the "
                f"profile centre ({expected[0]:g}, {expected[1]:g}) mm. The model "
                "has no field to carry the offset; dropping it would move the bore",
            )
        datum_id = str(uuid.uuid5(PLATE_NAMESPACE, f"{feature_id}/center-datum"))
        hole_id = str(uuid.uuid5(PLATE_NAMESPACE, f"{feature_id}/hole"))
        diameter = radius * 2.0
        width, depth = bounds[2] - bounds[0], bounds[3] - bounds[1]
        if diameter >= min(width, depth):
            raise AdapterError(
                "hole_consumes_plate",
                f"diameter {diameter:g} mm must leave material on every side",
            )
        # Consumer serialized before its support, mirroring the #37 fixture.
        features = [
            {"kind": "hole", "id": hole_id, "inputs": [feature_id, datum_id],
             "diameter_mm": diameter, "extent": "through_all", "suppressed": False},
            {"kind": "center_datum", "id": datum_id, "inputs": [feature_id]},
        ]
        sidecar["minted_ids"] = {"hole": hole_id, "center_datum": datum_id}
        sidecar["notes"].append(
            "sketch_ref dropped: #37 documents are self-contained, no pre-feature "
            "sketch snapshot exists"
        )

    if not math.isclose(profile_height, thickness, rel_tol=0, abs_tol=CENTER_TOL_MM):
        sidecar["notes"].append(
            f"profile.height={profile_height:g} mm differs from thickness="
            f"{thickness:g} mm; #48 builds from thickness, #37 only has height "
            "-> height=thickness, the snapshot value is dropped"
        )

    plate = {
        "kind": "plate",
        "extrusion": {"kind": "sketch", "points": points, "height": thickness},
        "history": {"extrusion_id": feature_id, "features": features},
    }
    return plate, sidecar


# --------------------------------------------------------------------------- #
# Model validation (one process = one cad_service import)                      #
# --------------------------------------------------------------------------- #

def _validate(model: str, worktree: str, payload_path: str) -> int:
    sys.path.insert(0, str(Path(worktree).resolve()))
    from pydantic import TypeAdapter, ValidationError

    from cad_service.main import Spec  # noqa: WPS433 - per-worktree import

    payload = json.loads(Path(payload_path).read_text())
    try:
        TypeAdapter(Spec).validate_python(payload)
    except ValidationError as exc:
        print(f"INVALID under #{model} Spec union ({len(exc.errors())} error(s)):")
        for error in exc.errors()[:6]:
            print(f"  - {'.'.join(str(p) for p in error['loc'])}: {error['msg']}")
        return 1
    print(f"VALID under #{model} Spec union")
    return 0


# --------------------------------------------------------------------------- #
# Store probe: revision, invalidation, conflict, kernel gate                   #
# --------------------------------------------------------------------------- #

def _store_probe(model: str, worktree: str) -> int:
    sys.path.insert(0, str(Path(worktree).resolve()))
    from fastapi.testclient import TestClient

    from cad_service import main
    from cad_service.documents import DocumentStore

    main.DOCUMENT_STORE = DocumentStore(worktree + "/.store-probe-documents")
    client = TestClient(main.app)
    out: dict = {"model": model}

    sketch = {"kind": "sketch", "points": [[0, 0], [100, 0], [100, 60], [0, 60]],
              "height": 6, **({"closed": True} if model == "48" else {})}
    created = client.post("/cad/documents", json={"name": "probe", "spec": sketch,
                                                  "density_kg_m3": 7850})
    out["create_status"] = created.status_code
    doc = created.json()
    doc_id, rev = doc["id"], doc["revision"]

    mesh1 = client.post(f"/cad/documents/{doc_id}/mesh?expected_revision={rev}")
    out["mesh_stamp_status"] = mesh1.status_code
    after_mesh = client.get(f"/cad/documents/{doc_id}").json()
    out["mesh_stamp"] = after_mesh.get("derived_mesh")

    if model == "37":
        plate = {
            "kind": "plate",
            "extrusion": {"kind": "sketch",
                          "points": [[0, 0], [100, 0], [100, 60], [0, 60]], "height": 6},
            "history": {"extrusion_id": "pad-7", "features": [
                {"kind": "hole", "id": "bore-A", "inputs": ["pad-7", "mid-4"],
                 "diameter_mm": 9.0, "extent": "through_all", "suppressed": False},
                {"kind": "center_datum", "id": "mid-4", "inputs": ["pad-7"]},
            ]},
        }
        edit = client.put(f"/cad/documents/{doc_id}",
                          json={"expected_revision": rev, "spec": plate})
    else:
        wide = dict(sketch, points=[[0, 0], [120, 0], [120, 60], [0, 60]])
        edit = client.put(f"/cad/documents/{doc_id}",
                          json={"expected_revision": rev, "spec": wide})
    out["edit_status"] = edit.status_code
    edited = edit.json()
    out["revision_before"] = rev
    out["revision_after"] = edited.get("revision")
    stamp_keys = ("derived_measurements", "derived_mesh") if model == "37" else \
                 ("derived_results", "derived_mesh")
    out["stamps_after_edit"] = {k: edited.get(k) for k in stamp_keys}
    out["write_audit_entries"] = len(edited.get("write_audit", []))

    stale = client.put(f"/cad/documents/{doc_id}",
                       json={"expected_revision": rev, "name": "stale-editor"})
    out["stale_put_status"] = stale.status_code
    out["stale_put_detail"] = stale.json().get("detail")
    out["revision_header"] = stale.headers.get("X-SZM-Document-Revision")

    # Kernel gates: both services must refuse, not fabricate geometry.
    if model == "37":
        measure = client.post(f"/cad/documents/{doc_id}/mass-properties?expected_revision=2")
        out["product_status"] = measure.status_code
        out["product_detail"] = str(measure.json().get("detail"))[:160]
        expected = {"create": 201, "mesh_stamp": 200, "edit": 200, "stale": 409,
                    "product": 503, "rev": (1, 2)}
    else:
        command = client.post(f"/cad/documents/{doc_id}/extrusion",
                              json={"expected_revision": 2, "thickness": 6})
        out["product_status"] = command.status_code
        out["product_detail"] = str(command.json().get("detail"))[:160]
        unchanged = client.get(f"/cad/documents/{doc_id}").json()
        out["store_unchanged_after_gate"] = unchanged["revision"] == 2
        expected = {"create": 201, "mesh_stamp": 200, "edit": 200, "stale": 409,
                    "product": 501, "rev": (1, 2)}

    ok = (
        out["create_status"] == expected["create"]
        and out["mesh_stamp_status"] == expected["mesh_stamp"]
        and out["edit_status"] == expected["edit"]
        and out["revision_before"] == expected["rev"][0]
        and out["revision_after"] == expected["rev"][1]
        and out["stale_put_status"] == expected["stale"]
        and out["product_status"] == expected["product"]
        and out["mesh_stamp"] is not None
        and out["mesh_stamp"].get("state") == "current"
        and all(s and s.get("state") == "invalidated_by_source_revision"
                and s.get("source_revision") is None
                for s in out["stamps_after_edit"].values())
        and out.get("store_unchanged_after_gate", True)
    )
    out["expectations_met"] = ok
    print(json.dumps(out, indent=2, default=str))
    return 0 if ok else 1


# --------------------------------------------------------------------------- #
# Geometry control: both payload encodings, built independently                #
# --------------------------------------------------------------------------- #

def _geometry_control(plate: dict, extrusion: dict) -> dict:
    from shapely.geometry import Point, Polygon
    import trimesh

    w = plate["extrusion"]["points"][1][0] - plate["extrusion"]["points"][0][0]
    h = plate["extrusion"]["points"][2][1] - plate["extrusion"]["points"][1][1]
    t = float(plate["extrusion"]["height"])
    radius = extrusion["profile"]["holes"][0]["radius"]
    center = extrusion["profile"]["holes"][0]["center"]

    analytic = w * h * t - math.pi * radius ** 2 * t

    # #37 construction: plain extrusion, then a cylindrical cut (as plate.py does).
    blank = trimesh.creation.box(extents=(w, h, t))
    cutter = trimesh.creation.cylinder(radius=radius, height=2 * max(w, h, t) + 10,
                                       sections=256)
    cutter.apply_translation([center[0] - w / 2, center[1] - h / 2, 0])
    built_37 = blank.difference(cutter, engine="manifold")

    # #48 construction: polygon-with-hole extruded in one step (as _cq_build does).
    shell = Polygon([(p[0] - w / 2, p[1] - h / 2) for p in extrusion["profile"]["points"]])
    bored = shell.difference(Point(*[c - origin for c, origin in
                                    zip(center, [w / 2, h / 2])]).buffer(radius, quad_segs=64))
    built_48 = trimesh.creation.extrude_polygon(bored, t)

    measured_37 = float(built_37.volume)
    measured_48 = float(built_48.volume)
    return {
        "analytic_mm3": analytic,
        "built_37_style_mm3": measured_37,
        "built_48_style_mm3": measured_48,
        "delta_37_mm3": measured_37 - analytic,
        "delta_48_mm3": measured_48 - analytic,
        "cross_delta_mm3": measured_37 - measured_48,
        "hole_center_mm": center,
        "hole_diameter_mm": radius * 2,
        "plate_mm": [w, h, t],
        "within_tolerance": all(
            abs(d) <= VOLUME_TOL_MM3
            for d in (measured_37 - analytic, measured_48 - analytic, measured_37 - measured_48)
        ),
    }


# --------------------------------------------------------------------------- #
# Control orchestrator                                                         #
# --------------------------------------------------------------------------- #

def _run(cmd: list[str], cwd: str | None = None) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def _control(wt37: str, wt48: str, payloads: Path) -> int:
    here = Path(__file__).resolve().parent
    evidence = here / "evidence"
    evidence.mkdir(exist_ok=True)
    results: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, ok, detail))

    plate_path = payloads / "plate_37.json"
    extrusion_path = payloads / "extrusion_48.json"
    plate = json.loads(plate_path.read_text())
    extrusion = json.loads(extrusion_path.read_text())

    # C1: the authored #37 payload is valid under its own model.
    code, out = _run([sys.executable, __file__, "validate", "--model", "37",
                      "--worktree", wt37, str(plate_path)])
    check("C1 plate payload valid under #37", code == 0, out.splitlines()[-1] if out else "")

    # C2: adapter output is valid under the product model.
    code, out = _run([sys.executable, __file__, "validate", "--model", "48",
                      "--worktree", wt48, str(extrusion_path)])
    check("C2 adapter output valid under #48", code == 0, out.splitlines()[-1] if out else "")

    # C3: round trip back to #37 stays valid and geometrically identical.
    roundtrip, _ = extrusion_to_plate(extrusion)
    rt_path = evidence / "roundtrip_plate_37.json"
    rt_path.write_text(json.dumps(roundtrip, indent=2))
    code, out = _run([sys.executable, __file__, "validate", "--model", "37",
                      "--worktree", wt37, str(rt_path)])
    same_geometry = (
        roundtrip["extrusion"]["points"] == plate["extrusion"]["points"]
        and roundtrip["extrusion"]["height"] == plate["extrusion"]["height"]
        and roundtrip["history"]["features"][0]["diameter_mm"]
        == plate["history"]["features"][0]["diameter_mm"]
    )
    check("C3 round-trip valid under #37 + geometry preserved",
          code == 0 and same_geometry,
          out.splitlines()[-1] if out else "")

    # C4: both encodings measure the same solid, within tolerance.
    geo = _geometry_control(plate, extrusion)
    check("C4 geometry equivalence within 0.5 mm^3", geo["within_tolerance"],
          json.dumps({k: round(v, 6) if isinstance(v, float) else v
                      for k, v in geo.items() if k != "within_tolerance"}))

    # F1: raw payload exchange fails both ways (why an adapter is required).
    code, out = _run([sys.executable, __file__, "validate", "--model", "48",
                      "--worktree", wt48, str(plate_path)])
    check("F1a plate payload rejected by #48", code == 1)
    code, out = _run([sys.executable, __file__, "validate", "--model", "37",
                      "--worktree", wt37, str(extrusion_path)])
    check("F1b extrusion payload rejected by #37", code == 1)

    # F2: #37 string ids are not product feature_ids.
    bad = dict(extrusion, feature_id="pad-7")
    bad_path = evidence / "string_feature_id_invalid.json"
    bad_path.write_text(json.dumps(bad))
    code, out = _run([sys.executable, __file__, "validate", "--model", "48",
                      "--worktree", wt48, str(bad_path)])
    check("F2 string feature_id rejected by #48", code == 1)

    # F3: direction and suppression have no #37 representation.
    for name, mutate in (
        ("F3a direction=negative refused", lambda s: dict(s, direction="negative")),
        ("F3b suppressed extrusion refused", lambda s: dict(s, suppressed=True)),
    ):
        try:
            extrusion_to_plate(mutate(extrusion))
            check(name, False, "converted but must refuse")
        except AdapterError as exc:
            check(name, True, f"{exc.code}: {exc.message[:90]}")

    # F4: off-centre hole refused with a quantified shift.
    off = json.loads(json.dumps(extrusion))
    off["profile"]["holes"][0]["center"] = [20.0, 15.0]
    try:
        extrusion_to_plate(off)
        check("F4 off-centre hole refused", False, "converted but must refuse")
    except AdapterError as exc:
        check("F4 off-centre hole refused", exc.code == "offcenter_hole_unrepresentable",
              f"{exc.code}: {exc.message[:120]}")

    # S1/S2: store behaviour probes, one process per cad_service.
    code, out = _run([sys.executable, __file__, "storeprobe", "--model", "37",
                      "--worktree", wt37])
    check("S1 #37 store: revision CAS + invalidation + 503 kernel gate", code == 0,
          "ok" if code == 0 else out[-400:])
    (evidence / "store_37.json").write_text(out)
    code, out = _run([sys.executable, __file__, "storeprobe", "--model", "48",
                      "--worktree", wt48])
    check("S2 #48 store: revision CAS + invalidation + 501 kernel gate", code == 0,
          "ok" if code == 0 else out[-400:])
    (evidence / "store_48.json").write_text(out)

    width = max(len(name) for name, _, _ in results)
    failed = 0
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name.ljust(width)}  {detail}")
        failed += 0 if ok else 1
    print(f"\n{len(results) - failed}/{len(results)} expectations met")
    (evidence / "control_results.json").write_text(
        json.dumps({"results": [{"name": n, "ok": o, "detail": d} for n, o, d in results],
                    "geometry": geo}, indent=2))
    return 0 if failed == 0 else 1


# --------------------------------------------------------------------------- #

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)

    p_conv = sub.add_parser("convert")
    p_conv.add_argument("--direction", required=True,
                        choices=["plate2extrusion", "extrusion2plate"])
    p_conv.add_argument("--in", dest="inp", required=True)
    p_conv.add_argument("--out", required=True)
    p_conv.add_argument("--document-id", default="6f9a1c44-0e2b-4d57-8a13-9c0f2b7e5d11")
    p_conv.add_argument("--revision", type=int, default=1)
    p_conv.add_argument("--sidecar")

    p_val = sub.add_parser("validate")
    p_val.add_argument("--model", required=True, choices=["37", "48"])
    p_val.add_argument("--worktree", required=True)
    p_val.add_argument("payload")

    p_store = sub.add_parser("storeprobe")
    p_store.add_argument("--model", required=True, choices=["37", "48"])
    p_store.add_argument("--worktree", required=True)

    p_ctrl = sub.add_parser("control")
    p_ctrl.add_argument("--wt37", required=True)
    p_ctrl.add_argument("--wt48", required=True)
    p_ctrl.add_argument("--payloads", default=str(Path(__file__).resolve().parent / "payloads"))

    args = parser.parse_args()

    if args.mode == "convert":
        payload = json.loads(Path(args.inp).read_text())
        if args.direction == "plate2extrusion":
            out, sidecar = plate_to_extrusion(payload, args.document_id, args.revision)
        else:
            out, sidecar = extrusion_to_plate(payload)
        Path(args.out).write_text(json.dumps(out, indent=2) + "\n")
        if args.sidecar:
            Path(args.sidecar).write_text(json.dumps(sidecar, indent=2) + "\n")
        print(f"wrote {args.out} ({args.direction})")
        return 0

    if args.mode == "validate":
        return _validate(args.model, args.worktree, args.payload)

    if args.mode == "storeprobe":
        return _store_probe(args.model, args.worktree)

    if args.mode == "control":
        try:
            return _control(args.wt37, args.wt48, Path(args.payloads))
        except AdapterError as exc:
            print(f"adapter refusal: {exc.payload()}")
            return 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
