#!/usr/bin/env python3
"""Independent DXF metrology checker for assignment 006 (F01).

Purpose
-------
Measure the DXF fixture pack *without* using the TypeScript importer, so a
defect in `desktop-ui/src/offline/dxfImport.ts` cannot certify itself. The checker:

  1. reads `$INSUNITS` itself from the group-code stream,
  2. extracts the polyline vertices itself,
  3. measures every edge in millimetres,
  4. compares against the expected values in `tests/fixtures/dxf/README.md`,
  5. prints a machine-readable JSON report and exits non-zero on any mismatch.

It also runs the acceptance mirror from MISTAKES.md F01: on the historical
implementation the 10 mm and 100 mm squares both arrived as 168 mm edges because
a 360 x 240 "viewport" factor was written into the coordinates. That legacy
transform is reproduced here (`--legacy-fit`) so the reviewer can see the defect
and its closure side by side.

Usage
-----
    python3 scripts/measure_dxf_fixtures.py                 # fixture pack only
    python3 scripts/measure_dxf_fixtures.py --legacy-fit    # also show the F01 defect
    python3 scripts/measure_dxf_fixtures.py --json out.json

No third-party packages are required (ezdxf is optional and not needed).
Units are millimetres; tolerances are absolute and stated per check.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "desktop-ui" / "tests" / "fixtures" / "dxf"

# $INSUNITS -> millimetres per drawing unit (subset, exact definitions)
INSUNITS_MM = {
    1: 25.4,
    2: 304.8,
    4: 1.0,
    5: 10.0,
    6: 1000.0,
    10: 914.4,
}

# Expected physical measurements; edge lengths in millimetres, abs tolerance.
EXPECTED = {
    "square-10mm.dxf": {"unit": "mm", "edges_mm": [10.0] * 4, "tol_mm": 1e-6},
    "square-100mm.dxf": {"unit": "mm", "edges_mm": [100.0] * 4, "tol_mm": 1e-6},
    "square-1inch.dxf": {"unit": "in", "edges_mm": [25.4] * 4, "tol_mm": 0.01},
    "square-1inch-unitless.dxf": {"unit": "unitless", "edges_mm": None, "tol_mm": None},
}

LEGACY_VIEWPORT = (360.0, 240.0)  # the old ModernApp call: profileToSketchSegments(p, 360, 240)
LEGACY_MARGIN = 0.15


@dataclass
class DxfEntity:
    kind: str
    vertices: list[tuple[float, float]] = field(default_factory=list)
    closed: bool = False


@dataclass
class DxfDraw:
    insunits: int | None
    entities: list[DxfEntity]


def read_pairs(text: str) -> list[tuple[int, str]]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    pairs: list[tuple[int, str]] = []
    i = 0
    while i + 1 < len(lines):
        raw = lines[i].strip()
        try:
            code = int(raw)
        except ValueError:
            i += 1
            continue
        pairs.append((code, lines[i + 1]))
        i += 2
    return pairs


def read_insunits(pairs: list[tuple[int, str]]) -> int | None:
    for i in range(len(pairs) - 1):
        if pairs[i][0] == 9 and pairs[i][1].strip() == "$INSUNITS":
            try:
                return int(pairs[i + 1][1].strip())
            except ValueError:
                return None
    return None


def read_entities(pairs: list[tuple[int, str]]) -> list[DxfEntity]:
    entities: list[DxfEntity] = []
    in_entities = False
    i = 0
    while i < len(pairs):
        code, value = pairs[i]
        v = value.strip()
        if code == 2 and v == "ENTITIES" and i and pairs[i - 1][1].strip() == "SECTION":
            in_entities = True
            i += 1
            continue
        if code == 0 and v == "ENDSEC":
            in_entities = False
            i += 1
            continue
        if not in_entities:
            i += 1
            continue

        if code == 0 and v == "LWPOLYLINE":
            entity = DxfEntity("LWPOLYLINE")
            x = None
            i += 1
            while i < len(pairs) and pairs[i][0] != 0:
                c, val = pairs[i][0], pairs[i][1].strip()
                if c == 70:
                    entity.closed = bool(int(val) & 1)
                elif c == 10:
                    x = float(val)
                elif c == 20 and x is not None:
                    entity.vertices.append((x, float(val)))
                    x = None
                i += 1
            entities.append(entity)
            continue

        if code == 0 and v == "POLYLINE":
            entity = DxfEntity("POLYLINE")
            i += 1
            pending: list[float] = []
            while i < len(pairs):
                c, val = pairs[i][0], pairs[i][1].strip()
                if c == 0 and val == "SEQEND":
                    i += 1
                    break
                if c == 0 and val == "VERTEX":
                    if len(pending) == 2:
                        entity.vertices.append((pending[0], pending[1]))
                    pending = []
                    i += 1
                    continue
                if c == 0:
                    break
                if c == 10:
                    pending = [float(val)] + pending[1:]
                elif c == 20 and pending:
                    pending = [pending[0], float(val)]
                elif c == 70 and not pending:
                    entity.closed = bool(int(val) & 1)
                i += 1
            if len(pending) == 2:
                entity.vertices.append((pending[0], pending[1]))
            entities.append(entity)
            continue

        i += 1
    return entities


def parse(text: str) -> DxfDraw:
    pairs = read_pairs(text)
    return DxfDraw(insunits=read_insunits(pairs), entities=read_entities(pairs))


def edge_lengths_mm(vertices: list[tuple[float, float]], closed: bool, scale: float) -> list[float]:
    pts = [(x * scale, y * scale) for x, y in vertices]
    lengths = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    if closed and len(pts) > 1:
        lengths.append(math.dist(pts[-1], pts[0]))
    return lengths


def legacy_fit_scale(vertices: list[tuple[float, float]], viewport=LEGACY_VIEWPORT) -> float:
    xs = [p[0] for p in vertices]
    ys = [p[1] for p in vertices]
    w = max(max(xs) - min(xs), 1e-9)
    h = max(max(ys) - min(ys), 1e-9)
    return min(viewport[0] * (1 - 2 * LEGACY_MARGIN) / w, viewport[1] * (1 - 2 * LEGACY_MARGIN) / h)


def check_fixture(path: Path, expected: dict) -> dict:
    text = path.read_text()
    draw = parse(text)
    declared = draw.insunits
    scale = INSUNITS_MM.get(declared) if declared is not None else None
    result: dict = {
        "file": path.name,
        "insunits": declared,
        "expected_unit": expected["unit"],
        "tolerance_mm": expected["tol_mm"],
        "checks": [],
        "discrepancies": [],
    }

    if scale is None:
        result["checks"].append("unit declared by header: DEFERRED (importer must ask the user)")
        if expected["edges_mm"] is not None:
            result["discrepancies"].append("fixture should declare a usable unit but does not")
        return result

    result["scale_to_mm"] = scale
    if not draw.entities:
        result["discrepancies"].append("no polyline entities found")
        return result

    entity = draw.entities[0]
    lengths = edge_lengths_mm(entity.vertices, entity.closed, scale)
    result["measured_edges_mm"] = [round(v, 9) for v in lengths]

    legacy = legacy_fit_scale(entity.vertices)
    result["legacy_fit_edges_mm"] = [
        round(v * legacy, 6) for v in lengths
    ]

    if expected["edges_mm"] is None:
        return result

    if len(lengths) != len(expected["edges_mm"]):
        result["discrepancies"].append(
            f"expected {len(expected['edges_mm'])} edges, measured {len(lengths)}"
        )
        return result

    for index, (measured, want) in enumerate(zip(lengths, expected["edges_mm"])):
        delta = abs(measured - want)
        ok = delta <= expected["tol_mm"]
        result["checks"].append(
            f"edge {index + 1}: measured {measured:.6f} mm, expected {want:.6f} mm, "
            f"|Δ| {delta:.2e} mm (tol {expected['tol_mm']}) → {'PASS' if ok else 'FAIL'}"
        )
        if not ok:
            result["discrepancies"].append(
                f"edge {index + 1} measured {measured:.6f} mm, expected {want:.6f} mm"
            )
    return result


def legacy_defect_report() -> dict:
    """Reproduce the F01 defect with the historical viewport multiplier."""
    rows = []
    for name, authored in (("10 mm authored", 10.0), ("100 mm authored", 100.0)):
        vertices = [(0.0, 0.0), (authored, 0.0), (authored, authored), (0.0, authored)]
        scale = legacy_fit_scale(vertices)
        rows.append(
            {
                "drawing": name,
                "authored_edge_mm": authored,
                "legacy_model_edge_mm": round(authored * scale, 6),
                "legacy_fit_scale": round(scale, 6),
            }
        )
    equal = abs(rows[0]["legacy_model_edge_mm"] - rows[1]["legacy_model_edge_mm"]) < 1e-6
    return {
        "description": "Historical profileToSketchSegments(profile, 360, 240) wrote the fit "
                       "factor into model coordinates; both sizes collapsed to the same edge.",
        "rows": rows,
        "both_sizes_collapsed": equal,
        "expected_after_fix_mm": {"10 mm drawing": 10.0, "100 mm drawing": 100.0},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fixtures", type=Path, default=FIXTURES, help="fixture directory")
    parser.add_argument("--legacy-fit", action="store_true", help="also report the historical F01 defect")
    parser.add_argument("--json", type=Path, default=None, help="write the report to this path")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="negative control: relabel the 100 mm fixture as metres and confirm the checker fails",
    )
    args = parser.parse_args()

    if not args.fixtures.is_dir():
        print(f"Fixture directory not found: {args.fixtures}", file=sys.stderr)
        return 2

    report: dict = {
        "checker": "scripts/measure_dxf_fixtures.py",
        "units": "mm",
        "tolerances": "absolute, per fixture (see MISTAKES.md F01 acceptance)",
        "fixtures_dir": str(args.fixtures.relative_to(ROOT)) if args.fixtures.is_relative_to(ROOT) else str(args.fixtures),
        "results": [],
        "missing_fixtures": [],
    }

    for name, expected in EXPECTED.items():
        path = args.fixtures / name
        if not path.exists():
            report["missing_fixtures"].append(name)
            continue
        report["results"].append(check_fixture(path, expected))

    if args.legacy_fit:
        report["f01_legacy_defect"] = legacy_defect_report()

    if args.self_test:
        source = (args.fixtures / "square-100mm.dxf").read_text()
        # Same geometry, dishonest header: a 100 mm drawing declared in metres.
        mislabelled = source.replace("  9\n$INSUNITS\n 70\n4", "  9\n$INSUNITS\n 70\n6")
        draw = parse(mislabelled)
        scale = INSUNITS_MM.get(draw.insunits or -1, 1.0)
        measured = edge_lengths_mm(draw.entities[0].vertices, draw.entities[0].closed, scale)
        caught = any(abs(value - 100.0) > EXPECTED["square-100mm.dxf"]["tol_mm"] for value in measured)
        report["negative_control"] = {
            "description": "square-100mm.dxf relabelled $INSUNITS=6 (metres)",
            "declared_units_per_mm": scale,
            "measured_edges_mm": [round(v, 6) for v in measured],
            "checker_rejected": caught,
        }
        if not caught:
            report["missing_fixtures"].append("negative control was not detected")

    failed = bool(report["missing_fixtures"]) or any(r["discrepancies"] for r in report["results"])
    report["status"] = "FAIL" if failed else "PASS"

    print(json.dumps(report, indent=2))
    if args.json:
        args.json.write_text(json.dumps(report, indent=2) + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
