"""Run from a product checkout: python -B precision.py exact|mesh|readers."""
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path.cwd()))
PACK = Path('tests/fixtures/metrology').resolve()


def readers():
    from scripts.check_metrology import run
    usd = 'square_100mm.usda'
    clean = run(PACK, usd=PACK / usd)
    print('reference', clean['ok'], clean['discrepancies'])
    passed = clean['ok']
    for name, old, new, label, bounds, size in [
        (usd, 'metersPerUnit = 0.001', 'metersPerUnit = 1',
         'usd.meters_per_unit', 'usd.world_bounds_mm', 100000),
        ('square_100mm.dxf', '$INSUNITS\n70\n4', '$INSUNITS\n70\n1',
         'square_100mm.dxf.unit_code', 'square_100mm.dxf.bounds_mm', 2540),
    ]:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / 'pack'
            shutil.copytree(PACK, copy)
            file = copy / name
            data = file.read_bytes()
            if b'\r\n' in data:
                old, new = (s.replace('\n', '\r\n') for s in (old, new))
            if data.count(old.encode()) != 1:
                raise ValueError(name)
            file.write_bytes(data.replace(old.encode(), new.encode()))
            result = run(copy, usd=copy / usd)
            errors = {d['path']: d['actual'] for d in result['discrepancies']}
            print(name, errors)
            passed &= (not result['ok'] and label in errors and
                       any(k.startswith(bounds) and v == size for k, v in errors.items()))
    return passed


def measure(exact):
    from fastapi.testclient import TestClient
    from cad_service.main import app, STEP_CAPABLE
    if STEP_CAPABLE != exact:
        raise RuntimeError('requested backend unavailable; no fallback allowed')
    pack = json.loads((PACK / 'cad_service_cases.json').read_text())
    if pack['units'] != 'mm':
        raise ValueError('expected mm')
    client = TestClient(app)
    vt, bt = (1e-5, 1e-6) if exact else (3, .25)
    passed = True
    for name, target in [('control', 36000), ('drilled', 36000 - math.pi * 4.5**2 * 6)]:
        res = client.post('/cad/mass-properties', json=pack['cases'][name])
        res.raise_for_status()
        body = res.json()
        box = body['bounding_box_mm']
        delta = body['volume_mm3'] - target
        errors = [abs(x - y) for key, ref in [('min', [-50,-30,0]), ('max', [50,30,6])]
                  for x, y in zip(box[key], ref, strict=True)]
        valid = (body['brep_valid'] and body['solid_count'] == 1 if exact else body['watertight'])
        method = 'OpenCascade_GProp' if exact else 'mesh_integration'
        ok = (valid and body['exact'] is exact and body['measurement_method'] == method
              and abs(delta) <= vt and all(e <= bt for e in errors))
        print(name, res.status_code, body['measurement_method'], body['volume_mm3'], delta, max(errors), ok)
        passed &= ok
    for closed in (True, False):
        spec = dict(kind='sketch', points=[[0,0],[100,0],[100,60]], closed=closed, height=6)
        res = client.post('/cad/mass-properties', json={'spec': spec})
        body = res.json()
        print('F15', closed, res.status_code, body.get('volume_mm3'), body.get('detail'))
        if closed:
            passed &= res.status_code == 200 and abs(body['volume_mm3'] - 18000) <= vt
        else:
            passed &= (res.status_code == 422 and 'volume_mm3' not in body
                       and 'open sketch' in str(body.get('detail')).lower())
    return passed


if __name__ == '__main__':
    mode, = sys.argv[1:]
    if mode not in ('mesh', 'exact', 'readers'):
        raise SystemExit('expected mesh, exact or readers')
    sys.exit(0 if (readers() if mode == 'readers' else measure(mode == 'exact')) else 1)
