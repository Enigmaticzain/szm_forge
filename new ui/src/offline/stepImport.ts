// Offline STEP import: occt-import-js (OpenCascade compiled to WebAssembly)
// reads ISO-10303-21 bytes in the browser — no server round-trip.
//
// OCCT is a tolerant kernel: it *accepts* several malformed files (garbage
// tokens it can skip, duplicate ids it can paper over, missing/ambiguous
// length units it silently assumes) and it *traps* (throws a non-Error
// WebAssembly.Exception) on others, which can poison the shared instance.
// Per SET_7 / F18 / gate 7 (1.024 §8), this module therefore:
//   1. structurally validates the file FIRST and fails closed with a bounded
//      StepParseError (never a crash, never partial geometry), and
//   2. wraps every ReadStepFile call so a kernel trap becomes a clean
//      rejection that resets the kernel instance for the next import.
// The caller (ModernApp) refuses the import before any project state is
// mutated, so a rejected file leaves the project byte-identical.
import * as THREE from 'three';

export type OcctNumericArray = number[] | THREE.TypedArray;

export type OcctMeshJson = {
  name?: string;
  attributes: {
    position: { array: number[] | THREE.TypedArray };
    normal?: { array: number[] | THREE.TypedArray };
  };
  index: { array: number[] | THREE.TypedArray };
};

export type OcctResultJson = {
  success?: boolean;
  meshes?: OcctMeshJson[];
  root?: { name: string; meshes: number[]; children: OcctNodeJson[] };
};

export type OcctNodeJson = {
  name: string;
  meshes: number[];
  children: OcctNodeJson[];
};

export type StepPart = {
  name: string;
  geometry: THREE.BufferGeometry;
};

export type StepSummary = {
  parts: StepPart[];
  totalTriangles: number;
  warnings: string[];
};

// Scene units = meters; OCCT outputs millimeters → factor 1/1000
// (100 mm plate ⇒ 0.1 scene units).
export const MM_TO_SCENE = 0.001;

/**
 * Bounded, typed refusal for every STEP input problem.
 * `code` mirrors the independent reader's refusal codes so the two
 * implementations can be cross-checked fixture by fixture:
 *   empty_file, missing_exchange_footer, syntax_error, duplicate_entity_id,
 *   nonfinite_number, missing_length_unit, ambiguous_length_unit,
 *   unsupported_unit_factor, reader_trap, occt_read_failed.
 */
export class StepParseError extends Error {
  readonly code: string;

  constructor(code: string, message: string) {
    super(message);
    this.name = 'StepParseError';
    this.code = code;
  }
}

export function looksLikeStep(bytes: Uint8Array): boolean {
  // ISO-10303-21 files start with the magic header; cheap pre-check so
  // obviously-not-STEP files never reach the WASM kernel.
  const head = String.fromCharCode(...bytes.subarray(0, 64)).trim();
  return head.startsWith('ISO-10303-21;');
}

export function meshJsonToGeometry(mesh: OcctMeshJson): THREE.BufferGeometry {
  // Three.js exposes the underlying numeric view as TypedArray. Check its
  // values before conversion so integer wrapping and float overflow cannot
  // silently change the mesh returned by the producer.
  const pos = mesh.attributes.position?.array;
  // Array.every skips holes, which would turn into NaN or zero in a typed array.
  const valid = (data: number[] | THREE.TypedArray, check: (x: number) => boolean) => {
    if (!Array.isArray(data) && !ArrayBuffer.isView(data)) return false;
    for (let i = 0; i < data.length; i++) if (!check(data[i])) return false;
    return true;
  };
  const finiteFloat = (x: number) => Number.isFinite(x) && Number.isFinite(Math.fround(x));
  if (!pos || pos.length === 0 || pos.length % 3 !== 0 || !valid(pos, finiteFloat)) {
    throw new StepParseError('invalid_mesh', 'invalid position data in STEP mesh');
  }
  const normals = mesh.attributes.normal?.array;
  if (normals && (normals.length !== pos.length || !valid(normals, finiteFloat))) {
    throw new StepParseError('invalid_mesh', 'invalid normal data in STEP mesh');
  }
  const indices = mesh.index?.array;
  const count = pos.length / 3;
  if (indices?.length ? indices.length % 3 !== 0 ||
      !valid(indices, i => Number.isSafeInteger(i) && i >= 0 && i < count) : count % 3 !== 0) {
    throw new StepParseError('invalid_mesh', 'invalid triangle index data in STEP mesh');
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  if (indices?.length) geometry.setIndex(Array.from(indices));
  if (normals) {
    geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  } else {
    geometry.computeVertexNormals();
  }
  geometry.scale(MM_TO_SCENE, MM_TO_SCENE, MM_TO_SCENE);
  geometry.computeBoundingBox();
  return geometry;
}

export function collectMeshNames(root: OcctNodeJson): Map<number, string> {
  const names = new Map<number, string>();
  const visit = (node: OcctNodeJson, fallback: string) => {
    const label = node.name && node.name.length > 0 ? node.name : fallback;
    for (const idx of node.meshes) names.set(idx, label);
    for (const child of node.children) visit(child, label);
  };
  visit(root, '');
  return names;
}

export function occtResultToParts(result: OcctResultJson, filename: string): StepSummary {
  const warnings: string[] = [];
  if (!result.success || !result.meshes || result.meshes.length === 0) {
    return { parts: [], totalTriangles: 0, warnings: ['no readable solids in STEP file'] };
  }
  const names = result.root ? collectMeshNames(result.root) : new Map<number, string>();
  const parts: StepPart[] = [];
  let totalTriangles = 0;
  result.meshes.forEach((mesh, i) => {
    try {
      const geometry = meshJsonToGeometry(mesh);
      const idx = geometry.getIndex();
      totalTriangles += idx ? idx.count / 3 : geometry.getAttribute('position').count / 3;
      const productName = names.get(i);
      parts.push({ name: productName && productName.length > 0 ? productName : filename, geometry });
    } catch (err) {
      warnings.push(`mesh ${i} skipped: ${(err as Error).message}`);
    }
  });
  if (parts.length === 0) warnings.push('no readable solids in STEP file');
  return { parts, totalTriangles, warnings };
}

// ---------------------------------------------------------------------------
// Structural gate (gate 7: units + malformed inputs must fail closed BEFORE
// the WASM kernel sees the file)
// ---------------------------------------------------------------------------

type StepGate = {
  /** Scale that converts the file's length unit to millimetres. */
  unitScaleToMm: number;
  /** The matching occt-import-js `linearUnit` option. */
  linearUnit: 'millimeter' | 'centimeter' | 'meter' | 'inch' | 'foot';
};

// Scale that converts ONE file unit into millimetres, per SI prefix.
// (metre = 1000 mm, millimetre = 1 mm, …). Exotic prefixes are absent on
// purpose: they fall through to `unsupported_unit_factor`.
const SI_PREFIX_SCALE: Record<string, number> = {
  '': 1000, // bare SI_UNIT($,.METRE.) — the metre
  '.KILO.': 1e6,
  '.DECI.': 100,
  '.CENTI.': 10,
  '.MILLI.': 1,
  '.MICRO.': 0.001,
  '.NANO.': 1e-6,
};

const NAMED_CONVERSION_SCALE: Record<string, number> = {
  MILLIMETRE: 1,
  MILLIMETER: 1,
  CENTIMETRE: 10,
  CENTIMETER: 10,
  METRE: 1000,
  METER: 1000,
  INCH: 25.4,
  FOOT: 304.8,
};

const UNIT_TO_OCCT: Array<{ scale: number; unit: StepGate['linearUnit'] }> = [
  { scale: 1, unit: 'millimeter' },
  { scale: 10, unit: 'centimeter' },
  { scale: 1000, unit: 'meter' },
  { scale: 25.4, unit: 'inch' },
  { scale: 304.8, unit: 'foot' },
];

/** Characters legal in a Part 21 DATA section outside strings/comments. */
function isDataChar(ch: string): boolean {
  return (
    (ch >= 'A' && ch <= 'Z') ||
    (ch >= 'a' && ch <= 'z') ||
    (ch >= '0' && ch <= '9') ||
    ch === '_' ||
    ch === '#' ||
    ch === '(' ||
    ch === ')' ||
    ch === ',' ||
    ch === ';' ||
    ch === '=' ||
    ch === '*' ||
    ch === '+' ||
    ch === '-' ||
    ch === '.' ||
    ch === '$' ||
    ch === ' ' ||
    ch === '\t' ||
    ch === '\r' ||
    ch === '\n'
  );
}

/**
 * Validate structure + units of a STEP payload and resolve its length unit.
 * Throws StepParseError with the same codes as the independent Part 21
 * reader (tests/test_step_two_pass.py). Pure CPU, no WASM.
 */
export function validateStepStructure(bytes: Uint8Array): StepGate {
  if (bytes.length === 0) {
    throw new StepParseError('empty_file', 'STEP file is empty.');
  }
  const text = new TextDecoder('latin1').decode(bytes);
  if (!text.includes('END-ISO-10303-21;')) {
    throw new StepParseError(
      'missing_exchange_footer',
      'STEP file is truncated (missing END-ISO-10303-21 footer).',
    );
  }
  const headerStart = text.search(/ISO-10303-21\s*;/);
  if (headerStart < 0) {
    throw new StepParseError('syntax_error', 'Missing ISO-10303-21 header.');
  }
  const headerEnd = text.indexOf('ENDSEC;', headerStart);
  const dataStart = text.indexOf('DATA;', headerEnd >= 0 ? headerEnd : headerStart);
  if (dataStart < 0) {
    throw new StepParseError('syntax_error', 'STEP file has no DATA section.');
  }
  const dataEnd = text.indexOf('ENDSEC;', dataStart);
  if (dataEnd < 0) {
    throw new StepParseError('syntax_error', 'STEP DATA section is not terminated.');
  }
  const body = text.slice(dataStart + 'DATA;'.length, dataEnd);

  // Single pass: split statements, reject illegal characters and non-finite
  // numeric literals (NaN / Inf tokens), collect entity ids and unit entities.
  const seenIds = new Set<number>();
  const unitEntities = new Map<string, string>();
  // Held on an object so TypeScript does not narrow the closure-mutated
  // value to `null` at the use site.
  const collected = { globalUnitIds: null as string[] | null };
  let statement = '';
  let inString = false;
  let inComment = false;

  const examineStatement = (raw: string) => {
    const stmt = raw.trim();
    if (stmt.length === 0) return;
    if (!/^#\d+\s*=/.test(stmt) && !/^SCOPE$/i.test(stmt) && !/^ENDSCOPE$/i.test(stmt)) {
      throw new StepParseError('syntax_error', `Malformed DATA statement: ${stmt.slice(0, 60)}`);
    }
    const idMatch = /^#(\d+)\s*=/.exec(stmt);
    if (idMatch) {
      const id = Number(idMatch[1]);
      if (seenIds.has(id)) {
        throw new StepParseError('duplicate_entity_id', `Duplicate entity id #${id}.`);
      }
      seenIds.add(id);
      if (/GLOBAL_UNIT_ASSIGNED_CONTEXT/.test(stmt)) {
        const listMatch = /GLOBAL_UNIT_ASSIGNED_CONTEXT\s*\(\s*\(([^)]*)\)/.exec(stmt);
        collected.globalUnitIds = listMatch
          ? listMatch[1]
              .split(',')
              .map((s) => s.trim())
              .filter((s) => s.startsWith('#'))
          : [];
      }
      if (/(?:SI_UNIT|CONVERSION_BASED_UNIT|LENGTH_MEASURE_WITH_UNIT)/.test(stmt)) {
        unitEntities.set(idMatch[1], stmt);
      }
    }
  };

  for (let i = 0; i < body.length; i++) {
    const ch = body[i];
    if (inComment) {
      if (ch === '*' && body[i + 1] === '/') {
        inComment = false;
        i++;
      }
      continue;
    }
    if (inString) {
      if (ch === "'") {
        if (body[i + 1] === "'") {
          statement += "''";
          i++; // escaped quote inside string
        } else {
          inString = false;
          statement += "'";
        }
      } else {
        statement += ch;
      }
      continue;
    }
    if (ch === "'") {
      inString = true;
      statement += ch;
      continue;
    }
    if (ch === '/' && body[i + 1] === '*') {
      inComment = true;
      i++;
      continue;
    }
    if (ch === ';') {
      examineStatement(statement);
      statement = '';
      continue;
    }
    if (!isDataChar(ch)) {
      throw new StepParseError(
        'syntax_error',
        `Illegal character ${JSON.stringify(ch)} in DATA section.`,
      );
    }
    // Non-finite numeric literals: NaN / Inf / Infinity as standalone tokens.
    if (ch === 'N' || ch === 'I' || ch === 'n' || ch === 'i') {
      const wordMatch = /^[A-Za-z]+/.exec(body.slice(i, i + 10));
      if (wordMatch) {
        const word = wordMatch[0];
        const after = body[i + word.length];
        const before = i > 0 ? body[i - 1] : '';
        const boundaryBefore = before === '' || !/[A-Za-z0-9_]/.test(before);
        const boundaryAfter = after === undefined || !/[A-Za-z0-9_]/.test(after);
        if (boundaryBefore && boundaryAfter && /^(NaN|Inf|Infinity)$/i.test(word)) {
          throw new StepParseError('nonfinite_number', `Non-finite number ${word} in DATA.`);
        }
        i += word.length - 1; // scan continues past the whole word
        statement += word;
        continue;
      }
    }
    statement += ch;
  }
  examineStatement(statement);
  if (inString) {
    throw new StepParseError('syntax_error', 'Unterminated string in DATA section.');
  }

  // Unit resolution (fail closed: missing / ambiguous / bogus factor).
  const globalUnitIds = collected.globalUnitIds;
  if (!globalUnitIds || globalUnitIds.length === 0) {
    throw new StepParseError(
      'missing_length_unit',
      'No GLOBAL_UNIT_ASSIGNED_CONTEXT in the STEP file.',
    );
  }
  const scales = new Set<number>();
  for (const ref of globalUnitIds) {
    const id = ref.slice(1);
    const stmt = unitEntities.get(id);
    if (!stmt) continue; // e.g. UNCERTAINTY_MEASURE_WITH_UNIT — not a unit
    const siMatch = /SI_UNIT\s*\(\s*(\.[A-Z]+\.|\$)\s*,\s*\.([A-Z]+)\.\s*\)/.exec(stmt);
    if (siMatch) {
      if (siMatch[2] !== 'METRE') continue; // angle/solid-angle unit in the list
      const prefixKey = siMatch[1] === '$' ? '' : siMatch[1];
      const scale = SI_PREFIX_SCALE[prefixKey];
      if (scale === undefined) {
        throw new StepParseError(
          'unsupported_unit_factor',
          `Unsupported SI prefix ${siMatch[1]} for length unit.`,
        );
      }
      scales.add(scale);
      continue;
    }
    const convMatch = /CONVERSION_BASED_UNIT\s*\(\s*'([^']*)'/.exec(stmt);
    if (convMatch) {
      // Angle conversion units (DEGREE etc.) share the unit chain with the
      // length unit — they are not length, skip them.
      if (/PLANE_ANGLE_UNIT|SOLID_ANGLE_UNIT/.test(stmt)) continue;
      const named = NAMED_CONVERSION_SCALE[convMatch[1].toUpperCase().replace(/[^A-Z]/g, '')];
      if (named !== undefined) {
        scales.add(named);
        continue;
      }
      // Fall back to LENGTH_MEASURE_WITH_UNIT(<measure>, #unit) resolution.
      const lmMatch = /LENGTH_MEASURE_WITH_UNIT\s*\(\s*LENGTH_MEASURE\s*\(\s*([-+0-9.eE]+)\s*\)\s*,\s*#(\d+)/.exec(
        stmt,
      );
      if (lmMatch) {
        const baseStmt = unitEntities.get(lmMatch[2]);
        const baseSi = baseStmt
          ? /SI_UNIT\s*\(\s*(\.[A-Z]+\.|\$)\s*,\s*\.([A-Z]+)\.\s*\)/.exec(baseStmt)
          : null;
        if (baseSi) {
          if (baseSi[2] !== 'METRE') continue; // angle-based conversion unit
          const prefixKey = baseSi[1] === '$' ? '' : baseSi[1];
          const baseScale = SI_PREFIX_SCALE[prefixKey];
          const measure = Number(lmMatch[1]);
          if (baseScale !== undefined && Number.isFinite(measure) && measure > 0) {
            scales.add(measure * baseScale);
            continue;
          }
        }
      }
      throw new StepParseError(
        'missing_length_unit',
        `Cannot resolve conversion-based length unit '${convMatch[1]}'.`,
      );
    }
    // Unknown unit entity shape in the unit chain: fail closed.
    throw new StepParseError('missing_length_unit', 'Unresolvable unit in unit chain.');
  }
  if (scales.size === 0) {
    throw new StepParseError('missing_length_unit', 'No length unit in unit chain.');
  }
  if (scales.size > 1) {
    throw new StepParseError(
      'ambiguous_length_unit',
      `Conflicting length units in unit chain: ${[...scales].join(', ')}.`,
    );
  }
  const scale = [...scales][0];
  if (!Number.isFinite(scale) || scale <= 0 || scale < 1e-6 || scale > 1e6) {
    throw new StepParseError(
      'unsupported_unit_factor',
      `Bogus length-unit factor ${scale}.`,
    );
  }
  const mapped = UNIT_TO_OCCT.find((u) => Math.abs(u.scale - scale) < 1e-9);
  if (!mapped) {
    throw new StepParseError(
      'unsupported_unit_factor',
      `Length-unit factor ${scale} has no occt-import-js equivalent.`,
    );
  }
  return { unitScaleToMm: scale, linearUnit: mapped.unit };
}

// ---------------------------------------------------------------------------
// WASM kernel lifecycle
// ---------------------------------------------------------------------------

type OcctModule = {
  ReadStepFile(bytes: Uint8Array, params?: Record<string, unknown>): OcctResultJson;
};

let occtPromise: Promise<OcctModule> | null = null;
let occtGeneration = 0;

async function getOcct(): Promise<OcctModule> {
  if (!occtPromise) {
    occtGeneration += 1;
    const pending: Promise<OcctModule> = (async () => {
      const init = (await import('occt-import-js')).default;
      // Node (tests/SSR): emscripten finds the wasm next to the wrapper via fs.
      if (typeof process !== 'undefined' && process.versions?.node) {
        return (await init()) as unknown as OcctModule;
      }
      // Browser: route the wasm through the bundler so it works in dev and in
      // the single-file production build (asset is inlined/emitted by Vite).
      const { default: wasmUrl } = await import('occt-import-js/dist/occt-import-js.wasm?url');
      return (await init({ locateFile: () => wasmUrl })) as unknown as OcctModule;
    })();
    occtPromise = pending;
    pending.catch(() => {
      // Failed init must not be cached; only clear our own still-current slot.
      if (occtPromise === pending) occtPromise = null;
    });
  }
  return occtPromise;
}

/** Monotonic counter of kernel (re)initialisations — test observability. */
export function getOcctGeneration(): number {
  return occtGeneration;
}

/**
 * Test seam: install a stub kernel (or null to clear). Used to prove the
 * trap path — a ReadStepFile that throws must produce a clean StepParseError
 * and reset the instance so the next import boots a real kernel.
 */
export function __setOcctReaderForTests(stub: OcctModule | null): void {
  occtPromise = stub ? Promise.resolve(stub) : null;
}

/**
 * Read a STEP payload with the OCCT WASM kernel.
 * Rejects with StepParseError on any structural/unit problem (pre-kernel)
 * or any kernel failure (including traps, which reset the instance).
 */
export async function parseStepBytes(
  bytes: Uint8Array,
  filename: string,
): Promise<StepSummary> {
  const gate = validateStepStructure(bytes); // throws StepParseError, fail closed
  const occt = await getOcct();
  let result: OcctResultJson;
  try {
    result = occt.ReadStepFile(bytes, {
      linearDeflectionType: 'bounding_box_ratio',
      linearDeflection: 1e-4,
      angularDeflection: 0.05,
      linearUnit: gate.linearUnit,
    });
  } catch (err) {
    // A WASM trap can leave the shared instance in an undefined state
    // (F18): reset it so the NEXT import starts from a fresh kernel.
    occtPromise = null;
    throw new StepParseError(
      'reader_trap',
      `OCCT reader trapped on "${filename}": ${
        err instanceof Error ? err.message : String(err)
      }`,
    );
  }
  if (!result || result.success === false || !result.meshes || result.meshes.length === 0) {
    throw new StepParseError(
      'occt_read_failed',
      `OCCT could not read "${filename}" (corrupt or unsupported STEP).`,
    );
  }
  const summary = occtResultToParts(result, filename);
  if (summary.parts.length === 0) {
    throw new StepParseError('no_solids', `No readable solids in "${filename}".`);
  }
  if (summary.parts.length !== result.meshes.length) {
    for (const part of summary.parts) part.geometry.dispose();
    throw new StepParseError('invalid_mesh', 'STEP reader returned an incomplete assembly.');
  }
  return summary;
}
