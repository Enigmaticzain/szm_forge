"""Offline Forge mesh service comparisons with a fixed owned STEP file."""

from hashlib import sha256
from importlib.metadata import distribution
from importlib.util import find_spec
import json
from math import isclose, pi, sin
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
STEP = ROOT / "tests/fixtures/step_replay/plate_100x60x6_h9.step"
STEP_SHA = "3f04745a86fff677b6ab900d5ca47b0f7a918cfd9f6a79323fc5e6541ab09fd8"
BOX = dict(kind="box", length=100, width=60, height=6)


def require(ok, why):
    if not ok:
        raise AssertionError(why)


def near(value, reference, tolerance=1e-6):
    require(isclose(value, reference, rel_tol=0, abs_tol=tolerance), (value, reference, tolerance))


def read_plate():
    """Compare only the immutable AP214 fixture, in the default mm transfer system."""
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader
    from OCP.TopAbs import TopAbs_SOLID

    require(
        not STEP.is_symlink() and sha256(STEP.read_bytes()).hexdigest() == STEP_SHA, "STEP digest"
    )
    reader = STEPControl_Reader()
    require(reader.ReadFile(str(STEP)) == IFSelect_RetDone, "STEP read")
    require(reader.TransferRoots() == 1, "STEP roots")
    shape = reader.OneShape()
    require(shape.ShapeType() == TopAbs_SOLID and BRepCheck_Analyzer(shape).IsValid(), "solid")
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props, True)
    for measured, expected in zip(props.CentreOfMass().Coord(), (50, 30, 3), strict=True):
        near(measured, expected)
    return props.Mass()


def bore(client, m):
    """EXP-0201. A polygonal cutter must converge to the analytic bore from above."""
    cylinder = dict(kind="cylinder", radius=4.5, height=10)
    cut = dict(kind="boolean", op="cut", a=BOX, b=cylinder)
    route = "/cad/mass-properties"
    response = client.post(route, json={"spec": cut})
    require(response.status_code == 200, response.status_code)
    body = response.json()
    require(body["kernel"] == "manifold" and body["exact"] is False, "use mesh-only environment")
    require(body["units"]["volume"] == "mm^3" and body["watertight"], "service representation")
    require(body["fea_mesh"]["valid_for_fea"] is False, "display mesh misclassified")
    for value in body["center_of_mass_mm"]:
        near(value, 0)

    exact = 100 * 60 * 6 - pi * 4.5**2 * 6
    step = read_plate()
    near(step, exact)
    measured = body["volume_mm3"]
    # The fixture's separate exact and display tolerances are 0.01 and 3 mm³.
    require(0.01 < measured - exact < 3, "expected finite display error")
    result = {"step_mm3": step, "service_mm3": measured}
    blank = m.Manifold.cube((100, 60, 6), center=True)
    previous = float("inf")
    for n in (64, 128, 256, 512, 1024):
        tool = m.Manifold.cylinder(10, 4.5, circular_segments=n, center=True)
        solid = blank - tool
        require(solid.status() == m.Error.NoError and not solid.is_empty(), n)
        value = solid.volume()
        near(value, 36000 - 6 * n * 4.5**2 * sin(2 * pi / n) / 2)
        if n == 64:
            near(measured, value, 1e-4)
        require(0 < value - exact < previous, "monotone convergence")
        previous = value - exact
        require((previous <= 0.01) == (n >= 512), "fixture threshold")
        result[f"n{n}_mm3"] = value

    bad = dict(cut, b=dict(cylinder, radius=0))
    rejection = client.post(route, json={"spec": bad})
    require(rejection.status_code == 422, "zero-radius cutter accepted")
    return result


def gap(client, m):
    """EXP-0202. Equal boxes with a controlled separation along world +X."""
    import numpy as np

    # Reproduce the published half-overlap check before testing service units.
    unit = m.Manifold.cube((1, 1, 1), center=True)
    overlap = unit ^ unit.translate((0.5, 0, 0))
    require(overlap.status() == m.Error.NoError and not overlap.is_empty(), "unit cubes")
    near(overlap.volume(), 0.5)
    results = {}
    for x, mm3, distance in [(99, 360, 0), (100, 0, 0), (101, 0, 1), (103, 0, None)]:
        shifted = dict(kind="translate", x=x, spec=BOX)
        response = client.post("/cad/interference", json=dict(a=BOX, b=shifted, search_length=2))
        require(response.status_code == 200, response.status_code)
        row = response.json()
        require(row["kernel"] == "manifold3d", "unexpected kernel")
        require(row["interfering"] is (mm3 > 0), x)
        near(row["overlap_volume_mm3"], mm3)
        require(row["min_gap_mm"] == distance, x)
        results[x] = row

    triangle = m.Mesh(
        vert_properties=np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0)], dtype=np.float32),
        tri_verts=np.array([(0, 1, 2)], dtype=np.uint32),
    )
    require(m.Manifold(triangle).status() == m.Error.NotManifold, "open face accepted")
    return dict(
        unit_overlap_mm3=overlap.volume(),
        overlap_mm3=results[99]["overlap_volume_mm3"],
        contact_mm=results[100]["min_gap_mm"],
        gap_mm=results[101]["min_gap_mm"],
        censored="outside search" if results[103]["min_gap_mm"] is None else "reported",
    )


def write_box():
    """Child process only. Keep OCCT's native stdout outside the JSON result."""
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

    require(not Path("box.step").exists(), "refuse replacement")
    writer = STEPControl_Writer()
    shape = BRepPrimAPI_MakeBox(100, 10, 2).Shape()
    require(writer.Transfer(shape, STEPControl_AsIs) == IFSelect_RetDone, "box transfer")
    require(writer.Write("box.step") == IFSelect_RetDone, "box write")


def box_witness(definition, binding, payload):
    """Inspect an in-memory, owned control matching the ARC-GEOMETRY-001 sidecar."""
    from tests.test_step_two_pass import read_plate_model

    if (
        binding["definitionId"] != definition["definitionId"]
        or binding["shapeRevision"] != definition["shapeRevision"]
        or binding["unit"] != "mm"
        or definition["unit"] != "mm"
        or definition["frame"] != "definition-local"
        or binding["representation"] != "exact_brep"
        or binding["path"] != "box.step"
        or binding["sha256"] != sha256(payload).hexdigest()
    ):
        raise ValueError("stale or non-exact STEP binding")
    model = read_plate_model(payload)
    if model.unit.label != "mm":
        raise ValueError("unexpected length unit")
    require(model.manifold and not model.warnings, "closed STEP shell")
    for key, count in dict(
        solids=1, shells=1, faces=6, planar_faces=6, edges=12, vertices=8
    ).items():
        require(model.topology[key] == count, key)
    require(model.bounds_min_mm == (0, 0, 0), "origin")
    for axis, measured in zip(("length", "width", "height"), model.bounds_max_mm, strict=True):
        near(measured, definition["spec"][axis])
    near(model.volume_mm3, binding["volume_mm3"])
    return model.volume_mm3


def block():
    """EXP-0203. A writer-independent closed-solid witness for preview 139.001."""
    from tempfile import TemporaryDirectory
    import subprocess
    import sys

    from cad_service.part_contract import definition_from_document

    definition = definition_from_document(
        dict(
            id="research-box",
            revision=1,
            name="control",
            unit="mm",
            coordinate_frame="definition-local",
            spec=dict(kind="box", length=100, width=10, height=2),
        )
    )
    with TemporaryDirectory() as directory:
        subprocess.run(
            [sys.executable, "-B", str(Path(__file__).resolve()), "--write-box"],
            check=True,
            cwd=directory,
            capture_output=True,
            timeout=30,
        )
        payload = (Path(directory) / "box.step").read_bytes()
    binding = dict(
        definitionId=definition["definitionId"],
        shapeRevision=definition["shapeRevision"],
        representation="exact_brep",
        unit="mm",
        path="box.step",
        volume_mm3=2000.0,
        sha256=sha256(payload).hexdigest(),
        kernel="OCCT",
    )
    volume = box_witness(definition, binding, payload)
    # The wrong-unit variant carries its own digest. Integrity alone cannot detect scale drift.
    scaled = payload.replace(b"SI_UNIT(.MILLI.,.METRE.)", b"SI_UNIT($,.METRE.)")
    require(scaled != payload, "missed scale mutation")
    for data, mutation, reason in [
        (payload, {"representation": "triangulated_solid"}, "stale or non-exact STEP binding"),
        (payload, {"shapeRevision": 2}, "stale or non-exact STEP binding"),
        (scaled, {}, "stale or non-exact STEP binding"),
        (scaled, {"sha256": sha256(scaled).hexdigest()}, "unexpected length unit"),
    ]:
        try:
            box_witness(definition, dict(binding, **mutation), data)
        except ValueError as exc:
            require(str(exc) == reason, str(exc))
        else:
            raise AssertionError(f"accepted {reason}")
    return dict(block_mm3=volume)


def verify_install():
    """Pin the tested wheel members before loading the native geometry binding."""
    pin = json.loads(Path(__file__).with_name("src.json").read_text())[0]
    package = distribution("manifold3d")
    require(package.version == pin["release"], "unreviewed Manifold release")
    for filename, digest in pin["runtime_sha256"].items():
        path = package.locate_file(filename)
        require(path.is_file() and sha256(path.read_bytes()).hexdigest() == digest, filename)
        if filename.endswith(".so"):
            require(find_spec("manifold3d").origin == str(path), "unexpected binding path")


def run(experiment=None):
    if experiment == "EXP-0203":
        return {experiment: block()}
    verify_install()
    import manifold3d
    from fastapi.testclient import TestClient
    from cad_service.main import app

    with TestClient(app) as client:
        routines = {"EXP-0201": bore, "EXP-0202": gap}
        if experiment is not None:
            return {experiment: routines[experiment](client, manifold3d)}
        results = {key: routine(client, manifold3d) for key, routine in routines.items()}
    return dict(results, **{"EXP-0203": block()})


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["--write-box"]:
        write_box()
    else:
        raise SystemExit("Use python -B -m docs.engineering.research.trials.run EXP-0201")
