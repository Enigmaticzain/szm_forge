#!/usr/bin/env python3
"""Black-box verifier for the two committed Assignment-020 fixtures.

Pure-Python JSON check over the committed files (no SZM code): verifies the
fixture metadata, plate/hole dimensions, occurrence ids, poses, stack
elevation and the incompatible fixture's reported diagnostic. Exit code 0 on
pass, 1 on any failure. Run after regeneration (tools/two_plate_joint_demo).
"""
import json
import sys


def rot_ok(rot):
    x, y, z, w = rot
    return abs(x * x + y * y + z * z + w * w - 1.0) < 1e-9


def check_valid():
    errors = []
    with open('fixtures/assembly/two-plate-joint.valid.json') as f:
        d = json.load(f)
    if d.get('version') != 1:
        errors.append('version != 1')
    if d.get('type') != 'two_plate_bolt':
        errors.append('type wrong')
    plates = d.get('plates', [])
    if len(plates) != 2:
        errors.append('not 2 plates')
    base, moving = plates
    if base['thicknessMm'] != 6.0 or moving['thicknessMm'] != 6.0:
        errors.append('plates are not both 6 mm thick')
    if any(p['holeDiameterMm'] != 9.0 for p in plates):
        errors.append('holes are not 9 mm (M8 medium clearance)')
    if base['pose']['positionMm'] != [0.0, 0.0, 0.0]:
        errors.append(f"base not at origin: {base['pose']['positionMm']}")
    occs = {o['occurrenceId']: o for o in d['occurrences']}
    for want in ['occ-plate-plate-A', 'occ-plate-plate-B', 'occ-bolt-plate-A',
                 'occ-washer-plate-A', 'occ-nut-plate-A']:
        if want not in occs:
            errors.append(f'missing occurrence {want}')
    mg = occs['occ-plate-plate-B']
    if abs(mg['pose']['positionMm'][2] - 6.0) > 1e-9:
        errors.append(f"moving plate bottom face not at interface: {mg['pose']['positionMm']}")
    for oid, expected_z in [('occ-plate-plate-A', 6.0), ('occ-plate-plate-B', 6.0),
                            ('occ-bolt-plate-A', 12.0), ('occ-washer-plate-A', 12.5),
                            ('occ-nut-plate-A', 14.0)]:
        if abs(occs[oid]['zMm'] - expected_z) > 1e-9:
            errors.append(f"{oid} zMm={occs[oid]['zMm']} != {expected_z}")
    for o in d['occurrences']:
        if not rot_ok(o['pose']['rotation']):
            errors.append(f"{o['occurrenceId']} quaternion not unit")
    hw = d['hardware']
    if hw['boltHand'] != 'right' or hw['nutHand'] != 'right':
        errors.append(f"hands wrong: {hw}")
    if hw['designation'] != 'M8':
        errors.append(f"designation wrong: {hw['designation']}")
    if len(d['occurrences']) != 5:
        errors.append('not 5 occurrences')
    if 'Date' in json.dumps(d) or 'timestamp' in json.dumps(d):
        errors.append('document carries timestamp content')
    return errors


def check_incompatible():
    errors = []
    with open('fixtures/assembly/two-plate-joint.incompatible.json') as f:
        d = json.load(f)
    if d['hardware']['boltHand'] != 'right' or d['hardware']['nutHand'] != 'left':
        errors.append(f"hands not right/left: {d['hardware']}")
    diags = d.get('diagnostics', [])
    if not any('opposite-handed' in x for x in diags):
        errors.append(f"diagnostics missing opposite-handed issue: {diags}")
    return errors


def main():
    ok = True
    ve = check_valid()
    print("valid fixture:", "PASS" if not ve else "FAIL")
    for e in ve:
        print("  -", e)
    ok = ok and not ve
    ie = check_incompatible()
    print("incompatible fixture:", "PASS" if not ie else "FAIL")
    for e in ie:
        print("  -", e)
    ok = ok and not ie
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
