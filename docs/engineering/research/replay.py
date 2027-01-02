"""Offline research controls only. Run from the repository root with python -m."""
import json
import math
from pathlib import Path

import cantera as ct
import fatpack
import numpy as np
import rainflow
import trimesh
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from steputils import p21

from ai_service.assets import simready

HERE = Path(__file__).resolve().parent
FIXTURES = HERE.parents[2] / "tests/fixtures"
BEARING = FIXTURES / "simready_manifest"
PLATE = FIXTURES / "step_replay/plate_100x60x6_h9.step"
GRAPHITE = Path(ct.__file__).parent / "data/graphite.yaml"


def bearing(allow_transfer=True):
    policy = json.loads((BEARING / "policy.json").read_text())
    submission = simready.Submission(**policy.pop("submission"))
    if not allow_transfer:
        for rights in policy["dependency_rights"].values():
            rights["redistribute"] = "unknown"
    result = simready.replay_local_package(BEARING / "owned_bearing", submission, **policy)
    return {key: result[key] for key in (
        "project_id", "manifest_sha256", "status", "eligible", "properties", "source", "occurrences"
    )}


def boxes(case):
    """Compare a solid integral with a transformed triangle mesh in the world frame."""
    sides = np.array(case["sides_m"])
    density = case["density_kg_m3"]
    if density is None or not np.isfinite(density) or density <= 0:
        raise ValueError("positive density required")
    yaw = case["yaw_rad"]
    c, s = np.cos(yaw), np.sin(yaw)
    rotation = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    mesh = trimesh.creation.box(extents=sides)
    mesh.density = density
    centroidal = trimesh.inertia.transform_inertia(rotation, mesh.moment_inertia)
    total = GProp_GProps()
    about_origin = np.zeros((3, 3))
    for center in case["centers_m"]:
        corner = gp_Pnt(*(center - rotation @ (sides / 2)))
        axes = gp_Ax2(corner, gp_Dir(0, 0, 1), gp_Dir(c, s, 0))
        solid = BRepPrimAPI_MakeBox(axes, *sides).Shape()
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(solid, props, OnlyClosed=True)
        total.Add(props, density)
        # Rotate at the centroid first. Translate only once along world axes.
        shift = np.eye(4)
        shift[:3, 3] = center
        about_origin += trimesh.inertia.transform_inertia(
            shift, centroidal, parallel_axis=True, mass=mesh.mass
        )
    matrix = total.MatrixOfInertia()
    tensor = np.array([[matrix.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)])
    # The mirrored fixture is centered at the origin. Do not equate these otherwise.
    return {"mass_kg": total.Mass(), "center_m": list(total.CentreOfMass().Coord()),
            "centroid_kg_m2": tensor.tolist(), "mesh_origin_kg_m2": about_origin.tolist()}


def stress(segments):
    """Each finite segment has its own endpoints. Never close across a gap."""
    events = []
    for index, values in enumerate(segments):
        if len(values) < 2 or not np.isfinite(values).all():
            raise ValueError("two or more finite stress samples required per segment")
        for span, mean, count, first, last in rainflow.extract_cycles(values):
            if span > 0:
                events.append({"segment": index, "range_MPa": span, "mean_MPa": mean,
                               "count": count, "first": first, "last": last})
    return events


def repeating(values, bins):
    ranges, means = fatpack.find_rainflow_ranges(np.array(values), k=bins, return_means=True)
    return sorted(zip(ranges.tolist(), means.tolist()))


def wear(data):
    """One intervention threshold, linear synthetic wear, one frozen time split."""
    ages = np.array(data["ages_h"])
    limit = data["limit_mm"]
    cutoff = data["cutoff_h"]
    serials = set()
    if not (np.isfinite(ages).all() and ages[0] > 0 and (np.diff(ages) > 0).all()):
        raise ValueError("invalid age grid")

    def rows(partition):
        result = []
        for run in data[partition]:
            serial = run.get("serial")
            if not isinstance(serial, str) or not serial.strip() or serial in serials:
                raise ValueError("missing or repeated serial")
            serials.add(serial)
            event, start = run["event_age_h"], run["start_h"]
            if not np.isfinite([event, start]).all() or ages[-1] >= event:
                raise ValueError("event at or before forecast")
            if (partition == "training" and start + event > cutoff) or (
                    partition == "holdout" and start <= cutoff):
                raise ValueError("time leakage")
            for age, amount in zip(ages, run["wear_mm"], strict=True):
                if not 0 < amount < limit:
                    raise ValueError("wear outside fixture domain")
                result.append((age, amount, event - age))
        return np.array(result, dtype=float)

    train, test = rows("training"), rows("holdout")
    model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    model.fit(train[:, :2], train[:, 2])
    predictions = {
        "ridge": model.predict(test[:, :2]),
        "age_only": np.mean(train[:, 0] + train[:, 2]) - test[:, 0],
        "constant_rate": (limit - test[:, 1]) / (test[:, 1] / test[:, 0]),
    }
    return {"machines": len(data["holdout"]), "forecasts": len(test),
            "mae_h": {key: float(np.mean(abs(y - test[:, 2]))) for key, y in predictions.items()}}


def graphite(temperature_k):
    """Restrict the NASA7 reference to its fit interval at one pressure."""
    phase = ct.Solution(str(GRAPHITE), "graphite")
    if not phase.min_temp <= temperature_k <= phase.max_temp:
        raise ValueError("outside graphite heat capacity fit")
    phase.TP = temperature_k, 101325
    return {"temperature_K": temperature_k, "cp_J_kg_K": phase.cp_mass,
            "constant_density_kg_m3": phase.density}


def inspect_step(text):
    """Read only the simple, single-context layout of our two owned controls."""
    if not text.strip().endswith("END-ISO-10303-21;"):
        raise ValueError("incomplete STEP")
    # DataSection.add overwrites duplicate entities. Use the parser's own lexer
    # so comments, quoted strings and physical line breaks cannot hide or fake IDs.
    ids = set()
    previous = None
    for token in p21.Lexer(text):
        if (isinstance(previous, p21.Reference)
                and isinstance(token, p21.StructureToken) and token == "="):
            number = int(previous[1:])
            if number in ids:
                raise ValueError("duplicate entity")
            ids.add(number)
        previous = token
    doc = p21.loads(text)
    contexts = [e.params[0] for item in doc if p21.is_complex_entity_instance(item)
                for e in item.entities if e.name == "GLOBAL_UNIT_ASSIGNED_CONTEXT"]
    if len(contexts) != 1:
        raise ValueError("expected one unit context")
    lengths = []
    for ref in contexts[0]:
        parts = {e.name: e.params for e in doc[ref].entities}
        if "LENGTH_UNIT" in parts:
            lengths.append(parts.get("SI_UNIT"))
    if lengths != [(".MILLI.", ".METRE.")]:
        raise ValueError("expected one millimetre length unit")
    vertices, radii = [], []
    for item in doc:
        if p21.is_simple_entity_instance(item):
            entity = item.entity
            if entity.name == "VERTEX_POINT":
                point = doc[entity.params[1]].entity
                if point.name != "CARTESIAN_POINT":
                    raise ValueError("missing point")
                vertices.append(point.params[1])
            elif entity.name == "CYLINDRICAL_SURFACE":
                radii.append(entity.params[2])
    xyz = np.array(vertices, dtype=float)
    if xyz.ndim != 2 or xyz.shape[1] != 3 or not np.isfinite(xyz).all():
        raise ValueError("expected finite 3D vertices")
    if not all(math.isfinite(r) and r > 0 for r in radii):
        raise ValueError("invalid radius")
    return {"vertex_extents_mm": np.ptp(xyz, axis=0).tolist(), "cylinder_radii_mm": radii}


def replay():
    data = json.loads((HERE / "fixtures.json").read_text())
    traces = data["stress_segments_MPa"]
    return {
        "owned": bearing(), "unknown_transfer_allowed": bearing(False)["eligible"]["redistribute"],
        "boxes": boxes(data["boxes"]),
        "finite": {key: stress(segments) for key, segments in traces.items()},
        "repeating_range_mean_MPa": {
            key: {str(k): repeating(traces[key][0], k) for k in (8, 64)}
            for key in ("open", "nested", "off_grid")
        },
        "wear": wear(data["wear"]),
        "graphite": [graphite(t) for t in (200, 300, 1000, 1500, 5000)],
        "step": inspect_step(PLATE.read_text()),
    }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, allow_nan=False))
