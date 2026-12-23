"""Reproduce the small controls from the repository root, without network or weights."""
import argparse
import ast
from contextlib import contextmanager
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
import sqlite3
from time import perf_counter_ns
import tracemalloc

from ai_service.solvers.beam import analytic_cantilever
from ai_service.solvers.contracts import SolveContext
from ai_service.solvers.errors import SolverError
from ai_service.solvers.fluids import solve_pipe_pressure_loss
from ai_service.solvers.units import convert_value
from cad_service import standard_parts
from docs.engineering.research import inspect_assets, replay

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


@contextmanager
def rejected(error=ValueError):
    try:
        yield
    except error:
        return
    raise AssertionError("Invalid input was accepted")


def graphite():
    with rejected():
        replay.graphite(5100)
    return replay.graphite(300)


def step():
    with rejected():
        replay.inspect_step(replay.PLATE.with_name("ambiguous_length_unit.step").read_text())
    plate = replay.inspect_step(replay.PLATE.read_text())
    return dict(zip(("x_mm", "y_mm", "z_mm", "radius_mm"),
                    [*plate["vertex_extents_mm"], *plate["cylinder_radii_mm"]], strict=True))


def asset():
    if replay.bearing(False)["eligible"]["redistribute"]:
        raise AssertionError("unknown permission passed")
    item = replay.bearing()
    return dict(tx_m=item["occurrences"][0]["translation_m"][0], properties=len(item["properties"]))


def mass():
    case = fixtures()["boxes"]
    with rejected():
        replay.boxes(dict(case, density_kg_m3=None))
    result = replay.boxes(case)
    return dict(mass_kg=result["mass_kg"], solid_xy=result["centroid_kg_m2"][0][1],
                mesh_xy=result["mesh_origin_kg_m2"][0][1])


def cycles():
    case = fixtures()["stress_segments_MPa"]
    if replay.stress(case["gap"]):
        raise AssertionError("invented event across gap")
    finite = replay.stress(case["open"])
    return dict(finite=sum(e["count"] for e in finite), repeated=len(replay.repeating(case["open"][0], 64)),
                range_MPa=finite[0]["range_MPa"])


def wear():
    case = fixtures()["wear"]
    scores = replay.wear(case)["mae_h"]
    case["holdout"][0]["serial"] = case["training"][0]["serial"]
    with rejected():
        replay.wear(case)
    return scores


def bolt():
    def advance(size):
        mesh, meta = standard_parts.build_hex_bolt(size, 40, "partial", "8.8")
        if abs(mesh.extents[2] - 45.3) > 1e-4:
            raise AssertionError("head or shank extent changed")
        return 4 * meta["thread_section"]["measured"]["pitch_mm"]
    with rejected(standard_parts.HTTPException):
        standard_parts.thread_diameter_pitch("invalid")
    return dict(coarse_mm=advance("M8"), fine_mm=advance("M8x1"))


def units():
    with rejected(SolverError):
        convert_value(10, "kg", "N")
    return dict(m=convert_value(1, "in", "m"), rad_s=convert_value(60, "rpm", "rad/s"))


def pipe():
    # 10 mm smooth straight pipe. Select flow from the desired Reynolds number.
    def pressure(re):
        case = dict(length=1., diameter=.01, density=1000., dynamic_viscosity=.001,
                    volumetric_flow=re*math.pi*.01*.001/(4*1000), roughness=0.,
                    gravity=9.81, turbulent_correlation="colebrook", transition_policy="reject")
        result, quality, _ = solve_pipe_pressure_loss(case, SolveContext())
        if not quality.converged:
            raise AssertionError("pipe conservation")
        return result["pressure_drop"]
    with rejected(SolverError):
        pressure(3000)
    return dict(drop_Pa=pressure(1000))


def beam():
    case = (.5, .02, .03, 200e9, .3, 20, 0)
    with rejected(SolverError):
        analytic_cantilever(*case, theory="other")
    result = analytic_cantilever(*case)
    return dict(tip_m=result["tip_deflection"], root_Pa=result["max_bending_stress"])


def defaults(path, name):
    for node in ast.walk(ast.parse((ROOT / path).read_text())):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", None) == name:
            return ast.literal_eval(node.value)
    raise ValueError(f"Missing {name}")


def compare_adapter(base, adapter):
    fields = {"model", "revision", "tokenizer", "template", "special_tokens", "targets",
              "shape", "quantization", "format"}
    if set(base) != fields or set(adapter) != fields:
        raise ValueError("incomplete lineage")
    for key in sorted(fields):
        if not base[key] or base[key] != adapter[key]:
            raise ValueError(f"incompatible {key}")


def adapter():
    training = defaults("training/colab_finetune_workflow.py", "BASE_MODEL")
    provider = defaults("ai_service/ai/llm_provider.py", "adapter_base_model")
    # Synthetic compatibility canary only. No claims about actual tokenizer or tensor shapes.
    sample = dict(model=training, revision="a"*40, tokenizer="synthetic-v1", template="fixture",
                  special_tokens=[1, 2], targets=["q_proj"], shape=[4, 8], quantization="none", format="test")
    with rejected():
        compare_adapter(sample, dict(sample, model=provider))
    for field in sample:
        with rejected():
            compare_adapter(sample, dict(sample, **{field: "changed"}))
    compare_adapter(sample, json.loads(json.dumps(sample)))
    return dict(verified_fields=len(sample), trainer=training, provider=provider)


def padding():
    lengths = list(range(32, 257, 32)) * 5
    # Microbatch of four. Contrast a length-sorted pass and the original order.
    def slots(seq):
        return sum(max(seq[i:i+4])*4 for i in range(0, len(seq), 4))
    grouped, raw = slots(sorted(lengths)), slots(lengths)
    if grouped < sum(lengths) or raw <= grouped:
        raise AssertionError("lost labels or control did not distinguish order")
    return dict(grouped=grouped, original=raw, fixed=len(lengths)*256)


def retrieval():
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE VIRTUAL TABLE docs USING fts5(body, part UNINDEXED, rev UNINDEXED)")
        db.executemany("INSERT INTO docs VALUES (?,?,?)", [
            ("pitch pitch pitch pitch 1.25 mm", "A", 1), ("pitch 1.0 mm", "A", 2), ("pitch pitch 2.0 mm", "B", 2)])
        def query(rev):
            return db.execute("SELECT rowid FROM docs WHERE docs MATCH ? AND part=? AND rev=? ORDER BY rank",
                              ("pitch", "A", rev)).fetchone()
        if query(3) is not None:
            raise AssertionError("missing revision got a match")
        raw = db.execute("SELECT rowid FROM docs WHERE docs MATCH 'pitch' ORDER BY rank").fetchone()
        return dict(unfiltered=raw[0], current=query(2)[0])
    finally:
        db.close()


def stream():
    url = replay.simready.NVIDIA_BEARING_URL
    with rejected():
        inspect_assets.inspect_index([url, url])
    with rejected(replay.simready.SubmissionError):
        inspect_assets.inspect_index([url.replace("https:", "http:")])
    lines = (url.replace("consumable_bearing_ball_a01", f"owned_case_{i}") for i in range(256))
    result = inspect_assets.inspect_index(lines)
    return dict(submissions=result["submissions"], revisions=len(result["revisions"]))


def contact():
    # Frictionless normal impulse between free masses in one dimension.
    def impact(u, v, e):
        if not 0 <= e <= 1:
            raise ValueError("passive contact only")
        impulse = max(0, (1 + e) * (u - v) / (1/2 + 1/3))
        return u - impulse/2, v + impulse/3
    with rejected():
        impact(1, 0, 1.2)
    if impact(-1, 0, .5) != (-1, 0):
        raise AssertionError("impulse on separating bodies")
    a, b = impact(2, 0, .5)
    return dict(v1_m_s=a, v2_m_s=b, momentum_kg_m_s=2*a+3*b, loss_J=4-a*a-1.5*b*b)


def fixtures():
    return json.loads((HERE / "fixtures.json").read_text())


RUNNERS = [graphite, step, asset, mass, cycles, wear, bolt, units, pipe, beam,
           adapter, padding, retrieval, stream, contact]


def run(only=None):
    definitions = json.loads((HERE / "registry/experiments.json").read_text())
    results = {}
    for case, runner in zip(definitions, RUNNERS, strict=True):
        if case["fixture"] != runner.__name__:
            raise ValueError("fixture mismatch")
        if only and case["id"] != only:
            continue
        tracemalloc.start()
        start = perf_counter_ns()
        try:
            values = runner()
            duration = perf_counter_ns() - start
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        expected = case["expected"]
        if values.keys() != expected.keys():
            raise ValueError("missing output")
        for key, ref in expected.items():
            actual = values[key]
            if isinstance(ref, str):
                ok = actual == ref
            else:
                ok = math.isclose(actual, ref, abs_tol=case["tolerance"], rel_tol=0)
            if not ok:
                raise AssertionError((case["id"], key, actual, ref))
        results[case["id"]] = dict(actual=values, duration_ns=duration, python_peak_bytes=peak,
                                   status="pass", negative_passed=True)
    if not results:
        raise ValueError("unknown experiment")
    return dict(python=platform.python_version(), platform=platform.system(), results=results,
                hashes={name: sha256((HERE / name).read_bytes()).hexdigest() for name in
                        ("pilots.py", "replay.py", "inspect_assets.py", "fixtures.json",
                         "registry/experiments.json", "requirements.txt")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", nargs="?")
    print(json.dumps(run(parser.parse_args().experiment), indent=2, allow_nan=False))
