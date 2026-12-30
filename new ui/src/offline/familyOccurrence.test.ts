// @vitest-environment node
import { describe, expect, it } from 'vitest';
import {
  FAMILY_CODEC_VERSION,
  FamilyCodecError,
  UnknownFamilyRevisionError,
  adoptFamilyForStaticOccurrence,
  clearOccurrenceOverride,
  decodeFamilyDocument,
  encodeFamilyDocument,
  familyContentKey,
  migrateLegacyProjectDocument,
  normalizedParameters,
  overrideFamilyParameter,
  resolveOccurrence,
  setOccurrenceOverride,
  validateFamilyDocument,
  type FamilyDocument,
} from './familyOccurrence';
import { decodeProjectFile, encodeProjectFile } from './projectPersistence';
import familyFixture from '../../../tests/fixtures/013-family-occurrence.v1.json';
import legacyProjectFixture from '../../../tests/fixtures/013-legacy-project.v1.json';

const fixture = () => JSON.parse(JSON.stringify(familyFixture)) as FamilyDocument;
const legacyRaw = () => JSON.stringify(legacyProjectFixture);

const BOLT = 'FST-ISO4017-M8x30';
const BOLT_LEFT = '8f14e45f-ceaa-4c5c-9a1d-2f8e5b1c7a10';
const BOLT_RIGHT = '1b4e28ba-2fa1-4f2b-9a5b-6f0e3b7d9c21';

describe('familyOccurrence — versioned family definitions and occurrences', () => {
  it('accepts the shared fixture and both adapter content keys', () => {
    const document = validateFamilyDocument(fixture());
    expect(document.codecVersion).toBe(FAMILY_CODEC_VERSION);
    expect(document.families.map(family => family.familyId)).toEqual([BOLT, 'RECIPE-MOUNTING-PLATE']);
    const bolt = document.families[0];
    // The key is recomputed from identity, revision, units and every authored
    // value; a stale fixture key would fail here.
    expect(bolt.contentKey).toBe(familyContentKey(bolt));
    expect(bolt.contentKey).toBe('fk1-90d37695a73b19ed');
    expect(document.families[1].contentKey).toBe('fk1-786b53ee1ff607f7');
  });

  it('keeps explicit source units and normalises them exactly once', () => {
    const document = validateFamilyDocument(fixture());
    const bolt = document.families[0];
    expect(bolt.sourceUnit).toBe('mm');
    expect(normalizedParameters(bolt.parameters)).toEqual({
      head_across_flats_s: 13,
      head_height_k: 5.3,
      length: 30,
      nominal_diameter: 8,
      pitch: 1.25,
    });
    // Mixed units inside one family: 0.01 m thickness is 10 mm, not 0.01 mm.
    const plate = document.families[1];
    expect(normalizedParameters(plate.parameters).thickness).toBeCloseTo(10, 12);
  });

  it('round-trips two instances of one bolt with different overrides', () => {
    const encoded = encodeFamilyDocument(fixture());
    const { document, warnings } = decodeFamilyDocument(encoded);
    expect(warnings).toEqual([]);
    const left = resolveOccurrence(document, BOLT_LEFT);
    const right = resolveOccurrence(document, BOLT_RIGHT);

    // Identity and pose stay individual.
    expect(left.occurrenceId).not.toBe(right.occurrenceId);
    expect(left.transform.translation).toEqual({ x: 20, y: 0, z: 0 });
    expect(right.transform.translation).toEqual({ x: 140, y: 0, z: 0 });
    expect(right.transform.rotation).toEqual({ axis: { x: 0, y: 0, z: 1 }, angleDeg: 90 });

    // …while both resolve to the same definition revision.
    expect(left.definitionRevision).toBe(2);
    expect(right.definitionRevision).toBe(2);
    expect(left.familyId).toBe(BOLT);
    expect(right.familyId).toBe(BOLT);

    // Inherited values come from the family; only the overridden value differs.
    expect(left.effectiveParametersMm.length).toBe(30);
    expect(right.effectiveParametersMm.length).toBe(40);
    expect(left.effectiveParametersMm.nominal_diameter).toBe(8);
    expect(right.effectiveParametersMm.nominal_diameter).toBe(8);
    expect(left.overriddenParameters).toEqual([]);
    expect(right.overriddenParameters).toEqual(['length']);
    expect(left.inheritedParameters).toContain('length');
    expect(right.inheritedParameters).not.toContain('length');

    // Material override is instance-specific; the family has none assigned.
    expect(left.effectiveMaterial).toEqual({ materialId: null });
    expect(right.effectiveMaterial).toEqual({ materialId: 'm-steel-109', densityKgM3: 7850 });
    expect(left.materialInherited).toBe(true);
    expect(right.materialInherited).toBe(false);

    // Derived previews are keyed by effective content, so they cannot collide.
    expect(left.previewKey).not.toBe(right.previewKey);
  });

  it('propagates a parent change to inherited values only', () => {
    const before = validateFamilyDocument(fixture());
    const result = overrideFamilyParameter(before, BOLT, 'length', { value: 35, unit: 'mm' });
    expect(result.propagated).toEqual([BOLT_LEFT]);
    expect(result.detached).toEqual([BOLT_RIGHT]);

    const after = result.document;
    const family = after.families.find(row => row.familyId === BOLT)!;
    expect(family.definitionRevision).toBe(3);
    expect(family.contentKey).not.toBe(before.families[0].contentKey);

    const left = resolveOccurrence(after, BOLT_LEFT);
    const right = resolveOccurrence(after, BOLT_RIGHT);
    expect(left.effectiveParametersMm.length).toBe(35);
    expect(right.effectiveParametersMm.length).toBe(40); // detached value survives

    // Untouched values and every pose stay exactly as before.
    expect(left.effectiveParametersMm.pitch).toBe(1.25);
    expect(right.transform).toEqual(before.occurrences.find(
      row => row.occurrenceId === BOLT_RIGHT)!.transform);
    expect(right.effectiveMaterial).toEqual({ materialId: 'm-steel-109', densityKgM3: 7850 });
    // The pinned revision moved only for the inheriting occurrence.
    expect(after.occurrences.find(row => row.occurrenceId === BOLT_LEFT)!.definitionRevision).toBe(3);
    expect(after.occurrences.find(row => row.occurrenceId === BOLT_RIGHT)!.definitionRevision).toBe(2);
  });

  it('detaches and re-attaches one occurrence without touching its sibling', () => {
    const document = validateFamilyDocument(fixture());
    const familyBefore = JSON.stringify(document.families);
    const detached = setOccurrenceOverride(document, BOLT_LEFT, {
      parameters: { length: { value: 25, unit: 'mm' } },
    });
    expect(JSON.stringify(detached.families)).toBe(familyBefore);
    expect(resolveOccurrence(detached, BOLT_LEFT).effectiveParametersMm.length).toBe(25);
    expect(resolveOccurrence(detached, BOLT_RIGHT).effectiveParametersMm.length).toBe(40);
    expect(detached.occurrences.find(row => row.occurrenceId === BOLT_LEFT)!.revision).toBe(2);

    const reattached = clearOccurrenceOverride(detached, BOLT_LEFT, 'length');
    expect(resolveOccurrence(reattached, BOLT_LEFT).effectiveParametersMm.length).toBe(30);
    expect(reattached.occurrences.find(row => row.occurrenceId === BOLT_LEFT)!.revision).toBe(3);
  });

  it('refuses an unknown future family revision and names every affected occurrence', () => {
    const future = fixture();
    const right = future.occurrences.find(row => row.occurrenceId === BOLT_RIGHT)!;
    right.definitionRevision = 9; // written by a build that knows revision 9
    const raw = JSON.stringify(future, null, 2);

    const error = (() => {
      try {
        decodeFamilyDocument(raw);
        return null;
      } catch (thrown) {
        return thrown as Error;
      }
    })();
    expect(error).toBeInstanceOf(UnknownFamilyRevisionError);
    expect((error as UnknownFamilyRevisionError).occurrenceIds).toEqual([BOLT_RIGHT]);
    expect(error!.message).toContain(BOLT_RIGHT);
    // Nothing was rewritten: the caller still holds the exact original bytes.
    expect(raw).toBe(JSON.stringify(future, null, 2));
  });

  it('refuses a future codec version and malformed records', () => {
    const futureCodec = { ...fixture(), codecVersion: 2 };
    expect(() => validateFamilyDocument(futureCodec)).toThrowError(FamilyCodecError);
    try {
      validateFamilyDocument(futureCodec);
    } catch (error) {
      expect((error as FamilyCodecError).code).toBe('unsupported-codec-version');
    }
    const tampered = fixture();
    tampered.families[0].contentKey = 'fk1-0000000000000000';
    expect(() => validateFamilyDocument(tampered)).toThrow(/contentKey does not match/);
  });

  it('preserves unresolved references for explicit repair', () => {
    const document = fixture();
    document.occurrences[0].familyId = 'FAMILY-NOT-IN-THIS-BUILD';
    const { document: decoded, warnings } = decodeFamilyDocument(JSON.stringify(document));
    expect(decoded.occurrences[0].familyId).toBe('FAMILY-NOT-IN-THIS-BUILD');
    expect(warnings.join(' ')).toContain(BOLT_LEFT);
    expect(() => resolveOccurrence(decoded, BOLT_LEFT)).toThrow(/unresolved family/);
  });
});

describe('familyOccurrence — historical project migration', () => {
  it('keeps static geometry and records unit provenance when no family can be identified', () => {
    const result = migrateLegacyProjectDocument(legacyRaw());
    expect(result.changed).toBe(true);
    const migrated = JSON.parse(result.raw);
    // Static geometry is preserved byte-for-byte in its original field.
    expect(migrated.bodyParts).toEqual(legacyProjectFixture.bodyParts);

    const occurrences = result.document.occurrences;
    expect(occurrences.map(row => row.occurrenceId)).toEqual(['legacy-plate', 'legacy-boss']);
    for (const occurrence of occurrences) {
      expect(occurrence.familyId).toBeNull();
      expect(occurrence.definitionRevision).toBe(0);
      expect(occurrence.staticGeometry?.bodyObjectId).toBe(occurrence.occurrenceId);
    }
    // Legacy rows carry no unit tag: the documented SI interpretation is kept.
    expect(occurrences[0].unitProvenance).toEqual({ unit: 'm', source: 'legacy-persisted-si' });
    expect(occurrences[0].transform.translation).toEqual({ x: 0, y: 0, z: 0 });
    // A row that did tag its unit keeps that unit and says why.
    expect(occurrences[1].unitProvenance).toEqual({ unit: 'mm', source: 'explicit-scene-length-unit' });
    expect(occurrences[1].staticGeometry?.size).toEqual({ x: 0.02, y: 0.02, z: 0.03 });
    expect(result.diagnostics).toHaveLength(2);
  });

  it('replays the migration twice without drift and undoes to the original bytes', () => {
    const first = migrateLegacyProjectDocument(legacyRaw());
    const second = migrateLegacyProjectDocument(first.raw);
    expect(second.changed).toBe(false);
    expect(second.raw).toBe(first.raw);
    expect(second.document).toEqual(first.document);

    // Undo restores the exact original file, so the migration is transactional.
    expect(JSON.parse(first.undoRaw)).toEqual(legacyProjectFixture);
    expect(first.undoRaw).toBe(legacyRaw());
  });

  it('adopts a static occurrence into a family without losing its UUID or pose', () => {
    const migrated = migrateLegacyProjectDocument(legacyRaw());
    const family = fixture().families[1];
    const adopted = adoptFamilyForStaticOccurrence(migrated.document, 'legacy-plate', family);
    const occurrence = adopted.occurrences.find(row => row.occurrenceId === 'legacy-plate')!;
    expect(occurrence.familyId).toBe('RECIPE-MOUNTING-PLATE');
    expect(occurrence.transform.translation).toEqual({ x: 0, y: 0, z: 0 });
    expect(occurrence.staticGeometry).toBeUndefined();
    expect(occurrence.revision).toBe(2);
    expect(adopted.diagnostics?.join(' ') ?? '').not.toContain('legacy-plate');
    // The other, still-unresolved row is preserved.
    expect(adopted.occurrences.find(row => row.occurrenceId === 'legacy-boss')!.familyId).toBeNull();
    expect(resolveOccurrence(adopted, 'legacy-plate').effectiveParametersMm.length).toBe(120);
  });
});

describe('material identity across project save and reopen', () => {
  const original = validateFamilyDocument(fixture());
  const id = original.occurrences.find(row => row.familyId === 'RECIPE-MOUNTING-PLATE')!.occurrenceId;

  it.each([
    [{ materialId: null }, { materialId: null }],
    [{ materialId: 'unknown' }, { materialId: 'unknown' }],
    [{ materialId: 'm1' }, { materialId: 'm1' }],
    [{ materialId: 'al', densityKgM3: 2700 }, { materialId: 'al', densityKgM3: 2700 }],
  ])('binds density to the selected material %j', (material, expected) => {
    const families = setOccurrenceOverride(original, id, { material });
    const raw = encodeProjectFile({
      project: null, parts: [], members: [], bodyParts: [], bodyJoints: [], customMaterials: [], families,
    });
    const reopened = decodeProjectFile(raw).families!;
    expect(resolveOccurrence(reopened, id).materialInherited).toBe(false);
    expect(resolveOccurrence(reopened, id).effectiveMaterial).toEqual(expected);
    const parent = reopened.families.find(row => row.familyId === 'RECIPE-MOUNTING-PLATE')!;
    parent.material.densityKgM3 = 7999;
    parent.material.revision += 1;
    parent.definitionRevision += 1;
    parent.contentKey = familyContentKey(parent);
    const { document: edited } = decodeFamilyDocument(encodeFamilyDocument(reopened));
    expect(resolveOccurrence(edited, id).effectiveMaterial).toEqual(expected);
  });

  it.each([0, -1])('rejects %d kg/m³ without changing the prior state', densityKgM3 => {
    expect(() => setOccurrenceOverride(original, id, { material: { materialId: 'al', densityKgM3 } }))
      .toThrow(/positive finite/);
    const invalid = fixture();
    invalid.families[1].material.densityKgM3 = densityKgM3;
    expect(() => validateFamilyDocument(invalid)).toThrow(/positive finite/);
    expect(resolveOccurrence(original, id).effectiveMaterial).toEqual({ materialId: 'm1', densityKgM3: 7870 });
  });
});
