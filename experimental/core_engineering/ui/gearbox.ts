// The built-in GearboxStudy is a compound train (G4 limited to 16..64).
// The separate single mesh uses the same calculation and layout functions,
// with its two identities and pitch parameters stored in PartContract.
import {
  PART_CONTRACT_VERSION, isResultCurrent, resultKeyFor, updateOccurrencePlacement,
  type PartContract, type PartDefinition, type PartResult,
} from '../../../new ui/src/offline/partContract';
import {
  computeReduction, gearPositions, type GearTrainModel,
} from '../../../new ui/src/components/mechanical/gearTrainModel';
import { calculateGearboxOperatingPoint } from '../../../new ui/src/components/mechanical/gearboxOperatingPoint';
import { compareGearRatios, KINEMATIC_DISCLAIMER } from '../../../new ui/src/components/mechanical/gearComparison';
import { reopen, reopenContract } from './projection';

const operating = { inputRpm: 1200, inputTorqueNm: 10, efficiency: 1 };

function definition(id: string, teeth: number, revision: number): PartDefinition {
  return {
    definitionId: id, name: id, shapeRevision: revision, unit: 'mm', frame: 'definition-local',
    source: { kind: 'cad-document', documentId: 'fixture/' + id, documentRevision: revision },
    material: { materialId: 'synthetic', densityKgM3: 7850, revision: 1 },
    spec: { kind: 'pitch-circle', teeth, moduleMm: 2,
      ...(id === 'driven' && { externalMeshWith: 'shaft-0' }) },
  };
}

function initialPair(): PartContract {
  const definitions = [definition('driver', 20, 1), definition('driven', 60, 1)];
  return {
    contractVersion: PART_CONTRACT_VERSION, defaultUnit: 'mm', worldFrame: 'world',
    definitions, results: [],
    occurrences: definitions.map(({ definitionId }, index) => ({
      definitionId, instanceId: 'shaft-' + index, name: definitionId, revision: 1,
      placement: { unit: 'mm', frame: 'world', translation: { x: 80 * index, y: 0, z: 0 } },
    })),
  };
}

// This example supports only coaxially aligned, parallel external spur shafts,
// separated along +X. Pitch compatibility alone cannot establish tooth contact.
export function inspectPair(pair: PartContract) {
  const [a, b] = pair.occurrences;
  if (pair.occurrences.length !== 2 || pair.definitions.length !== 2
      || a.instanceId !== 'shaft-0' || b.instanceId !== 'shaft-1'
      || a.definitionId !== 'driver' || b.definitionId !== 'driven'
      || pair.worldFrame !== 'world' || pair.occurrences.some(({ placement: p }) =>
        p.unit !== 'mm' || p.frame !== 'world' || p.rotation || p.translation.y !== 0 || p.translation.z !== 0)) {
    throw new Error('Unsupported shaft arrangement');
  }
  const gears = pair.definitions.map((d, shaft) => {
    const { teeth, moduleMm, kind, externalMeshWith } = d.spec ?? {};
    if (d.unit !== 'mm' || d.definitionId !== pair.occurrences[shaft].definitionId
        || kind !== 'pitch-circle' || (shaft === 1 && externalMeshWith !== a.instanceId)
        || typeof teeth !== 'number' || !Number.isSafeInteger(teeth) || teeth < 1
        || typeof moduleMm !== 'number' || !Number.isFinite(moduleMm) || moduleMm <= 0
        || moduleMm !== pair.definitions[0].spec?.moduleMm) {
      throw new Error('Invalid pitch geometry, module or connection');
    }
    return { shaft, label: d.name, teeth, radius: teeth * moduleMm / 2, highlight: false };
  });
  const model: GearTrainModel = {
    gears, meshes: [{ from: 0, to: 1 }], reduction: 0, directionNote: 'Single external mesh',
  };
  model.reduction = computeReduction(model);
  const [left, right] = gearPositions(model);
  const requiredMm = right.x - left.x;
  const actualMm = b.placement.translation.x - a.placement.translation.x;
  if (!Number.isFinite(requiredMm) || !Number.isFinite(actualMm)) throw new Error('Invalid pitch distance');
  const pitchMatches = Math.abs(actualMm - requiredMm) <= 1e-9;
  const point = calculateGearboxOperatingPoint(model, operating);
  if (!point.ok) throw new Error(point.error);
  return {
    pitchMatches, requiredMm, actualMm,
    pitchRadiiMm: gears.map(g => g.radius),
    signedRpm: pitchMatches ? (point.direction === 'same' ? 1 : -1) * point.outputRpm : null,
  };
}

// The V1 key covers one definition. Check the other shaft, both placements,
// operating conditions and recalculated values before accepting cached evidence.
function values(pair: PartContract) {
  const { signedRpm, requiredMm } = inspectPair(pair);
  if (signedRpm === null) throw new Error('Pitch centres incompatible');
  const [driver, driven] = pair.definitions;
  const [a, b] = pair.occurrences;
  return {
    ...operating, signedRpm, requiredMm, driverRevision: driver.shapeRevision,
    driverTeeth: Number(driver.spec!.teeth), drivenTeeth: Number(driven.spec!.teeth),
    driverPlacement: a.revision, drivenPlacement: b.revision,
  };
}

export function accepts(pair: PartContract, result: PartResult) {
  if (result.kind !== 'ideal-external-mesh/v1' || result.key.definitionId !== 'driven'
      || !isResultCurrent(result, pair.definitions) || !inspectPair(pair).pitchMatches) return false;
  const expected = values(pair);
  return Object.keys(expected).length === Object.keys(result.values).length
    && Object.entries(expected).every(([key, value]) => result.values[key] === value);
}

function solveAndReopen(pair: PartContract) {
  const key = resultKeyFor(pair.definitions[1]);
  const result = {
    kind: 'ideal-external-mesh/v1', resultId: 'ideal-' + key.shapeRevision,
    key, values: values(pair), computedAt: new Date().toISOString(),
  };
  const saved = reopenContract({ ...pair, results: [...pair.results, result] });
  if (!accepts(saved, saved.results[saved.results.length - 1])) throw new Error('Reopened evidence mismatch');
  return saved;
}

export function demonstrate() {
  const before = solveAndReopen(initialPair());
  const edited = { ...before, definitions: [before.definitions[0], definition('driven', 80, 2)] };
  const fixedMounts = inspectPair(edited);
  const after = solveAndReopen(updateOccurrencePlacement(edited, 'shaft-1', {
    frame: 'world', unit: 'mm', translation: { x: fixedMounts.requiredMm, y: 0, z: 0 },
  }));
  const oldCurrent = accepts(after, after.results[0]);
  if (oldCurrent || fixedMounts.pitchMatches) throw new Error('Stale geometry or evidence');

  const study = { ...operating, id: 'compound', revision: 1, outputTeeth: 48 };
  const first = reopen({ gearboxStudy: study }).gearboxStudy!;
  const second = reopen({ gearboxStudy: { ...first, revision: 2, outputTeeth: 64 } }).gearboxStudy!;
  const change = compareGearRatios({
    ...operating, baselineTeeth: first.outputTeeth, candidateTeeth: second.outputTeeth,
  });
  if (!change.ok) throw new Error(change.error);
  return {
    limits: KINEMATIC_DISCLAIMER,
    singleMesh: { before, fixedMounts, after, oldCurrent },
    compound: {
      first, second, fingerprint: change.fingerprint,
      stage2CenterMm: change.stage2CenterDistance, signedRpm: change.shaftSignedRpm[2],
    },
  };
}
