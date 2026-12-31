import { describe, expect, it, vi } from 'vitest';
import {
  answerPartMass,
  describePartAnswer,
  formatPartNumber,
  isPartMassQuestion,
  massGramsFrom,
  parseDensityFollowUp,
  type PartAnswerPart,
  type PartMeasurement,
} from './partAnswer';
import {
  buildPartEvidenceInput,
  initialPartEvidence,
  parsePartEvidenceResponse,
  type PartEvidence,
  type PartMaterial,
} from '../components/BodyDesign/partEvidence';

/**
 * 7800 kg/m³ test catalogue. `CustomMaterial` is structurally a `PartMaterial`
 * with a source, so the same entry is accepted by the 3.003 adapter.
 */
const steel: PartMaterial & { source: string } = {
  id: 'steel-7800',
  name: 'Test steel 7800',
  density: 7800,
  source: 'Test catalogue',
  provenance: 'authored',
  revision: 1,
};

/** The same occurrence, authored twice: 10 mm and 0.01 m must be the same solid. */
const metreCube: PartAnswerPart = {
  id: 'cube-occurrence',
  name: 'Cube',
  type: 'box',
  position: { x: 0, y: 0, z: 0 },
  size: { x: 0.01, y: 0.01, z: 0.01 },
  lengthUnit: 'm',
  materialId: steel.id,
};

const millimetreCube: PartAnswerPart = {
  ...metreCube,
  size: { x: 10, y: 10, z: 10 },
  lengthUnit: 'mm',
};

/**
 * F20 control. This is the removed Set 4 rule: raw scene coordinates were
 * treated as millimetres. The authored 0.01 m cube is 10 mm on each side, but
 * the rule multiplies 0.01 × 0.01 × 0.01 as if it were 1e-6 mm³.
 */
function legacyRawCoordinateMassG(size: { x: number; y: number; z: number }, densityKgM3: number): number {
  return size.x * size.y * size.z * densityKgM3 / 1_000_000;
}

describe('10.004 · local part mass answers cite their measurement', () => {
  it('F20 control: the removed raw-coordinate rule gives 7.8e-9 g where the repaired answer gives 7.8 g', async () => {
    const legacyMassG = legacyRawCoordinateMassG(metreCube.size, 7800);

    // First diverging value: the removed rule reports a 1e-6 mm³ solid, the
    // adapter reports the authored 1000 mm³ solid.
    expect(legacyMassG / 7.8e-9).toBeCloseTo(1, 12);
    expect(legacyMassG).toBeLessThan(1e-6);

    const repaired = await answerPartMass(metreCube, { materials: [steel] });
    expect(repaired.status).toBe('resolved');
    if (repaired.status !== 'resolved') return;
    expect(repaired.geometry.volumeMm3).toBe(1000);
    expect(repaired.volumeMm3).toBe(1000);
    expect(repaired.massG).toBeCloseTo(7.8, 12);
    expect(repaired).toMatchObject({
      occurrenceId: 'cube-occurrence',
      partName: 'Cube',
      units: { authored: 'm', dimensions: 'mm', volume: 'mm³', mass: 'g', density: 'kg/m³' },
      mass: { value: 7.8, unit: 'g' },
      density: { value: 7800, unit: 'kg/m³', sourceKind: 'stored-material', assumed: false },
      method: { id: 'analytic-solid' },
    });
  });

  it('does not promote a material with omitted provenance to authored evidence', async () => {
    const result = await answerPartMass(millimetreCube, {
      materials: [{ ...steel, provenance: undefined }],
    });
    expect(result.status).toBe('resolved');
    if (result.status !== 'resolved') return;
    expect(result.density).toMatchObject({
      provenance: 'unverified',
      sourceKind: 'unverified-catalogue',
    });
    expect(result.notes.join(' ')).toMatch(/unverified material catalogue/);
  });

  it('keeps explicit occurrence density evidence authored instead of calling it an unverified catalogue', async () => {
    const result = await answerPartMass({
      ...millimetreCube,
      materialSelection: {
        materialId: steel.id,
        temperatureC: 20,
        densityOverride: {
          value: 1234,
          unit: 'kg/m³',
          source: 'Occurrence fixture alloy',
          sourceRevision: 'occurrence-r1',
          registerRevision: null,
          evidence: 'synthetic-estimate',
          temperatureRangeC: [0, 100],
        },
      },
    }, { materials: [steel] });
    expect(result.status).toBe('resolved');
    if (result.status !== 'resolved') return;
    expect(result.density).toMatchObject({
      value: 1234,
      source: 'Occurrence fixture alloy',
      provenance: 'authored',
      sourceKind: 'stored-material',
      assumed: false,
    });
    expect(result.notes.join(' ')).not.toMatch(/unverified material catalogue/);
    expect(describePartAnswer(result)).not.toMatch(/unverified catalogue/);
  });

  it('resolves 0.01 m and 10 mm at 7800 kg/m³ to the same 7.8 g, then 20 mm to 15.6 g', async () => {
    const metres = await answerPartMass(metreCube, { materials: [steel] });
    const millimetres = await answerPartMass(millimetreCube, { materials: [steel] });
    expect(metres.status).toBe('resolved');
    expect(millimetres.status).toBe('resolved');
    if (metres.status !== 'resolved' || millimetres.status !== 'resolved') return;

    expect(formatPartNumber(metres.massG)).toBe('7.8');
    expect(formatPartNumber(millimetres.massG)).toBe('7.8');
    expect(metres.geometry.dimensionsMm).toEqual({ x: 10, y: 10, z: 10 });
    expect(millimetres.geometry.dimensionsMm).toEqual({ x: 10, y: 10, z: 10 });
    expect(metres.volumeMm3).toBe(millimetres.volumeMm3);
    // The answer is bound to the occurrence, the authored unit and its revision.
    expect(metres.revisionSource).toBe('input-fingerprint');
    expect(metres.revision).toBe(metres.partFingerprint);
    expect(metres.units.authored).toBe('m');
    expect(millimetres.units.authored).toBe('mm');
    expect(metres.evidenceRevision).toMatch(/^part-[\da-f]{8}$/);

    const edited = await answerPartMass(
      { ...millimetreCube, size: { x: 20, y: 10, z: 10 } },
      { materials: [steel] },
    );
    expect(edited.status).toBe('resolved');
    if (edited.status !== 'resolved') return;
    expect(edited.volumeMm3).toBe(2000);
    expect(formatPartNumber(edited.massG)).toBe('15.6');
    expect(edited.partFingerprint).not.toBe(millimetres.partFingerprint);
    expect(edited.evidenceRevision).not.toBe(millimetres.evidenceRevision);
  });

  it('rejects unknown, conflicting or unsupported length units instead of guessing', async () => {
    const untagged: PartAnswerPart = { ...millimetreCube, lengthUnit: undefined, unit: undefined };
    const inches: PartAnswerPart = { ...millimetreCube, lengthUnit: undefined, unit: 'in' };
    const conflicting: PartAnswerPart = { ...millimetreCube, lengthUnit: 'mm', unit: 'm' };
    const legacyNumeric: PartAnswerPart = { ...millimetreCube, lengthUnit: undefined, unit: 'millimetre' };

    for (const part of [untagged, inches, conflicting, legacyNumeric]) {
      const result = await answerPartMass(part, { materials: [steel] });
      expect(result.status).toBe('unavailable');
      if (result.status !== 'unavailable') continue;
      expect(result.issue).toBe('unknown-units');
      expect(result.message).toMatch(/unit/i);
      expect(result).not.toHaveProperty('massG');
    }
  });

  it('never fabricates a box mass for a custom mesh, bend, sheet or mismatched cylinder', async () => {
    const cases: Array<{ part: PartAnswerPart; issue: string }> = [
      { part: { ...millimetreCube, customGeometry: {} as never }, issue: 'unsupported' },
      { part: { ...millimetreCube, bendAngle: 0.2 }, issue: 'unsupported' },
      { part: { ...millimetreCube, type: 'custom' }, issue: 'unsupported' },
      { part: { ...millimetreCube, size: { x: 10, y: 10, z: 0 } }, issue: 'invalid-geometry' },
      { part: { ...millimetreCube, type: 'cylinder', size: { x: 10, y: 20, z: 12 } }, issue: 'unsupported' },
    ];
    for (const { part, issue } of cases) {
      const result = await answerPartMass(part, { materials: [steel] });
      expect(result.status).toBe('unavailable');
      if (result.status !== 'unavailable') continue;
      expect(result.issue).toBe(issue);
      expect(result).not.toHaveProperty('massG');
      expect(result).not.toHaveProperty('volumeMm3');
    }

    const noPart = await answerPartMass(undefined, { materials: [steel] });
    expect(noPart).toMatchObject({ status: 'unavailable', issue: 'no-part' });
  });

  it('asks for a density, then cites a stated one as an unsaved assumption without touching the part', async () => {
    const unassigned: PartAnswerPart = { ...millimetreCube, materialId: undefined };
    const before = JSON.stringify(unassigned);

    const asked = await answerPartMass(unassigned, { materials: [steel] });
    expect(asked.status).toBe('needs-density');
    if (asked.status !== 'needs-density') return;
    expect(asked.density).toBeNull();
    expect(asked.message).toMatch(/positive density in kg\/m³/);
    expect(asked.geometry.volumeMm3).toBe(1000);
    expect(asked.evidenceRevision).toMatch(/^part-[\da-f]{8}$/);

    const stated = await answerPartMass(unassigned, {
      materials: [steel],
      density: { densityKgM3: 7800, source: 'User-provided follow-up: 7800 kg/m³ (not saved)' },
    });
    expect(stated.status).toBe('resolved');
    if (stated.status !== 'resolved') return;
    expect(stated.massG).toBeCloseTo(7.8, 12);
    expect(stated.density).toMatchObject({
      value: 7800,
      sourceKind: 'explicit-assumption',
      assumed: true,
      source: 'User-provided follow-up: 7800 kg/m³ (not saved)',
    });
    expect(stated.inputFingerprint).not.toBe(stated.partFingerprint);
    expect(JSON.stringify(unassigned)).toBe(before);
    expect(unassigned.materialId).toBeUndefined();
  });

  it('keeps the project revision stable for a stated density and changes it for a stored one', async () => {
    const unassigned: PartAnswerPart = { ...millimetreCube, materialId: undefined };
    const first = await answerPartMass(unassigned, { materials: [steel], density: { densityKgM3: 7800, source: 'stated' } });
    const second = await answerPartMass(unassigned, { materials: [steel], density: { densityKgM3: 2700, source: 'stated' } });
    expect(first.status === 'resolved' && second.status === 'resolved').toBe(true);
    if (first.status !== 'resolved' || second.status !== 'resolved') return;
    expect(first.partFingerprint).toBe(second.partFingerprint);
    expect(first.inputFingerprint).not.toBe(second.inputFingerprint);
    expect(first.massG).toBeCloseTo(7.8, 12);
    expect(second.massG).toBeCloseTo(2.7, 12);

    const storedChanged = await answerPartMass(millimetreCube, {
      materials: [{ ...steel, density: 2700 }],
    });
    expect(storedChanged.status === 'resolved' && storedChanged.partFingerprint).not.toBe(
      (await answerPartMass(millimetreCube, { materials: [steel] }) as { partFingerprint: string }).partFingerprint,
    );
  });

  it('measures a cylinder through the same authored-solid rule', async () => {
    const cylinder: PartAnswerPart = {
      id: 'pin-occurrence', name: 'Pin', type: 'cylinder',
      position: { x: 0, y: 0, z: 0 }, size: { x: 50, y: 150, z: 50 }, lengthUnit: 'mm', materialId: steel.id,
    };
    const result = await answerPartMass(cylinder, { materials: [steel] });
    expect(result.status).toBe('resolved');
    if (result.status !== 'resolved') return;
    expect(result.geometry.kind).toBe('cylinder');
    expect(result.volumeMm3).toBeCloseTo(Math.PI * 25 * 25 * 150, 9);
    expect(result.massG).toBeCloseTo(Math.PI * 25 * 25 * 150 * 7800 * 1e-6, 9);
    expect(massGramsFrom(result.volumeMm3, 7800)).toBeCloseTo(result.massG, 12);
  });

  /** Build the service's published exact reply for this occurrence. */
  function measuredEvidence(part: PartAnswerPart, volumeMm3: number, density = 7800): PartEvidence {
    const input = buildPartEvidenceInput(part, [steel]);
    if (!input) throw new Error('fixture input missing');
    const evidence = parsePartEvidenceResponse(input, {
      volume_mm3: volumeMm3,
      mass_kg: volumeMm3 * density * 1e-9,
      density_kg_m3: density,
      measurement_method: 'OpenCascade_GProp',
      geometry_representation: 'exact_brep',
      units: { length: 'mm', volume: 'mm^3', mass: 'kg', density: 'kg/m^3' },
    }, 200);
    if (evidence.status !== 'ready') throw new Error(`fixture evidence not ready: ${evidence.status}`);
    return evidence;
  }

  it('cites a ready 3.003 measurement and refuses a measurement that disagrees with the authored solid', async () => {
    const measure: PartMeasurement = async (_id, part) => measuredEvidence(part, 1000);
    const measured = await answerPartMass(millimetreCube, { materials: [steel], measure });
    expect(measured.status).toBe('resolved');
    if (measured.status !== 'resolved') return;
    expect(measured.method.id).toBe('measured-brep');
    expect(measured.method.label).toContain('OpenCascade');
    expect(measured.volumeMm3).toBe(1000);
    expect(measured.massG).toBeCloseTo(7.8, 12);
    expect(measured.notes).toEqual([]);

    const disagreeing: PartMeasurement = async (_id, part) => measuredEvidence(part, 2000);
    const mismatch = await answerPartMass(millimetreCube, { materials: [steel], measure: disagreeing });
    expect(mismatch).toMatchObject({ status: 'unavailable', issue: 'measurement-mismatch' });
    expect(mismatch).not.toHaveProperty('massG');
  });

  it('falls back to the analytic solid when the live measurement is offline, and drops a superseded one', async () => {
    const input = buildPartEvidenceInput(millimetreCube, [steel]);
    if (!input) throw new Error('fixture input missing');
    const offline = initialPartEvidence(input);
    const offlineResult = await answerPartMass(millimetreCube, {
      materials: [steel],
      measure: async () => ({ ...offline, status: 'offline', message: 'CAD service unavailable.' }),
    });
    expect(offlineResult.status).toBe('resolved');
    if (offlineResult.status !== 'resolved') return;
    expect(offlineResult.massG).toBeCloseTo(7.8, 12);
    expect(offlineResult.notes.join(' ')).toMatch(/Live measurement unavailable \(offline\)/);

    const failing = await answerPartMass(millimetreCube, {
      materials: [steel],
      measure: async () => { throw new Error('socket hang up'); },
    });
    expect(failing.status).toBe('resolved');
    if (failing.status !== 'resolved') return;
    expect(failing.massG).toBeCloseTo(7.8, 12);
    expect(failing.notes.join(' ')).toMatch(/Live measurement failed \(socket hang up\)/);

    const superseded = await answerPartMass(millimetreCube, {
      materials: [steel],
      measure: async () => null,
    });
    expect(superseded).toMatchObject({ status: 'unavailable', issue: 'cancelled' });

    const controller = new AbortController();
    let resolveMeasure: (value: PartEvidence | null) => void = () => {};
    const pending = new Promise<PartEvidence | null>(resolve => { resolveMeasure = resolve; });
    const requested = answerPartMass(metreCube, {
      materials: [steel],
      signal: controller.signal,
      measure: () => pending,
    });
    controller.abort();
    resolveMeasure(measuredEvidence(metreCube, 1000));
    expect(await requested).toMatchObject({ status: 'unavailable', issue: 'cancelled' });
  });

  it('never calls a model or the network for a part answer', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    const result = await answerPartMass(millimetreCube, { materials: [steel] });
    expect(result.status).toBe('resolved');
    expect(fetchSpy).not.toHaveBeenCalled();
    fetchSpy.mockRestore();
  });

  it('recognises part-mass questions without hijacking weight-saving prompts', () => {
    expect(isPartMassQuestion('What does this part weigh?')).toBe(true);
    expect(isPartMassQuestion('How much does this part weigh?')).toBe(true);
    expect(isPartMassQuestion('What is the mass of this part?')).toBe(true);
    expect(isPartMassQuestion('Weigh it')).toBe(true);
    expect(isPartMassQuestion('Recommend a weight-saving optimization')).toBe(false);
    expect(isPartMassQuestion('Explain mass optimization')).toBe(false);
    expect(isPartMassQuestion('Suggest a material trade-off for this design')).toBe(false);
  });

  it('parses only explicit positive kg/m³ density follow-ups and quotes units in the answer', async () => {
    expect(parseDensityFollowUp('7800 kg/m³')).toBe(7800);
    expect(parseDensityFollowUp('7800 kg/m3')).toBe(7800);
    expect(parseDensityFollowUp('7800')).toBeNull();
    expect(parseDensityFollowUp('-1 kg/m3')).toBeNull();
    expect(parseDensityFollowUp('7800 g/cm3')).toBeNull();

    const result = await answerPartMass(metreCube, { materials: [steel] });
    const text = describePartAnswer(result);
    expect(text).toContain('7.8 g');
    expect(text).toContain('1000 mm³');
    expect(text).toContain('7800 kg/m³');
    expect(text).not.toContain('stated density');
  });
});
