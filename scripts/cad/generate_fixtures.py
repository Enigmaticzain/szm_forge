#!/usr/bin/env python3
"""Generate the version-controlled CAD fixtures used by the test suite.

The fixtures are produced by the authoritative OpenCascade kernel, so their
expected values are analytic (documented in ``expected_properties.json``) rather
than "whatever the code printed". Re-run with::

    python scripts/cad/generate_fixtures.py

Requires the kernel (OCP) and, on headless machines, a GL stub (see
``scripts/cad/headless_gl_stub.sh``).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from cad_kernel import exchange, occt, operations, properties  # noqa: E402
from cad_kernel.document import KernelDocument  # noqa: E402

FIXTURE_DIR = ROOT / "ai_service" / "tests" / "fixtures" / "cad"


def main() -> int:
    info = occt.occt_info()
    if not info["available"]:
        print(f"OpenCascade unavailable: {info['error']}", file=sys.stderr)
        return 1

    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)

    plate = occt.make_box(60.0, 40.0, 10.0)
    hole = occt.make_cylinder(4.0, 10.0, origin=(10.0, 10.0, 0.0))
    plate_with_hole = operations.boolean("cut", plate, hole)
    plate_path = FIXTURE_DIR / "plate_with_hole.step"
    plate_export = exchange.export_step(plate_with_hole, str(plate_path), schema="AP214IS")

    document = KernelDocument("fixture_assembly")
    block = document.add_box(30.0, 20.0, 10.0, name="Block")
    pin = document.add_cylinder(3.0, 25.0, origin=(15.0, 10.0, -5.0), name="Pin")
    document.recompute()
    assembly_path = FIXTURE_DIR / "multi_part_assembly.step"
    assembly_export = exchange.export_step(
        None, str(assembly_path),
        named_shapes=[(document.feature(block.id).name, document.body(block.id)),
                      (document.feature(pin.id).name, document.body(pin.id))],
    )

    plate_volume = 60.0 * 40.0 * 10.0 - math.pi * 16.0 * 10.0
    plate_area = (2 * (60.0 * 40.0 + 60.0 * 10.0 + 40.0 * 10.0)
                  - 2 * math.pi * 16.0 + 2 * math.pi * 4.0 * 10.0)
    payload = {
        "generated_by": "scripts/cad/generate_fixtures.py",
        "kernel": info["kernel"],
        "kernel_version": info["version"],
        "license": info["license"],
        "units": "mm",
        "fixtures": {
            "plate_with_hole": {
                "file": plate_path.name,
                "description": "60 x 40 x 10 mm plate with a through hole, diameter 8 mm at (10, 10)",
                "analytic": {
                    "volume_mm3": plate_volume,
                    "surface_area_mm2": plate_area,
                    "center_of_mass_script": "volume-weighted first moment",
                },
                "measured": properties.mass_properties(plate_with_hole),
                "export": plate_export["declaration"],
            },
            "multi_part_assembly": {
                "file": assembly_path.name,
                "description": "Two named products: Block 30x20x10 mm, Pin diameter 6 mm x 25 mm",
                "measured": {
                    "block_volume_mm3": properties.volume(document.body(block.id)),
                    "pin_volume_mm3": properties.volume(document.body(pin.id)),
                },
                "expected": {
                    "block_volume_mm3": 30.0 * 20.0 * 10.0,
                    "pin_volume_mm3": math.pi * 9.0 * 25.0,
                },
                "export": assembly_export["declaration"],
            },
        },
        "tolerance": {
            "volume_relative": 1e-8,
            "area_relative": 1e-8,
            "centroid_absolute_mm": 1e-6,
            "rationale": (
                "OCCT integrates analytic surfaces exactly; observed relative error is ~1e-10 "
                "(floating point and 6-decimal reporting). 1e-8 leaves ~100x margin while "
                "remaining far tighter than any tessellated approximation."
            ),
        },
    }
    expected_path = FIXTURE_DIR / "expected_properties.json"
    expected_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "plate_step_bytes": plate_path.stat().st_size,
        "assembly_step_bytes": assembly_path.stat().st_size,
        "expected": str(expected_path),
        "kernel": info["version"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
