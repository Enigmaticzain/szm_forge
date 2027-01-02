"""Independent expectations for the research fixtures, never project acceptance."""
import json
from importlib.metadata import version
from pathlib import Path
import subprocess

import numpy as np
import pytest
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from sklearn.linear_model import _ridge

from docs.engineering.research import catalog, replay


def test_product_diagnostic_rejects_nonfinite_or_wrong_box():
    from docs.engineering.research.trials.products.compare import validate

    clean = dict(clean_N=10, changed_N="refused", box_mm=[20000.0, 0.156], box_m=[20000.0, 0.156])
    validate(clean, "repair")
    for key in ("box_mm", "box_m"):
        for value in (float("nan"), float("inf"), -1.0):
            with pytest.raises(AssertionError):
                validate({**clean, key: [20000.0, value]}, "repair")


def manifest():
    return json.loads((catalog.HERE / "manifest.json").read_text(), object_pairs_hook=catalog.unique)


@pytest.fixture
def cases():
    return json.loads((catalog.HERE / "fixtures.json").read_text())


@pytest.fixture(scope="module")
def results():
    return replay.replay()


def test_catalog_replay_links(results):
    data = manifest()
    catalog.check(data)
    for task in data["assignments"]:
        assert (catalog.ROOT / "agent_plans/sets" / task.split(".")[0] / f"{task}.md").is_file()
    for record in data["records"].values():
        for distribution, expected in record["dependencies"].items():
            if distribution != "python" and "/" not in distribution:
                assert version(distribution) == expected
        assert record["evidence"] in results
        assert (catalog.ROOT / data["datasets"][record["dataset"]]["path"]).is_file()
    assert data["records"]["EIL-ASSET-001"]["supplier"]["url"] == replay.simready.NVIDIA_BEARING_URL


def test_python_reference_files_match_pins():
    modules = {"EIL-CYCLE-001": replay.rainflow, "EIL-CYCLE-002": replay.fatpack.rainflow,
               "EIL-MASS-002": replay.trimesh.inertia, "EIL-LIFE-001": _ridge}
    records = manifest()["records"]
    for key, module in modules.items():
        assert catalog.git("hash-object", module.__file__) == records[key]["source"]["git_blob"]
    assert catalog.git("hash-object", replay.GRAPHITE) == records["EIL-MAT-001"]["source"]["git_blob"]
    # The published steputils wheel uses CRLF, the repository uses LF.
    contents = Path(replay.p21.__file__).read_bytes().replace(b"\r\n", b"\n")
    digest = subprocess.check_output(["git", "hash-object", "--stdin"], input=contents)
    assert digest.decode().strip() == records["EIL-STEP-001"]["source"]["git_blob"]


def test_invalid_references():
    with pytest.raises(ValueError, match="Duplicate"):
        json.loads('{"x":1,"x":2}', object_pairs_hook=catalog.unique)
    for refs in ([], ["EIL-FAKE-001"], ["EIL-MASS-001"] * 2):
        data = manifest()
        data["assignments"]["19.002"] = refs
        with pytest.raises(ValueError, match="19.002"):
            catalog.check(data)


def test_owner_lookup_rejects_missing_reference():
    data = manifest()
    data["architecture_review"]["owners"]["ARC-RESULTS-001"]["references"] = ["EIL-MASS-999"]
    with pytest.raises(ValueError, match="ARC-RESULTS-001"):
        catalog.check(data)


def test_invalid_units_and_mismatched_terms():
    data = manifest()
    entry = data["records"]["EIL-MASS-001"]
    entry["outputs"]["mass"]["unit"] = "unknown"
    with pytest.raises(ValueError, match="mass"):
        catalog.check(data)
    entry["outputs"]["mass"]["unit"] = "kg"
    entry["license"]["url"] = entry["license"]["url"].replace("blob/", "tree/")
    with pytest.raises(ValueError, match="license"):
        catalog.check(data)


def test_export_rejects_uncommitted_research(monkeypatch):
    monkeypatch.setattr("sys.argv", ["catalog.py", "--export"])
    monkeypatch.setattr(catalog, "git", lambda *args: " M manifest.json" if args[0] == "status" else "a"*40)
    with pytest.raises(SystemExit) as exc:
        catalog.main()
    assert exc.value.code == 2


def test_owned_asset_only(results):
    owned = results["owned"]
    assert owned["status"] == "resolved"
    assert owned["manifest_sha256"] == "0d3cd7f915b2ca50c36d2e790fa04ba20e9cf49d0d7db1a576e5e030a32782a3"
    assert owned["source"] == {"metres_per_unit": 0.01, "up": "Z", "hand": "right"}
    assert owned["occurrences"][0]["translation_m"] == [0.1, 0, 0]
    assert not owned["properties"]
    assert {k for k, v in owned["eligible"].items() if v} == {"redistribute"}
    assert results["unknown_transfer_allowed"] is False


def test_two_boxes_against_hand_calculation(results):
    model = results["boxes"]
    # Each box weighs 0.72 kg. Diagonal moments m*(b²+c²)/12 then +30° yaw.
    # Per box Ixy = (Ixx-Iyy)*sin(yaw)*cos(yaw) - m*x*y.
    xy = 2 * ((0.000312 - 0.000960) * np.sqrt(3) / 4 - 0.72 * 0.1 * 0.02)
    expected = [[0.001524, xy, 0], [xy, 0.015996, 0], [0, 0, 0.017136]]
    assert model["mass_kg"] == pytest.approx(1.44, abs=1e-12)
    np.testing.assert_allclose(model["center_m"], 0, atol=1e-12, rtol=0)
    for key in ("centroid_kg_m2", "mesh_origin_kg_m2"):
        np.testing.assert_allclose(model[key], expected, atol=1e-12, rtol=0)


def test_single_offset_origin_is_distinct(cases):
    case = cases["boxes"]
    case["centers_m"] = [[0.1, 0, 0]]
    model = replay.boxes(case)
    shift = np.array(model["mesh_origin_kg_m2"]) - model["centroid_kg_m2"]
    np.testing.assert_allclose(shift, np.diag([0, 0.0072, 0.0072]), atol=1e-12, rtol=0)


@pytest.mark.parametrize("density", [None, 0, -1, float("nan")])
def test_invalid_density(cases, density):
    with pytest.raises(ValueError, match="density"):
        replay.boxes(dict(cases["boxes"], density_kg_m3=density))


def test_finite_vs_repeating(results):
    finite = results["finite"]
    repeat = results["repeating_range_mean_MPa"]
    assert [(e["range_MPa"], e["count"]) for e in finite["open"]] == [(100, 0.5)] * 3
    assert repeat["open"]["64"] == [(100, 0), (100, 0)]
    assert finite["nested"][0] == dict(range_MPa=25, mean_MPa=62.5, count=1,
                                      segment=0, first=2, last=3)
    assert sum(e["count"] for e in finite["nested"] if e["range_MPa"] == 100) == 1
    assert repeat["nested"]["64"] == [(25, 62.5), (100, 50)]
    assert finite["off_grid"][0]["range_MPa"] == 18
    assert repeat["off_grid"]["8"][0][0] == 25
    assert repeat["off_grid"]["64"][0][0] == 18.75


def test_no_cross_gap_cycle(results):
    assert results["finite"]["gap"] == []
    assert [e["segment"] for e in replay.stress([[-50, -40], [40, 50]])] == [0, 1]
    with pytest.raises(ValueError, match="finite"):
        replay.stress([[0, float("nan"), 1]])


def test_synthetic_model_must_lose_to_constant_rate(results):
    scores = results["wear"]
    assert (scores["machines"], scores["forecasts"]) == (2, 6)
    assert scores["mae_h"]["constant_rate"] == pytest.approx(0, abs=1e-10)
    assert scores["mae_h"]["age_only"] == 48
    assert scores["mae_h"]["ridge"] == pytest.approx(28.91534744, abs=1e-6)


@pytest.mark.parametrize("partition,field,value", [
    ("holdout", "serial", "A"), ("training", "serial", ""),
    ("training", "start_h", 180), ("holdout", "start_h", 199),
    ("holdout", "event_age_h", 30),
])
def test_reject_leakage(cases, partition, field, value):
    data = cases["wear"]
    data[partition][0][field] = value
    with pytest.raises(ValueError, match="serial|time leakage|forecast"):
        replay.wear(data)


def test_graphite_fit_and_units(results):
    values = results["graphite"]
    assert [v["temperature_K"] for v in values] == [200, 300, 1000, 1500, 5000]
    for v in values:
        assert v["constant_density_kg_m3"] == pytest.approx(2.16 * 1000)
    # Independent numerical derivative of enthalpy within each polynomial interval.
    phase = replay.ct.Solution(str(replay.GRAPHITE))
    for v in (values[1], values[3]):
        temperature = v["temperature_K"]
        phase.TP = temperature - 0.01, 101325
        low = phase.enthalpy_mass
        phase.TP = temperature + 0.01, 101325
        assert (phase.enthalpy_mass - low) / 0.02 == pytest.approx(v["cp_J_kg_K"], rel=1e-7)


@pytest.mark.parametrize("temperature", [199.99, 5000.01, float("nan")])
def test_no_graphite_extrapolation(temperature):
    with pytest.raises(ValueError, match="fit"):
        replay.graphite(temperature)


def test_step_plate(results):
    step = results["step"]
    assert step["vertex_extents_mm"] == [100, 60, 6]
    assert step["cylinder_radii_mm"] == [4.5]


def test_step_occt_box(tmp_path):
    shape = replay.BRepPrimAPI_MakeBox(100, 20, 10).Shape()
    writer = STEPControl_Writer()
    assert writer.Transfer(shape, STEPControl_AsIs) == IFSelect_RetDone
    path = tmp_path / "box.step"
    assert writer.Write(str(path)) == IFSelect_RetDone
    assert replay.inspect_step(path.read_text()) == {
        "vertex_extents_mm": [100, 20, 10], "cylinder_radii_mm": []}


@pytest.mark.parametrize("name,message", [
    ("missing_length_unit", "millimetre"), ("ambiguous_length_unit", "millimetre"),
    ("duplicate_id", "duplicate"), ("truncated", "incomplete"), ("empty", "incomplete"),
])
def test_step_rejects_bad_control(name, message):
    with pytest.raises(ValueError, match=message):
        replay.inspect_step(replay.PLATE.with_name(name + ".step").read_text())


def test_step_entity_numbers_use_tokens_not_line_positions():
    duplicate = replay.PLATE.with_name("duplicate_id.step").read_text()
    for layout in (duplicate.replace("#1 =", "  #1 ="),
                   duplicate.replace("\n", " "),
                   duplicate.replace("#1 =", "#01 /* header */ =")):
        with pytest.raises(ValueError, match="duplicate entity"):
            replay.inspect_step(layout)
    clean = replay.PLATE.read_text()
    comment = clean.replace("DATA;", "DATA; /* #1 = #1 = */", 1)
    quoted = comment.replace("APPLICATION_CONTEXT('", "APPLICATION_CONTEXT('#1 = ", 1)
    assert replay.inspect_step(quoted) == replay.inspect_step(clean)
