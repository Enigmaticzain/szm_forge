import { describe, expect, it } from 'vitest';
import { defaultParametricConfig, parametricEnvelope } from '../../components/library/parametricComponents';
import { createParametricGeometry, geometryVolumeMm3 } from '../../components/library/parametricGeometry';
import { materialDensity } from '../../components/library/parametricComponents';
import { createSession, inventorySummary, parseSession, serialiseSession, workshopReducer } from './session';
import { getCatalogItem } from './catalog';

describe('editable workshop components', () => {
  it('lists every parametric kind in the store room', () => {
    for (const kind of ['hex-bolt', 'socket-head-screw', 'set-screw', 'hex-nut', 'lock-nut', 'washer', 'flat-head-screw', 'shaft', 'spacer', 'flange', 'spur-gear', 'bearing', 'key', 'dowel-pin'] as const) {
      const item = getCatalogItem(`editable-${kind}`);
      expect(item?.parametricKind).toBe(kind);
      const envelope = parametricEnvelope(defaultParametricConfig(kind));
      expect(item?.footprint.x).toBeCloseTo(envelope.x / 1000);
    }
  });

  it('places, edits, persists and restores a component recipe', () => {
    const config = defaultParametricConfig('hex-bolt');
    let session = workshopReducer(createSession('Fasteners'), {
      type: 'place', catalogId: 'editable-hex-bolt', parametric: config, massKg: 0.012,
    });
    expect(session.placed[0].parametric).toEqual(config);
    expect(session.placed[0].massKg).toBe(0.012);
    expect(inventorySummary(session).totalMassKg).toBe(0.012);

    const longer = { ...config, values: { ...config.values, length: 80 } };
    session = workshopReducer(session, {
      type: 'updateParametric', instanceId: session.placed[0].instanceId, parametric: longer, massKg: 0.025,
    });
    expect(session.placed[0].parametric?.values.length).toBe(80);
    const restored = parseSession(serialiseSession(session));
    expect(restored.placed[0].parametric).toEqual(longer);
    expect(restored.placed[0].massKg).toBe(0.025);
  });

  it('uses the edited geometry and material for the workshop mass estimate', () => {
    const config = defaultParametricConfig('spacer');
    const geometry = createParametricGeometry(config);
    const massKg = geometryVolumeMm3(geometry) * materialDensity(String(config.values.materialGrade)) / 1e9;
    expect(massKg).toBeGreaterThan(0);
    let session = workshopReducer(createSession(), {
      type: 'place', catalogId: 'editable-spacer', parametric: config, massKg,
    });
    expect(inventorySummary(session).totalMassKg).toBeCloseTo(massKg, 3);
    expect(session.placed[0].massKg).toBe(massKg);
    geometry.dispose();
  });

  it('ignores invalid recipe updates and rejects corrupt imports', () => {
    const config = defaultParametricConfig('washer');
    const session = workshopReducer(createSession(), {
      type: 'place', catalogId: 'editable-washer', parametric: config,
    });
    const invalid = { ...config, values: { ...config.values, innerDiameter: 100 } };
    expect(workshopReducer(session, {
      type: 'updateParametric', instanceId: session.placed[0].instanceId, parametric: invalid,
    })).toBe(session);
    const corrupt = JSON.parse(serialiseSession(session));
    corrupt.placed[0].parametric = invalid;
    expect(() => parseSession(JSON.stringify(corrupt))).toThrow(/invalid parametric/);
  });
});
