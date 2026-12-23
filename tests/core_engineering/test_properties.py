import json
import pytest

from experimental.core_engineering.properties import validate_property, property_si


MODULUS = {
    "id": "p1", "kind": "youngModulus", "unit": "GPa", "value": 210.0, "status": "authored",
    "source": "synthetic:fixture", "sourceRevision": "1", "revision": 1, "verification": "unverified",
    "material": {"id": "synthetic", "revision": 1}
}


def test_conditional_material_round_trip():
    record = MODULUS | {
        "frame": "grain-x", "environment": "dry", "temperatureRangeK": [290, 300],
        "status": "measured", "method": "synthetic-test", "sampleTimeMs": 100,
        "uncertainty": 2, "tolerance": 4, "validRange": [200, 210], "confidence": "low",
        "material": MODULUS["material"] | {"grade": "demo", "heatTreatment": "fixture:anneal"},
    }
    original = json.loads(json.dumps(record))
    conditions = dict(frame="grain-x", environment="dry", temperature_k=290)
    assert property_si(record, **conditions) == 210e9
    assert record == original
    for changes in [dict(temperature_k=None), dict(temperature_k=301), dict(frame="grain-y"),
                    dict(environment="humid")]:
        with pytest.raises(ValueError):
            property_si(record, **(conditions | changes))


@pytest.mark.parametrize("kind,unit,value,expected", [
    ("density", "g/cm^3", 7.85, 7850), ("temperature", "degC", 0, 273.15),
    ("temperatureDelta", "degC_delta", -20, -20), ("voltage", "mV", 500, .5),
    ("pressure", "MPa", 3, 3e6), ("angularVelocity", "rpm", 60, 6.283185307179586),
])
def test_quantity(kind, unit, value, expected):
    item = MODULUS | dict(kind=kind, unit=unit, value=value)
    assert property_si(item) == pytest.approx(expected, rel=1e-12)


@pytest.mark.parametrize("bad", [
    dict(kind="mass", unit="N"), dict(kind="energy", unit="N*m"),
    dict(kind="temperature", unit="degC_delta"), dict(kind="angularVelocity", unit="Hz"),
    dict(unit="unknown"), dict(kind="unknown"), dict(material=None), dict(revision=True),
    dict(status="derived"), dict(verification="verified"), dict(sourceRevision=" "),
    dict(validRange=[211, 250]), dict(tolerance=-1), dict(temperatureRangeK=[300, 290]),
    dict(precision=None), dict(value=float("nan")), dict(value=True), dict(value=10**500),
    dict(value=0), dict(kind="poissonRatio", unit="-", value=.5), dict(unexpected=True),
])
def test_invalid_property(bad):
    with pytest.raises(ValueError):
        validate_property(MODULUS | bad)


def test_inactive_values_do_not_supply_numbers():
    for changes in [dict(status="invalid", value=None, reason="bad units"),
                    dict(status="unavailable", value=None, reason="awaiting test"),
                    dict(status="historical"), dict(verification="rejected")]:
        validate_property(MODULUS | changes)
        with pytest.raises(ValueError):
            property_si(MODULUS | changes)
    with pytest.raises(ValueError):
        validate_property(MODULUS | dict(status="unavailable", reason="missing"))


def test_single_material_authority_after_save(tmp_path):
    from cad_service.part_contract import load_part_contract
    from experimental.core_engineering.project import Project, envelope, validate
    from experimental.core_engineering.storage import open_copy, save

    data = envelope("test-project", load_part_contract())
    definition = data["parts"]["definitions"][0]
    mat = definition["material"]
    ref = dict(id=mat["materialId"], revision=mat["revision"])
    item = MODULUS | {"material": ref}
    row = dict(kind="property", owner=definition["definitionId"], id=item["id"],
               source=item["source"], version=1, payload=item)
    data["records"].append(row)
    target = tmp_path / "plate.json"
    save(Project(data), target)
    assert open_copy(target).snapshot()["records"] == [row]
    row["owner"] = data["parts"]["occurrences"][0]["instanceId"]
    with pytest.raises(ValueError, match="definition owner"):
        validate(data)
    row["owner"] = definition["definitionId"]
    row["payload"] = item | {"material": ref | {"revision": ref["revision"] + 1}}
    with pytest.raises(ValueError, match="revision"):
        validate(data)
    row["payload"] = item | dict(kind="density", value=mat["densityKgM3"], unit="kg/m^3")
    with pytest.raises(ValueError, match="density"):
        validate(data)
