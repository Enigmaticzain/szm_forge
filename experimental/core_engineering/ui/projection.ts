import { isDeepStrictEqual } from 'node:util';
import {
  PART_CONTRACT_VERSION, decodePartContract, convertLength,
  type LengthUnit, type Placement,
} from '../../../new ui/src/offline/partContract';
import {
  decodeProjectFile, encodeProjectFile, type PersistInput,
} from '../../../new ui/src/offline/projectPersistence';

// This adapter is only for synthetic fixtures and validated contract projections.
// Never overwrite a user's V1 document with a partial projection.
export function reopen(fields: Pick<PersistInput, 'partContract' | 'gearboxStudy'>) {
  return decodeProjectFile(encodeProjectFile({
    project: null, members: [], bodyParts: [], bodyJoints: [], parts: [], customMaterials: [],
    ...fields,
  }));
}

export function reopenContract(value: unknown) {
  const partContract = decodePartContract(value);
  // V1 normalizes away some unrecognized fields and malformed optional values.
  // Refuse lossy interchange, even when the host application would read it.
  if (!isDeepStrictEqual(partContract, value)) throw new Error('Lossy or unsupported part contract');
  const saved = reopen({ partContract }).partContract;
  if (!saved || !isDeepStrictEqual(saved, partContract)) throw new Error('Part contract changed on reopen');
  return saved;
}

function triple(value: unknown, positive: boolean): asserts value is [number, number, number] {
  if (!Array.isArray(value) || value.length !== 3
      || !value.every(n => Number.isFinite(n) && (!positive || n > 0))) {
    throw new Error('Expected three finite millimetre coordinates and positive dimensions');
  }
}

// A narrow box view. Explicit mm XYZ, kg/m³, world translation only. IDs stay
// strings through Node and Python. The V1 decoder checks unique IDs and revisions.
interface Block {
  definitionId: string;
  dimensionsMm: number[];
  density: number;
  occurrences: { id: string; positionMm: number[]; revision?: number }[];
  shapeRevision?: number;
  materialRevision?: number;
  materialId?: string;
  documentId?: string;
  documentRevision?: number;
}

export function roundTripBlock(input: Block) {
  triple(input.dimensionsMm, true);
  if (!Number.isFinite(input.density) || input.density <= 0) throw new Error('Missing or invalid density');
  if (!Array.isArray(input.occurrences) || !input.occurrences.length) throw new Error('No occurrences');
  const [length, width, height] = input.dimensionsMm;
  const { definitionId, materialId = 'synthetic', shapeRevision = 1, materialRevision = 1,
    documentId = 'fixture/' + definitionId, documentRevision = shapeRevision } = input;
  if (typeof materialId !== 'string' || !materialId.trim()) throw new Error('Missing material identity');
  const saved = reopenContract({
    contractVersion: PART_CONTRACT_VERSION, defaultUnit: 'mm', worldFrame: 'world',
    definitions: [{
      definitionId, name: definitionId, shapeRevision, frame: 'definition-local', unit: 'mm',
      source: { kind: 'cad-document', documentId, documentRevision },
      spec: { kind: 'box', length, width, height },
      material: { materialId, revision: materialRevision, densityKgM3: input.density },
    }],
    occurrences: input.occurrences.map(({ id, positionMm, revision = 1 }) => {
      triple(positionMm, false);
      const [x, y, z] = positionMm;
      return { instanceId: id, name: id, definitionId, revision,
        placement: { unit: 'mm', frame: 'world', translation: { x, y, z } } };
    }),
    results: [],
  });
  const [def] = saved.definitions;
  if (def.source.kind !== 'cad-document' || !def.spec) throw new Error('Missing box source');
  const result = {
    definitionId: def.definitionId,
    density: def.material.densityKgM3,
    dimensionsMm: [def.spec.length, def.spec.width, def.spec.height],
    ...('materialId' in input && { materialId: def.material.materialId }),
    ...('shapeRevision' in input && { shapeRevision: def.shapeRevision }),
    ...('materialRevision' in input && { materialRevision: def.material.revision }),
    ...('documentId' in input && { documentId: def.source.documentId }),
    ...('documentRevision' in input && { documentRevision: def.source.documentRevision }),
    occurrences: saved.occurrences.map(({ instanceId, placement, revision }, index) => {
      const { x, y, z } = placement.translation;
      return { id: instanceId, positionMm: [x, y, z],
        ...('revision' in input.occurrences[index] && { revision }) };
    }),
  };
  if (!isDeepStrictEqual(result, input)) throw new Error('Lossy or unsupported block projection');
  return result;
}

// Before invoking ProjectContext.updateOccurrenceTransform on a legacy row,
// convert to the row's own storage unit. Legacy rows cannot store rotations.
export function legacyPlacement(move: Placement, rowUnit?: LengthUnit): Placement {
  const supported = (u: unknown) => u === 'm' || u === 'mm';
  if (!rowUnit || !supported(rowUnit) || !supported(move.unit) || move.rotation) {
    throw new Error('Legacy translation requires explicit units and no rotation');
  }
  const { x, y, z } = move.translation;
  triple([x, y, z], false);
  const convert = (n: number) => move.unit === rowUnit ? n : convertLength(n, move.unit, rowUnit);
  const translation = { x: convert(x), y: convert(y), z: convert(z) };
  triple(Object.values(translation), false);
  return { ...move, unit: rowUnit, translation };
}
