import { describe, expect, it } from 'vitest';
import type { SceneObject } from '../components/BodyDesign/InteractivePartEditor';
import type { CustomMaterial } from '../store/ProjectContext';
import { answerPartMass, isPartMassQuestion, parseDensityFollowUp, partProjectFingerprint } from './partAnswer';

const box: SceneObject = {
  id: 'box-occurrence-1', name: 'Cube', type: 'box',
  position: { x: 0, y: 0, z: 0 }, size: { x: 10, y: 10, z: 10 }, materialId: 'steel',
};
const steel: CustomMaterial = {
  id: 'steel', name: 'Test steel', density: 7800, yieldStrength: 0, restitution: 0,
  color: '#555555', category: 'steel',
};

describe('local part mass answers', () => {
  it('matches the independent cube volume and mass calculation with explicit units', () => {
    const result = answerPartMass(box, [steel]);
    expect(result).toMatchObject({
      status: 'resolved', volumeMm3: 1000, massGrams: 7.8,
      densityKgM3: 7800, densitySource: 'Project material catalogue: Test steel (steel)',
      method: 'Analytic box volume × explicit density',
    });
    expect(result.status === 'resolved' && result.evidenceRevision).toMatch(/^part-[\da-f]{8}$/);
    expect(result.status === 'resolved' && result.inputFingerprint).toMatch(/^[\da-f]{8}$/);
    expect(answerPartMass({ ...box, size: { ...box.size, x: 20 } }, [steel])).toMatchObject({
      status: 'resolved', volumeMm3: 2000, massGrams: 15.6,
    });
  });

  it('keeps a user density local, requests clarification if it is absent, and does not guess', () => {
    const unassigned = { ...box, materialId: undefined };
    expect(answerPartMass(unassigned, [])).toMatchObject({ status: 'needs-density' });
    expect(answerPartMass(unassigned, [], { densityKgM3: 7800, source: 'User-provided follow-up' })).toMatchObject({
      status: 'resolved', densitySource: 'User-provided follow-up', massGrams: 7.8,
    });
  });

  it('refuses custom geometry, bent parts, unknown shapes and invalid dimensions', () => {
    expect(answerPartMass({ ...box, type: 'custom' }, [steel]).status).toBe('unavailable');
    expect(answerPartMass({ ...box, customGeometry: {} as never }, [steel]).status).toBe('unavailable');
    expect(answerPartMass({ ...box, bendAngle: 0.2 }, [steel]).status).toBe('unavailable');
    expect(answerPartMass({ ...box, size: { ...box.size, z: 0 } }, [steel]).status).toBe('unavailable');
    expect(answerPartMass(undefined, [steel]).status).toBe('unavailable');
  });

  it('creates a new evidence revision when dimensions or material density changes', () => {
    expect(partProjectFingerprint(box, [steel])).not.toBe(partProjectFingerprint({ ...box, size: { ...box.size, x: 20 } }, [steel]));
    expect(partProjectFingerprint(box, [steel])).not.toBe(partProjectFingerprint(box, [{ ...steel, density: 7900 }]));
  });

  it('recognizes part-mass questions without hijacking general weight-optimization prompts', () => {
    expect(isPartMassQuestion('What does this part weigh?')).toBe(true);
    expect(isPartMassQuestion('How much does this part weigh?')).toBe(true);
    expect(isPartMassQuestion('What is the mass of this part?')).toBe(true);
    expect(isPartMassQuestion('Recommend a weight-saving optimization')).toBe(false);
    expect(isPartMassQuestion('Explain mass optimization')).toBe(false);
  });

  it('parses only explicit positive kg per cubic metre density follow-ups', () => {
    expect(parseDensityFollowUp('7800 kg/m³')).toBe(7800);
    expect(parseDensityFollowUp('7800 kg/m3')).toBe(7800);
    expect(parseDensityFollowUp('7800')).toBeNull();
    expect(parseDensityFollowUp('-1 kg/m3')).toBeNull();
    expect(parseDensityFollowUp('7800 g/cm3')).toBeNull();
  });
});
