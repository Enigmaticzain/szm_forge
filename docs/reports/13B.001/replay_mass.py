"""10 mm box through the real CAD route. Run separately on exact and mesh."""
import sys

from fastapi.testclient import TestClient

from cad_service.main import app

CUBE = {"kind": "box", "length": 10, "width": 10, "height": 10}


def measure(client, density):
    data = {"spec": CUBE}
    if density is not None:
        data["density_kg_m3"] = density
    return client.post("/cad/mass-properties", json=data)


def replay(mode):
    representation, limit = {
        "mesh": ("triangulated_solid", 1e-6),
        "exact": ("exact_brep", 1e-9),
    }[mode]
    with TestClient(app) as client:
        for density, expected in [(7850, .00785), (7.85 * 1000, .00785),
                                  (2700, .0027), (None, None), (-1, None), (7850, .00785)]:
            response = measure(client, density)
            if density == -1:
                assert response.status_code == 422
                print("Invalid density rejected with 422")
                continue
            assert response.status_code == 200, response.text
            result = response.json()
            assert result["geometry_representation"] == representation
            assert abs(result["volume_mm3"] - 1000) <= result["absolute_tolerance"]["volume_mm3"]
            if mode == "mesh":
                assert result["watertight"] and result.get("solid_mass_suitable") is not False
            if expected is None:
                assert result.get("mass_kg") is None
            else:
                assert abs(result["mass_kg"] - expected) <= limit
            print(representation, density, result["volume_mm3"], result.get("mass_kg"))


if __name__ == "__main__":
    replay(sys.argv[1])
