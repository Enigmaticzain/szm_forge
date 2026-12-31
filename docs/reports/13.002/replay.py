"""Generate offline conversion factors with Pint and replay the real mesh CAD route."""
import json
from pathlib import Path
import sys

from CoolProp.CoolProp import PropsSI
from fastapi.testclient import TestClient
from pint import UnitRegistry, __version__ as pint_version

from cad_service.main import app

ROOT = Path(__file__).resolve().parents[3]
REG = ROOT / 'webui/src/data/materials.json'
units = UnitRegistry()
factors = {display: round(units.Quantity(1, unit).to('kg/m**3').magnitude, 12)
           for display, unit in [('kg/m³', 'kg/m**3'), ('g/cm³', 'g/cm**3')]}
register = json.loads(REG.read_text())
assert register['propertyRegister']['densityUnits'] == {
    'normalizer': f'Pint {pint_version}', 'toKgM3': factors,
}, factors
assert abs(units.Quantity(7.85, 'g/cm**3').to('kg/m**3').magnitude - 7850) < 1e-9

# Covered water state, independent unit/scale check only; never a solid density source.
water = PropsSI('Dmass', 'T', 293.15, 'P', 101325, 'Water')
assert abs(water - 998.21) < 0.03, water
print(f'Pint factors: {factors}; CoolProp water at 293.15 K, 101325 Pa: {water:.9f} kg/m³')
cube = dict(kind='box', length=10, width=10, height=10)
with TestClient(app) as client:
    results = {}
    for label, density, mass in [('steel', 7850, 0.00785), ('equivalent', 7.85 * factors['g/cm³'], 0.00785),
                                 ('changed', 2700, 0.0027), ('missing', None, None)]:
        body = {'spec': cube, **({'density_kg_m3': density} if density is not None else {})}
        response = client.post('/cad/mass-properties', json=body)
        assert response.status_code == 200, response.text
        result = response.json()
        tol = result['absolute_tolerance']
        assert result['geometry_representation'] == 'triangulated_solid', result
        assert result['watertight'] is True and result.get('solid_mass_suitable') is not False, result
        assert abs(result['volume_mm3'] - 1000) <= tol['volume_mm3'], result
        if mass is None:
            assert result.get('mass_kg') is None, result
        else:
            assert abs(result['mass_kg'] - mass) <= tol['mass_kg'], result
        print(f"{label}: {result['volume_mm3']} mm³; {result.get('mass_kg')} kg; tolerance {tol}")
        results[label] = result
    invalid = client.post('/cad/mass-properties', json={'spec': cube, 'density_kg_m3': -7850})
    assert invalid.status_code == 422, invalid.text
    again = client.post('/cad/mass-properties', json={'spec': cube, 'density_kg_m3': 7850}).json()
    assert again['mass_kg'] == results['steel']['mass_kg']
    print('Negative control: negative density HTTP 422; valid retry still 0.00785 kg')
Path(sys.argv[1]).write_text(json.dumps(results))
