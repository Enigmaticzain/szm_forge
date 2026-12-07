"""Plan 03A — mechanical component library contract tests (Python mirror + API).

Three layers:

1. Catalogue fixtures: the same standard-table values asserted by the C++ CTest
   suite, so a typo in either copy is caught.
2. Compatibility rules: verdicts and reason codes are exact discrete results.
3. Parity: if the C++ fixture binary is available on the PATH or via
   SZM_MECHANICAL_CPP_BIN, its emitted verdicts are compared with the Python
   mirror. The test *skips with a reason* when the binary is absent — it never
   silently passes.
"""

import json
import os
import shutil
import subprocess

import pytest

import mechanical_library as lib


# ---------------------------------------------------------------------------
#  1. Catalogue fixtures (mirror of tests/test_mechanical_library.cpp)
# ---------------------------------------------------------------------------

BEARINGS = {
    "BRG-6000": (10, 26, 8),
    "BRG-6001": (12, 28, 8),
    "BRG-6002": (15, 32, 9),
    "BRG-6003": (17, 35, 10),
    "BRG-6004": (20, 42, 12),
    "BRG-6200": (10, 30, 9),
    "BRG-6201": (12, 32, 10),
    "BRG-6202": (15, 35, 11),
    "BRG-6203": (17, 40, 12),
    "BRG-6204": (20, 47, 14),
    "BRG-6300": (10, 35, 11),
    "BRG-6301": (12, 37, 12),
    "BRG-6302": (15, 42, 13),
    "BRG-6303": (17, 47, 14),
    "BRG-6304": (20, 52, 15),
}


@pytest.mark.parametrize("part_id,expected", sorted(BEARINGS.items()))
def test_iso15_boundary_dimensions(part_id, expected):
    part = lib.find_part(part_id)
    assert part is not None, f"{part_id} must exist"
    d, D, B = expected
    assert part.parameters["bore_d_m"] == pytest.approx(d * lib.MM, abs=1e-12)
    assert part.parameters["outside_D_m"] == pytest.approx(D * lib.MM, abs=1e-12)
    assert part.parameters["width_B_m"] == pytest.approx(B * lib.MM, abs=1e-12)
    assert part.standard == "ISO 15:2017"
    # Vendor-specific data must stay unavailable, not estimated.
    assert part.mass is None


def test_iso4017_m10_dimensions():
    bolt = lib.find_part("FST-ISO4017-M10x40")
    assert bolt is not None
    assert bolt.parameters["pitch_m"] == pytest.approx(1.5e-3, abs=1e-15)
    assert bolt.parameters["head_across_flats_s_m"] == pytest.approx(16e-3, abs=1e-15)
    assert bolt.parameters["head_height_k_m"] == pytest.approx(6.4e-3, abs=1e-15)
    pattern = bolt.find_port("clearance_pattern")
    assert pattern is not None
    assert pattern.attributes["clearance_hole_m"] == pytest.approx(11.0e-3, abs=1e-15)


def test_iso4762_m8_dimensions():
    cap = lib.find_part("FST-ISO4762-M8x30")
    assert cap is not None
    assert cap.parameters["head_height_k_m"] == pytest.approx(8e-3, abs=1e-15)
    assert cap.parameters["socket_size_m"] == pytest.approx(6e-3, abs=1e-15)
    assert cap.parameters["head_across_flats_s_m"] == pytest.approx(13e-3, abs=1e-15)


def test_din6885_key_section():
    key = lib.find_part("KEY-DIN6885-8x7x40")
    assert key is not None
    assert key.parameters["width_b_m"] == pytest.approx(8e-3, abs=1e-15)
    assert key.parameters["height_h_m"] == pytest.approx(7e-3, abs=1e-15)
    assert key.parameters["shaft_depth_t1_m"] == pytest.approx(4.0e-3, abs=1e-15)
    assert key.parameters["hub_depth_t2_m"] == pytest.approx(3.3e-3, abs=1e-15)


def test_iso606_chain_data():
    chain = lib.find_part("CHN-ISO606-08B")
    assert chain is not None
    assert chain.parameters["pitch_m"] == pytest.approx(12.7e-3, abs=1e-15)
    assert chain.parameters["roller_diameter_m"] == pytest.approx(8.51e-3, abs=1e-15)
    assert chain.parameters["inner_width_m"] == pytest.approx(7.75e-3, abs=1e-15)


def test_catalogue_integrity_and_traceability():
    issues = lib.validate_catalogue()
    assert issues == [], f"catalogue issues: {issues}"
    assert len(lib.CATALOGUE) >= 60
    for part in lib.CATALOGUE:
        assert part.source_key in lib.SOURCES, part.part_id
        assert part.unsupported, part.part_id
        assert part.ports, part.part_id


# ---------------------------------------------------------------------------
#  2. Compatibility rules
# ---------------------------------------------------------------------------

def test_h7_k6_transition_is_marginal_by_default():
    bearing = lib.find_part("BRG-6202")
    bore = bearing.find_port("bore")
    assert bore.size.upper == pytest.approx(18e-6)
    shaft = lib.Port(
        id="shaft_15_k6",
        kind="shaft",
        gender="male",
        size=lib.Tolerance(15e-3, 12e-6, 1e-6),
        attributes={"width_m": 11e-3},
    )
    result = lib.check_compatibility(bore, shaft)
    assert result["verdict"] == "marginal"
    assert result["fitClass"] == "transition"
    assert result["minClearance"] == pytest.approx(-12e-6, abs=1e-15)
    assert result["maxClearance"] == pytest.approx(17e-6, abs=1e-15)
    assert {issue["code"] for issue in result["issues"]} == {"W_FIT_TRANSITION"}

    accepted = lib.check_compatibility(bore, shaft, accept_transition_fit=True)
    assert accepted["verdict"] == "compatible"


def test_h7_h6_clearance_compatible():
    bearing = lib.find_part("BRG-6202")
    bore = bearing.find_port("bore")
    shaft = lib.Port(
        id="shaft_15_h6",
        kind="shaft",
        gender="male",
        size=lib.Tolerance(15e-3, 0.0, -11e-6),
        attributes={"width_m": 11e-3},
    )
    result = lib.check_compatibility(bore, shaft)
    assert result["verdict"] == "compatible"
    assert result["fitClass"] == "clearance"


def test_oversized_shaft_is_incompatible_with_reason():
    bearing = lib.find_part("BRG-6202")
    bore = bearing.find_port("bore")
    shaft = lib.Port(id="shaft_17", kind="shaft", gender="male", size=lib.Tolerance(17e-3))
    result = lib.check_compatibility(bore, shaft)
    assert result["verdict"] == "incompatible"
    assert any(issue["code"] == "E_FIT_INTERFERENCE" for issue in result["issues"])


def test_undeclared_limits_are_undetermined_not_guessed():
    bearing = lib.find_part("BRG-6202")
    bore = bearing.find_port("bore")
    shaft = lib.Port(id="plain_15", kind="shaft", gender="male", size=lib.Tolerance(15e-3))
    result = lib.check_compatibility(bore, shaft)
    assert result["verdict"] == "undetermined"
    assert any(issue["code"] == "E_FIT_LIMITS_UNDECLARED" for issue in result["issues"])


def _gear(teeth, module=2e-3, pressure_angle=20.0):
    import math
    beta = 0.0
    return lib.Port(
        id=f"gear_{teeth}",
        kind="gear_mesh",
        count=teeth,
        module=module,
        pressure_angle_rad=math.radians(pressure_angle),
        helix_angle_rad=beta,
        size=lib.Tolerance(lib.gear_reference_diameter(module, teeth, beta)),
        attributes={"face_width_m": 20e-3},
    )


def test_gear_mesh_pair_and_centre_distance():
    result = lib.check_compatibility(_gear(24), _gear(48))
    assert result["verdict"] == "compatible"
    assert result["centreDistance"] == pytest.approx(72e-3, abs=1e-12)


def test_gear_module_mismatch_is_incompatible():
    result = lib.check_compatibility(_gear(24), _gear(48, module=2.5e-3))
    assert result["verdict"] == "incompatible"
    assert any(issue["code"] == "E_GEAR_MODULE_MISMATCH" for issue in result["issues"])


def test_spur_helical_mix_is_rejected():
    helical = _gear(48)
    import math
    helical.helix_angle_rad = math.radians(15.0)
    result = lib.check_compatibility(_gear(24), helical)
    assert result["verdict"] == "incompatible"
    assert any(issue["code"] == "E_GEAR_HELIX_MISMATCH" for issue in result["issues"])


def test_chain_pitch_must_match_sprocket():
    chain = lib.find_part("CHN-ISO606-08B").ports[0]
    sprocket = lib.Port(
        id="sprocket_18",
        kind="sprocket",
        count=18,
        size=lib.Tolerance(lib.sprocket_pitch_diameter(12.7e-3, 18)),
        attributes={"chain_pitch_m": 12.7e-3, "roller_diameter_m": 8.51e-3},
    )
    assert lib.check_compatibility(sprocket, chain)["verdict"] == "compatible"
    sprocket.attributes["chain_pitch_m"] = 15.875e-3
    result = lib.check_compatibility(sprocket, chain)
    assert result["verdict"] == "incompatible"
    assert any(issue["code"] == "E_CHAIN_PITCH_MISMATCH" for issue in result["issues"])


def test_bolt_pattern_clearance_hole_rule():
    bolt = lib.find_part("FST-ISO4017-M8x25")
    thread = bolt.find_port("thread")
    pattern = lib.Port(
        id="flange",
        kind="bolt_pattern",
        count=4,
        size=lib.Tolerance(8e-3),
        attributes={"clearance_hole_m": 9.0e-3, "pitch_m": 1.25e-3},
    )
    assert lib.check_compatibility(pattern, thread)["verdict"] == "compatible"
    pattern.attributes["clearance_hole_m"] = 8.0e-3
    result = lib.check_compatibility(pattern, thread)
    assert result["verdict"] == "incompatible"
    assert any(issue["code"] == "E_CLEARANCE_HOLE_TOO_SMALL" for issue in result["issues"])


def test_socket_head_matches_iso273_hole():
    """M8 SHCS must accept the same 9.0 mm ISO 273 medium clearance hole."""
    cap = lib.find_part("FST-ISO4762-M8x40")
    thread = cap.find_port("thread")
    pattern = cap.find_port("clearance_pattern")
    assert lib.check_compatibility(pattern, thread)["verdict"] == "compatible"


def test_wrong_port_kind_never_guessed():
    bearing = lib.find_part("BRG-6202")
    bore = bearing.find_port("bore")
    result = lib.check_compatibility(bore, _gear(24))
    assert result["verdict"] == "incompatible"
    assert any(issue["code"] == "E_PORT_KIND_MISMATCH" for issue in result["issues"])


# ---------------------------------------------------------------------------
#  3. API surface
# ---------------------------------------------------------------------------

def test_api_catalogue_and_compatibility():
    fastapi_testclient = pytest.importorskip("fastapi.testclient")
    import mechanical_library_endpoints as endpoints
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(endpoints.router)
    client = fastapi_testclient.TestClient(app)

    catalogue = client.get("/api/mechanical-library/catalogue")
    assert catalogue.status_code == 200
    payload = catalogue.json()
    assert payload["schema"] == lib.SCHEMA_VERSION
    assert payload["unitSystem"] == "SI"
    assert len(payload["parts"]) == len(lib.CATALOGUE)

    one = client.get("/api/mechanical-library/parts/BRG-6202")
    assert one.status_code == 200
    assert one.json()["part"]["parameters"]["bore_d_m"] == pytest.approx(15e-3, abs=1e-15)

    missing = client.get("/api/mechanical-library/parts/BRG-9999")
    assert missing.status_code == 404

    # A fastener's own clearance pattern accepts its own thread.
    response = client.post(
        "/api/mechanical-library/compatibility",
        json={
            "part_a": "FST-ISO4017-M8x25",
            "port_a": "clearance_pattern",
            "part_b": "FST-ISO4017-M8x25",
            "port_b": "thread",
        },
    )
    assert response.status_code == 200
    assert response.json()["verdict"] == "compatible"

    # A 35 mm bearing outer ring cannot enter a 15 mm bore: the API must say so
    # with a reason instead of returning a success-shaped payload.
    mismatched = client.post(
        "/api/mechanical-library/compatibility",
        json={
            "part_a": "BRG-6202",
            "port_a": "bore",
            "part_b": "BRG-6202",
            "port_b": "outer",
        },
    )
    assert mismatched.status_code == 200
    payload = mismatched.json()
    assert payload["verdict"] == "incompatible"
    assert {issue["code"] for issue in payload["issues"]} >= {"E_FIT_INTERFERENCE"}

    bad_port = client.post(
        "/api/mechanical-library/compatibility",
        json={"part_a": "BRG-6202", "port_a": "nope", "part_b": "BRG-6202", "port_b": "bore"},
    )
    assert bad_port.status_code == 404


# ---------------------------------------------------------------------------
#  4. C++/Python parity (skips loudly when the C++ fixture binary is absent)
# ---------------------------------------------------------------------------

def _find_cpp_binary():
    explicit = os.environ.get("SZM_MECHANICAL_CPP_BIN")
    if explicit and os.path.exists(explicit):
        return explicit
    for candidate in ("test_mechanical_library", "build/test_mechanical_library"):
        found = shutil.which(candidate)
        if found:
            return found
        if os.path.exists(candidate):
            return candidate
    return None


def test_cpp_python_catalogue_parity():
    """The C++ library is authoritative; the Python mirror must match it exactly."""
    binary = _find_cpp_binary()
    if binary is None:
        pytest.skip(
            "C++ fixture binary not found; set SZM_MECHANICAL_CPP_BIN to "
            "run the C++/Python parity check"
        )
    run = subprocess.run([binary], capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "0 failures" in run.stdout

    emitted = subprocess.run(
        [binary, "--emit-json"], capture_output=True, text=True, timeout=120
    )
    assert emitted.returncode == 0, emitted.stderr
    cpp = json.loads(emitted.stdout)

    assert cpp["schema"] == lib.SCHEMA_VERSION
    assert set(cpp["categories"]) == set(lib.categories())
    cpp_parts = {part["partId"]: part for part in cpp["parts"]}
    py_parts = {part.part_id: part for part in lib.CATALOGUE}
    assert set(cpp_parts) == set(py_parts), (
        f"C++ only: {sorted(set(cpp_parts) - set(py_parts))}; "
        f"Python only: {sorted(set(py_parts) - set(cpp_parts))}"
    )

    for part_id, cpp_part in cpp_parts.items():
        py_part = py_parts[part_id]
        assert cpp_part["standard"] == py_part.standard, part_id
        assert cpp_part["sourceKey"] == py_part.source_key, part_id
        assert set(cpp_part["parameters"]) == set(py_part.parameters), part_id
        for name, value in cpp_part["parameters"].items():
            assert value == pytest.approx(py_part.parameters[name], abs=1e-18), (
                f"{part_id}.{name}"
            )
        cpp_ports = {port["id"]: port for port in cpp_part["ports"]}
        py_ports = {port.id: port for port in py_part.ports}
        assert set(cpp_ports) == set(py_ports), f"{part_id} port ids"
        for port_id, cpp_port in cpp_ports.items():
            py_port = py_ports[port_id]
            assert cpp_port["kind"] == py_port.kind, f"{part_id}.{port_id}"
            assert cpp_port["size"]["nominal"] == pytest.approx(
                py_port.size.nominal, abs=1e-18
            ), f"{part_id}.{port_id} nominal"
            assert cpp_port["size"]["upper"] == pytest.approx(
                py_port.size.upper, abs=1e-18
            ), f"{part_id}.{port_id} upper"
            assert cpp_port["size"]["lower"] == pytest.approx(
                py_port.size.lower, abs=1e-18
            ), f"{part_id}.{port_id} lower"
            assert cpp_port["count"] == py_port.count, f"{part_id}.{port_id} count"
            assert set(cpp_port["attributes"]) == set(py_port.attributes), (
                f"{part_id}.{port_id} attributes"
            )
            for name, value in cpp_port["attributes"].items():
                assert value == pytest.approx(py_port.attributes[name], abs=1e-18), (
                    f"{part_id}.{port_id}.{name}"
                )
        assert (cpp_part["mass"] is None) == (py_part.mass is None), (
            f"{part_id} mass availability"
        )
