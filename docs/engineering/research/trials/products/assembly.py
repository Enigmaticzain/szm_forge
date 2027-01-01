"""Separate mesh recomputation from the requirement to reject conflicting evidence."""

import argparse
import json
from math import isclose
from unittest.mock import patch

from fastapi.testclient import TestClient

from cad_service import main


def probe(backend):
    box = dict(kind="box", length=100, width=60, height=6)
    request = dict(
        spec=dict(kind="assembly", items=[dict(spec=box, x=x) for x in (-60, 60)]),
        density_kg_m3=7500,
    )
    endpoint = "/cad/assembly-report"
    outcomes = {}
    with TestClient(main.app) as client:
        original = main._measure_spec(main.BoxSpec(**box), 7500)
        expected = {"mesh": "triangulated_solid", "exact": "exact_brep"}[backend]
        if original["geometry_representation"] != expected:
            raise RuntimeError(f"Expected {expected} from the selected backend")
        clean = client.post(endpoint, json=request).raise_for_status().json()
        total = clean["total"]
        center = clean["system"]["center_of_mass_mm"]
        volume = 2 * 100 * 60 * 6
        mass = volume * 1e-9 * 7500
        # Parallel axes for two equal plates translated by ±60 mm along x.
        x, y, z, offset = 0.100, 0.060, 0.006, 0.060
        reference = [
            mass * (y * y + z * z) / 12,
            mass * ((x * x + z * z) / 12 + offset**2),
            mass * ((x * x + y * y) / 12 + offset**2),
        ]
        tensor = clean["system"]["inertia_kg_m2"]
        if (
            clean["geometry_representation"] != expected
            or total["count"] != 2
            or not isclose(total["volume_mm3"], volume, abs_tol=1e-4, rel_tol=0)
            or not isclose(total["mass_kg"], mass, abs_tol=1e-12, rel_tol=0)
            or len(center) != 3
            or not all(abs(c) <= 1e-9 for c in center)
            or len(tensor) != 3
            or not all(len(row) == 3 for row in tensor)
            or not all(
                isclose(v, reference[i] if i == j else 0, rel_tol=0, abs_tol=1e-12)
                for i, row in enumerate(tensor)
                for j, v in enumerate(row)
            )
        ):
            raise AssertionError("unexpected clean assembly")
        for field, value in (
            ("center_of_mass_mm", [1100, 0, 0]),
            ("volume_mm3", 1),
            ("mass_kg", 80),
        ):
            with patch.object(
                main, "_measure_spec", return_value={**original, field: value}
            ) as spy:
                response = client.post(endpoint, json=request)
            spy.assert_called()
            body = response.json()
            matches = body == clean
            if response.status_code == 422:
                detail = body["detail"]
                if (
                    detail["code"] != "INVALID_ENGINEERING_RESULT"
                    or detail["kind"] != "assembly_report"
                ):
                    raise AssertionError(f"unexpected refusal for {field}")
            if response.status_code != 422 and not (response.status_code == 200 and matches):
                raise AssertionError(f"unexpected report for {field}")
            outcomes[field] = dict(
                injected=value,
                status=response.status_code,
                matches_clean=matches,
                calls=spy.call_count,
                reason=body["detail"]["reason"] if response.status_code == 422 else None,
            )
    return dict(
        representation=expected,
        inertia_kg_m2=tensor,
        mass_kg=total["mass_kg"],
        volume_mm3=total["volume_mm3"],
        center_mm=center,
        observations=outcomes,
        all_refused=all(row["status"] == 422 for row in outcomes.values()),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("mesh", "exact"), default="mesh")
    report = probe(parser.parse_args().backend)
    print(json.dumps(report, indent=2))
    if not report["all_refused"]:
        raise SystemExit(1)
