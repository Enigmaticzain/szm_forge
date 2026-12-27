"""Separate mesh recomputation from the requirement to reject conflicting evidence."""

import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from cad_service import main


def probe():
    box = dict(kind="box", length=100, width=60, height=6)
    request = dict(
        spec=dict(kind="assembly", items=[dict(spec=box, x=x) for x in (-60, 60)]),
        density_kg_m3=7500,
    )
    endpoint = "/cad/assembly-report"
    outcomes = {}
    with TestClient(main.app) as client:
        original = main._measure_spec(main.BoxSpec(**box), 7500)
        if original["geometry_representation"] != "triangulated_solid":
            raise RuntimeError("This diagnostic requires the mesh fallback")
        clean = client.post(endpoint, json=request).raise_for_status().json()
        total = clean["total"]
        center = clean["system"]["center_of_mass_mm"]
        volume = 2 * 100 * 60 * 6
        if (
            total["volume_mm3"] != volume
            or abs(total["mass_kg"] - volume * 1e-9 * 7500) > 1e-12
            or center != [0, 0, 0]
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
            matches = response.json() == clean
            if response.status_code != 422 and not (response.status_code == 200 and matches):
                raise AssertionError(f"unexpected report for {field}")
            outcomes[field] = dict(
                injected=value,
                status=response.status_code,
                matches_clean=matches,
                calls=spy.call_count,
            )
    return dict(
        mass_kg=total["mass_kg"],
        volume_mm3=total["volume_mm3"],
        center_mm=center,
        observations=outcomes,
        all_refused=all(row["status"] == 422 for row in outcomes.values()),
    )


if __name__ == "__main__":
    report = probe()
    print(json.dumps(report, indent=2))
    if not report["all_refused"]:
        raise SystemExit(1)
