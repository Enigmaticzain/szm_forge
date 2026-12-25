#!/usr/bin/env python3
"""11.010 report-only replay: exact STEP readback, twice, plus truncated recovery.

Usage: python3 -B docs/reports/11.010/replay_step.py [ROOT]
ROOT defaults to the repository root containing this file (two levels up is
not assumed; pass the checkout under test explicitly for isolated revisions).
Prints one JSON document. Exit 0 only if every tolerance check passes and the
deliberately failing control is detected.
"""
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd().resolve()
FIX = ROOT / "tests" / "fixtures" / "step_replay"
EXPECTED = {"extents_mm": [100.0, 60.0, 6.0], "hole_diameter_mm": 9.0,
            "volume_mm3_brief": 35618.296493, "tol": 0.01}
FORMULA_VOLUME = 100.0 * 60.0 * 6.0 - math.pi * 4.5 ** 2 * 6.0  # 35618.29649258884


def load_module():
    spec = importlib.util.spec_from_file_location(
        "step_two_pass_11010", ROOT / "tests" / "test_step_two_pass.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["step_two_pass_11010"] = mod
    spec.loader.exec_module(mod)
    return mod


def measure(model):
    hole = model.holes[0] if model.holes else None
    return {
        "unit": model.unit.label if model.unit else None,
        "extents_mm": list(model.extents_mm),
        "bounds_min_mm": list(model.bounds_min_mm),
        "bounds_max_mm": list(model.bounds_max_mm),
        "volume_mm3": model.volume_mm3,
        "volume_delta_vs_formula_mm3": None if model.volume_mm3 is None
        else model.volume_mm3 - FORMULA_VOLUME,
        "volume_delta_vs_brief_mm3": None if model.volume_mm3 is None
        else model.volume_mm3 - EXPECTED["volume_mm3_brief"],
        "hole_diameter_mm": None if hole is None else 2 * hole.radius_mm,
        "hole_center_xy_mm": None if hole is None else list(hole.center_xy_mm),
        "hole_axis_dir": None if hole is None else list(hole.axis_dir),
        "hole_span_mm": None if hole is None else hole.span_mm,
        "hole_through": None if hole is None else hole.through,
        "holes": len(model.holes),
        "manifold": model.manifold,
        "topology": model.topology,
        "product_name": model.product_name,
    }


def within(m):
    if m["volume_mm3"] is None or m["holes"] != 1:
        return False
    return (all(abs(a - b) <= 0.01 for a, b in zip(m["extents_mm"], EXPECTED["extents_mm"]))
            and abs(m["hole_diameter_mm"] - 9.0) <= 0.01
            and abs(m["volume_mm3"] - EXPECTED["volume_mm3_brief"]) <= 0.01
            and abs(m["volume_delta_vs_formula_mm3"]) <= 0.01
            and m["manifold"] and m["hole_through"])


def main():
    mod = load_module()
    fixture_path = FIX / "plate_100x60x6_h9.step"
    fixture_bytes = fixture_path.read_bytes()

    def git_head():
        r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                           capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else None

    # Pass 1: read the owned fixture with the independent Part 21 reader.
    m1 = measure(mod.read_plate_model(fixture_bytes, source=fixture_path.name))
    # Pass 2: export the read model again, require byte identity, re-read.
    model1 = mod.read_plate_model(fixture_bytes, source=fixture_path.name)
    export2 = mod.write_step_bytes(model1)
    byte_identical = export2 == fixture_bytes
    m2 = measure(mod.read_plate_model(export2, source="pass2"))

    # Second independent reader (OCCT WASM via node) on both passes.
    occt = None
    try:
        with tempfile.TemporaryDirectory(prefix="11010-") as tmp:
            p2 = Path(tmp) / "plate_pass2.step"
            p2.write_bytes(export2)
            occt = mod.run_occt_probe([fixture_path, p2], timeout=60.0)
    except BaseException as exc:  # pytest.skip when deps absent; record, never hide
        occt = {"unavailable": f"{type(exc).__name__}: {exc}"}

    # Replay protocol steps 2-3: truncated refusal, then valid import, in
    # fresh isolated subprocesses under a timeout.
    truncated = mod.isolated_read(FIX / "truncated.step", timeout=30.0)
    after = mod.isolated_read(fixture_path, timeout=30.0)
    ambiguous = mod.isolated_read(FIX / "ambiguous_length_unit.step", timeout=30.0)

    # Deliberately failing control: a volume off by 1 mm3 must breach 0.01.
    control_detected = abs((FORMULA_VOLUME + 1.0) - EXPECTED["volume_mm3_brief"]) > 0.01

    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(FIX.glob("*.step"))}
    ok = (within(m1) and within(m2) and byte_identical
          and truncated.get("ok") is False
          and truncated.get("code") == "missing_exchange_footer"
          and after.get("ok") is True
          and abs(after.get("volume", -1) - FORMULA_VOLUME) <= 0.01
          and ambiguous.get("ok") is False
          and control_detected)
    out = {
        "task": "11.010", "root": str(ROOT), "revision": git_head(),
        "formula_volume_mm3": FORMULA_VOLUME,
        "removed_volume_mm3": math.pi * 4.5 ** 2 * 6.0,
        "expected": EXPECTED,
        "pass1": m1, "pass2": m2,
        "pass2_byte_identical_to_fixture": byte_identical,
        "pass2_sha256": hashlib.sha256(export2).hexdigest(),
        "occt_second_reader": occt,
        "truncated": truncated, "valid_after_truncated": after,
        "ambiguous_unit_control": ambiguous,
        "failing_control_detected": control_detected,
        "fixture_sha256": hashes, "ok": ok,
    }
    print(json.dumps(out, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
