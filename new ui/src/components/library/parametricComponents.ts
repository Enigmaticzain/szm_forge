/** Definitions and validation for editable mechanical components. */
export type ParametricKind =
  | 'hex-bolt'
  | 'socket-head-screw'
  | 'set-screw'
  | 'hex-nut'
  | 'lock-nut'
  | 'washer'
  | 'flat-head-screw'
  | 'shaft'
  | 'spacer'
  | 'flange'
  | 'spur-gear'
  | 'bearing'
  | 'key'
  | 'dowel-pin';

export type ParametricCategory = 'fasteners' | 'power-transmission';
export type ParametricValue = number | string | boolean;
export type ParametricValues = Record<string, ParametricValue>;

export interface ParametricConfig {
  kind: ParametricKind;
  values: ParametricValues;
}

export interface ParameterDefinition {
  key: string;
  label: string;
  type: 'number' | 'select' | 'boolean';
  group: 'Dimensions' | 'Thread' | 'Specifications';
  unit?: string;
  min?: number;
  max?: number;
  step?: number;
  options?: string[];
  help?: string;
}

export interface StandardPreset {
  id: string;
  label: string;
  values: ParametricValues;
}

export interface ParametricDefinition {
  kind: ParametricKind;
  name: string;
  category: ParametricCategory;
  family: string;
  description: string;
  standard: string;
  parameters: ParameterDefinition[];
  presets?: StandardPreset[];
}

export const PARAMETRIC_CATEGORY_LABELS: Record<ParametricCategory, string> = {
  fasteners: 'Fasteners',
  'power-transmission': 'Power transmission',
};

const materialParameter: ParameterDefinition = {
  key: 'materialGrade', label: 'Material / grade', type: 'select', group: 'Specifications',
  options: ['Class 8.8', 'Class 10.9', 'Class 12.9', 'A2-70', 'C45', '20MnCr5', '52100', 'Brass', 'Al 6061', 'Cast iron', 'Custom steel'],
};
const finishParameter: ParameterDefinition = {
  key: 'finish', label: 'Finish', type: 'select', group: 'Specifications',
  options: ['Zinc plated', 'Black oxide', 'Passivated', 'Ground', 'Plain', 'Custom'],
};
const threadVisibleParameter: ParameterDefinition = {
  key: 'threadVisible', label: 'Show thread', type: 'boolean', group: 'Thread',
  help: 'Visual thread ridge only; not a manufacturing thread model.',
};

interface MetricRow {
  d: number; pitch: number; boltAf: number; boltHead: number;
  socketD: number; socketHead: number; socketAf: number; socketDepth: number;
  nutAf: number; nutHeight: number; washerId: number; washerOd: number; washerThickness: number;
  flatHeadD: number; flatHeadH: number; flatSocketAf: number;
}

const METRIC_ROWS: MetricRow[] = [
  { d: 3, pitch: 0.5, boltAf: 5.5, boltHead: 3, socketD: 5.5, socketHead: 3, socketAf: 2.5, socketDepth: 1.5, nutAf: 5.5, nutHeight: 2.4, washerId: 3.2, washerOd: 7, washerThickness: 0.5, flatHeadD: 6, flatHeadH: 1.7, flatSocketAf: 2 },
  { d: 4, pitch: 0.7, boltAf: 7, boltHead: 2.8, socketD: 7, socketHead: 4, socketAf: 3, socketDepth: 2, nutAf: 7, nutHeight: 3.2, washerId: 4.3, washerOd: 9, washerThickness: 0.8, flatHeadD: 8, flatHeadH: 2.2, flatSocketAf: 2.5 },
  { d: 5, pitch: 0.8, boltAf: 8, boltHead: 3.5, socketD: 8.5, socketHead: 5, socketAf: 4, socketDepth: 2.5, nutAf: 8, nutHeight: 4, washerId: 5.3, washerOd: 10, washerThickness: 1, flatHeadD: 10, flatHeadH: 2.8, flatSocketAf: 3 },
  { d: 6, pitch: 1, boltAf: 10, boltHead: 4, socketD: 10, socketHead: 6, socketAf: 5, socketDepth: 3.5, nutAf: 10, nutHeight: 5, washerId: 6.4, washerOd: 12, washerThickness: 1.6, flatHeadD: 12, flatHeadH: 3.6, flatSocketAf: 4 },
  { d: 8, pitch: 1.25, boltAf: 13, boltHead: 5.3, socketD: 13, socketHead: 8, socketAf: 6, socketDepth: 4, nutAf: 13, nutHeight: 6.5, washerId: 8.4, washerOd: 16, washerThickness: 1.6, flatHeadD: 16, flatHeadH: 4.8, flatSocketAf: 5 },
  { d: 10, pitch: 1.5, boltAf: 16, boltHead: 6.4, socketD: 16, socketHead: 10, socketAf: 8, socketDepth: 5, nutAf: 16, nutHeight: 8, washerId: 10.5, washerOd: 20, washerThickness: 2, flatHeadD: 20, flatHeadH: 6, flatSocketAf: 6 },
  { d: 12, pitch: 1.75, boltAf: 18, boltHead: 7.5, socketD: 18, socketHead: 12, socketAf: 10, socketDepth: 6, nutAf: 18, nutHeight: 10, washerId: 12.5, washerOd: 24, washerThickness: 2.5, flatHeadD: 24, flatHeadH: 7.2, flatSocketAf: 8 },
  { d: 16, pitch: 2, boltAf: 24, boltHead: 10, socketD: 24, socketHead: 16, socketAf: 14, socketDepth: 8, nutAf: 24, nutHeight: 13, washerId: 17, washerOd: 30, washerThickness: 3, flatHeadD: 32, flatHeadH: 9.6, flatSocketAf: 10 },
];

function metricPresets(map: (row: MetricRow) => ParametricValues): StandardPreset[] {
  return METRIC_ROWS.map(row => ({ id: `M${row.d}`, label: `M${row.d}`, values: map(row) }));
}

const standardParameter = (standard: string, options: string[]): ParameterDefinition => ({
  key: 'standard', label: 'Reference standard', type: 'select', group: 'Specifications', options: Array.from(new Set([standard, 'Custom', ...options])),
});
const numberParameter = (
  key: string, label: string, valueUnit: string, min: number, max: number, step = 0.1,
  group: ParameterDefinition['group'] = 'Dimensions', help?: string,
): ParameterDefinition => ({ key, label, unit: valueUnit, type: 'number', min, max, step, group, help });

const definitions: ParametricDefinition[] = [
  {
    kind: 'hex-bolt', name: 'Hex Bolt', category: 'fasteners', family: 'bolts', standard: 'ISO 4017',
    description: 'Metric hex-head bolt with editable length, pitch, head, material and finish.',
    parameters: [
      numberParameter('diameter', 'Nominal diameter', 'mm', 1.6, 64, 0.1),
      numberParameter('length', 'Length under head', 'mm', 2, 500, 1),
      numberParameter('pitch', 'Thread pitch', 'mm', 0.2, 8, 0.05, 'Thread'),
      numberParameter('acrossFlats', 'Head across flats', 'mm', 3, 100, 0.1),
      numberParameter('headHeight', 'Head height', 'mm', 1, 40, 0.1),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 3, 0.05),
      threadVisibleParameter, standardParameter('ISO 4017', ['ISO 4014', 'DIN 933']), materialParameter, finishParameter,
    ],
    presets: metricPresets(row => ({ diameter: row.d, pitch: row.pitch, acrossFlats: row.boltAf, headHeight: row.boltHead })),
  },
  {
    kind: 'socket-head-screw', name: 'Socket Head Cap Screw', category: 'fasteners', family: 'screws', standard: 'ISO 4762',
    description: 'Cylindrical socket-head screw with editable socket, thread and head dimensions.',
    parameters: [
      numberParameter('diameter', 'Nominal diameter', 'mm', 1.6, 64, 0.1),
      numberParameter('length', 'Length under head', 'mm', 2, 500, 1),
      numberParameter('pitch', 'Thread pitch', 'mm', 0.2, 8, 0.05, 'Thread'),
      numberParameter('headDiameter', 'Head diameter', 'mm', 3, 100, 0.1),
      numberParameter('headHeight', 'Head height', 'mm', 1, 40, 0.1),
      numberParameter('socketAcrossFlats', 'Socket across flats', 'mm', 1.5, 30, 0.1),
      numberParameter('socketDepth', 'Socket depth', 'mm', 0.5, 30, 0.1),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 3, 0.05),
      threadVisibleParameter, standardParameter('ISO 4762', ['ISO 4762', 'DIN 912']), materialParameter, finishParameter,
    ],
    presets: metricPresets(row => ({ diameter: row.d, pitch: row.pitch, headDiameter: row.socketD, headHeight: row.socketHead, socketAcrossFlats: row.socketAf, socketDepth: row.socketDepth })),
  },
  {
    kind: 'set-screw', name: 'Hex Socket Set Screw', category: 'fasteners', family: 'screws', standard: 'ISO 4026',
    description: 'Headless socket set screw with editable thread, length and socket.',
    parameters: [
      numberParameter('diameter', 'Nominal diameter', 'mm', 1.6, 64, 0.1),
      numberParameter('length', 'Length', 'mm', 1, 200, 1),
      numberParameter('pitch', 'Thread pitch', 'mm', 0.2, 8, 0.05, 'Thread'),
      numberParameter('socketAcrossFlats', 'Socket across flats', 'mm', 0.8, 30, 0.1),
      numberParameter('socketDepth', 'Socket depth', 'mm', 0.3, 20, 0.1),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 2, 0.05),
      threadVisibleParameter, standardParameter('ISO 4026', ['ISO 4026', 'DIN 916']), materialParameter, finishParameter,
    ],
    presets: metricPresets(row => ({ diameter: row.d, pitch: row.pitch, socketAcrossFlats: Math.max(1, row.socketAf * 0.6), socketDepth: Math.max(0.6, row.socketDepth * 0.55) })),
  },
  {
    kind: 'hex-nut', name: 'Hex Nut', category: 'fasteners', family: 'nuts', standard: 'ISO 4032',
    description: 'Metric hex nut with editable across-flats, height, pitch and thread display.',
    parameters: [
      numberParameter('diameter', 'Nominal diameter', 'mm', 1.6, 64, 0.1),
      numberParameter('pitch', 'Thread pitch', 'mm', 0.2, 8, 0.05, 'Thread'),
      numberParameter('acrossFlats', 'Across flats', 'mm', 3, 100, 0.1),
      numberParameter('height', 'Nut height', 'mm', 1, 40, 0.1),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 2, 0.05),
      threadVisibleParameter, standardParameter('ISO 4032', ['ISO 4032', 'DIN 934']), materialParameter, finishParameter,
    ],
    presets: metricPresets(row => ({ diameter: row.d, pitch: row.pitch, acrossFlats: row.nutAf, height: row.nutHeight })),
  },
  {
    kind: 'lock-nut', name: 'Nylon Insert Lock Nut', category: 'fasteners', family: 'nuts', standard: 'ISO 10511',
    description: 'Lock nut with optional visual nylon insert and editable thread and dimensions.',
    parameters: [
      numberParameter('diameter', 'Nominal diameter', 'mm', 1.6, 64, 0.1),
      numberParameter('pitch', 'Thread pitch', 'mm', 0.2, 8, 0.05, 'Thread'),
      numberParameter('acrossFlats', 'Across flats', 'mm', 3, 100, 0.1),
      numberParameter('height', 'Nut height', 'mm', 1, 40, 0.1),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 2, 0.05),
      { key: 'nylonInsert', label: 'Nylon insert', type: 'boolean', group: 'Specifications' },
      threadVisibleParameter, standardParameter('ISO 10511', ['ISO 10511', 'DIN 985']), materialParameter, finishParameter,
    ],
    presets: metricPresets(row => ({ diameter: row.d, pitch: row.pitch, acrossFlats: row.nutAf, height: row.nutHeight })),
  },
  {
    kind: 'washer', name: 'Flat Washer', category: 'fasteners', family: 'washers', standard: 'ISO 7089',
    description: 'Flat washer with editable inside/outside diameter, thickness and chamfer.',
    parameters: [
      numberParameter('innerDiameter', 'Inside diameter', 'mm', 1, 100, 0.1),
      numberParameter('outerDiameter', 'Outside diameter', 'mm', 2, 200, 0.1),
      numberParameter('thickness', 'Thickness', 'mm', 0.2, 20, 0.05),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 1, 0.02),
      standardParameter('ISO 7089', ['ISO 7093', 'DIN 125']), materialParameter, finishParameter,
    ],
    presets: metricPresets(row => ({ innerDiameter: row.washerId, outerDiameter: row.washerOd, thickness: row.washerThickness })),
  },
  {
    kind: 'flat-head-screw', name: 'Flat Head Socket Screw', category: 'fasteners', family: 'screws', standard: 'ISO 10642',
    description: 'Countersunk socket screw with editable head, socket, length and thread.',
    parameters: [
      numberParameter('diameter', 'Nominal diameter', 'mm', 1.6, 64, 0.1),
      numberParameter('length', 'Total length', 'mm', 2, 500, 1),
      numberParameter('pitch', 'Thread pitch', 'mm', 0.2, 8, 0.05, 'Thread'),
      numberParameter('headDiameter', 'Head diameter', 'mm', 3, 100, 0.1),
      numberParameter('headHeight', 'Head height', 'mm', 1, 40, 0.1),
      numberParameter('socketAcrossFlats', 'Socket across flats', 'mm', 1, 30, 0.1),
      numberParameter('socketDepth', 'Socket depth', 'mm', 0.3, 20, 0.1),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 2, 0.05),
      threadVisibleParameter, standardParameter('ISO 10642', ['ISO 10642', 'DIN 7991']), materialParameter, finishParameter,
    ],
    presets: metricPresets(row => ({ diameter: row.d, pitch: row.pitch, headDiameter: row.flatHeadD, headHeight: row.flatHeadH, socketAcrossFlats: row.flatSocketAf, socketDepth: row.flatSocketAf * 0.55 })),
  },
  {
    kind: 'shaft', name: 'Stepped Shaft', category: 'power-transmission', family: 'shafts', standard: 'Custom',
    description: 'Stepped shaft with editable diameters, lengths, keyway and chamfer.',
    parameters: [
      numberParameter('diameter', 'Main diameter', 'mm', 2, 300, 0.1),
      numberParameter('length', 'Overall length', 'mm', 5, 1000, 1),
      numberParameter('stepDiameter', 'Step diameter', 'mm', 2, 300, 0.1),
      numberParameter('stepLength', 'Step length', 'mm', 1, 900, 1),
      numberParameter('keywayWidth', 'Keyway width', 'mm', 1, 60, 0.1),
      numberParameter('keywayDepth', 'Keyway depth', 'mm', 0.2, 30, 0.1),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 5, 0.1),
      { key: 'keyway', label: 'Cut keyway', type: 'boolean', group: 'Dimensions' },
      { key: 'fit', label: 'Fit reference', type: 'select', group: 'Specifications', options: ['Custom', 'H7/g6', 'k6', 'm6'] },
      standardParameter('Custom', ['DIN 662', 'ISO 286']), materialParameter, finishParameter,
    ],
  },
  {
    kind: 'spacer', name: 'Tube Spacer', category: 'power-transmission', family: 'spacers', standard: 'Custom',
    description: 'Hollow cylindrical spacer with editable bore, outside diameter and length.',
    parameters: [
      numberParameter('outerDiameter', 'Outside diameter', 'mm', 2, 300, 0.1),
      numberParameter('innerDiameter', 'Inside diameter', 'mm', 1, 250, 0.1),
      numberParameter('length', 'Length', 'mm', 1, 500, 1),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 3, 0.05),
      { key: 'fit', label: 'Fit reference', type: 'select', group: 'Specifications', options: ['Custom', 'H7', 'g6', 'F7'] },
      standardParameter('Custom', ['DIN 179', 'ISO 286']), materialParameter, finishParameter,
    ],
  },
  {
    kind: 'flange', name: 'Bolted Flange', category: 'power-transmission', family: 'flanges', standard: 'Custom',
    description: 'Circular flange with editable bore, bolt circle, hole count and thickness.',
    parameters: [
      numberParameter('outerDiameter', 'Outside diameter', 'mm', 10, 600, 0.5),
      numberParameter('boreDiameter', 'Center bore', 'mm', 1, 500, 0.5),
      numberParameter('thickness', 'Thickness', 'mm', 2, 100, 0.5),
      numberParameter('boltCircleDiameter', 'Bolt circle diameter', 'mm', 5, 550, 0.5),
      { key: 'boltHoles', label: 'Bolt hole count', type: 'number', min: 3, max: 24, step: 1, group: 'Dimensions' },
      numberParameter('boltHoleDiameter', 'Bolt hole diameter', 'mm', 1, 80, 0.5),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 3, 0.1),
      standardParameter('Custom', ['DIN 2576', 'ISO 7005']), materialParameter, finishParameter,
    ],
  },
  {
    kind: 'spur-gear', name: 'Spur Gear', category: 'power-transmission', family: 'gears', standard: 'Custom',
    description: 'Involute-style visual spur gear controlled by module, tooth count, face width and bore.',
    parameters: [
      numberParameter('module', 'Module', 'mm', 0.2, 12, 0.1, 'Thread'),
      numberParameter('teeth', 'Tooth count', 'mm', 8, 120, 1, 'Thread'),
      numberParameter('faceWidth', 'Face width', 'mm', 2, 150, 1),
      numberParameter('boreDiameter', 'Bore diameter', 'mm', 1, 150, 0.5),
      numberParameter('pressureAngle', 'Pressure angle', 'deg', 14.5, 30, 0.5),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 2, 0.05),
      standardParameter('Custom', ['DIN 867', 'ISO 53']), materialParameter, finishParameter,
    ],
  },
  {
    kind: 'bearing', name: 'Deep Groove Ball Bearing', category: 'power-transmission', family: 'bearings', standard: '6200 reference',
    description: 'Visual ball bearing with editable bore, outside diameter, width and ball count.',
    parameters: [
      numberParameter('innerDiameter', 'Bore diameter', 'mm', 3, 200, 0.5),
      numberParameter('outerDiameter', 'Outside diameter', 'mm', 5, 400, 0.5),
      numberParameter('width', 'Width', 'mm', 2, 100, 0.5),
      numberParameter('ballCount', 'Ball count', 'mm', 5, 20, 1),
      { key: 'seal', label: 'Seal / shield', type: 'select', group: 'Specifications', options: ['Open', 'Metal shields', 'Rubber seals'] },
      standardParameter('6200 reference', ['6000 reference', '6200 reference', 'Custom']), materialParameter, finishParameter,
    ],
    presets: [
      { id: '6000', label: '6000 · 10 × 26 × 8', values: { innerDiameter: 10, outerDiameter: 26, width: 8, ballCount: 9 } },
      { id: '6200', label: '6200 · 10 × 30 × 9', values: { innerDiameter: 10, outerDiameter: 30, width: 9, ballCount: 8 } },
      { id: '6300', label: '6300 · 10 × 35 × 11', values: { innerDiameter: 10, outerDiameter: 35, width: 11, ballCount: 8 } },
    ],
  },
  {
    kind: 'key', name: 'Parallel Key', category: 'power-transmission', family: 'keys', standard: 'DIN 6885',
    description: 'Parallel key with editable width, height, length and chamfer.',
    parameters: [
      numberParameter('width', 'Width', 'mm', 1, 60, 0.1),
      numberParameter('height', 'Height', 'mm', 1, 60, 0.1),
      numberParameter('length', 'Length', 'mm', 3, 500, 1),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 2, 0.05),
      standardParameter('DIN 6885', ['DIN 6885', 'ISO 2491']), materialParameter, finishParameter,
    ],
    presets: [
      { id: '5x5x20', label: '5 × 5 × 20', values: { width: 5, height: 5, length: 20 } },
      { id: '6x6x30', label: '6 × 6 × 30', values: { width: 6, height: 6, length: 30 } },
      { id: '8x7x40', label: '8 × 7 × 40', values: { width: 8, height: 7, length: 40 } },
      { id: '10x8x50', label: '10 × 8 × 50', values: { width: 10, height: 8, length: 50 } },
    ],
  },
  {
    kind: 'dowel-pin', name: 'Hardened Dowel Pin', category: 'power-transmission', family: 'pins', standard: 'ISO 2338',
    description: 'Cylindrical dowel pin with editable diameter, length, chamfer and fit reference.',
    parameters: [
      numberParameter('diameter', 'Diameter', 'mm', 1, 100, 0.1),
      numberParameter('length', 'Length', 'mm', 2, 300, 1),
      numberParameter('chamfer', 'Chamfer', 'mm', 0, 3, 0.05),
      { key: 'fit', label: 'Fit reference', type: 'select', group: 'Specifications', options: ['Custom', 'm6', 'h6', 'h7'] },
      standardParameter('ISO 2338', ['ISO 2338', 'DIN 6325']), materialParameter, finishParameter,
    ],
  },
];

export const PARAMETRIC_DEFINITIONS = definitions;
export const PARAMETRIC_KINDS = definitions.map(definition => definition.kind);

export function getParametricDefinition(kind: ParametricKind): ParametricDefinition {
  const definition = definitions.find(item => item.kind === kind);
  if (!definition) throw new Error(`Unknown parametric component: ${kind}`);
  return definition;
}

export function defaultParametricConfig(kind: ParametricKind): ParametricConfig {
  getParametricDefinition(kind); // Validate the kind before returning defaults.
  // Defaults are declared explicitly below to keep preset application clear.
  const defaults: Record<ParametricKind, ParametricValues> = {
    'hex-bolt': { diameter: 6, length: 30, pitch: 1, acrossFlats: 10, headHeight: 4, chamfer: 0.4, threadVisible: true, standard: 'ISO 4017', materialGrade: 'Class 8.8', finish: 'Zinc plated' },
    'socket-head-screw': { diameter: 6, length: 30, pitch: 1, headDiameter: 10, headHeight: 6, socketAcrossFlats: 5, socketDepth: 3.5, chamfer: 0.3, threadVisible: true, standard: 'ISO 4762', materialGrade: 'Class 12.9', finish: 'Black oxide' },
    'set-screw': { diameter: 6, length: 6, pitch: 1, socketAcrossFlats: 3, socketDepth: 2, chamfer: 0.2, threadVisible: true, standard: 'ISO 4026', materialGrade: 'Class 12.9', finish: 'Black oxide' },
    'hex-nut': { diameter: 6, pitch: 1, acrossFlats: 10, height: 5, chamfer: 0.4, threadVisible: true, standard: 'ISO 4032', materialGrade: 'Class 8.8', finish: 'Zinc plated' },
    'lock-nut': { diameter: 6, pitch: 1, acrossFlats: 10, height: 5, chamfer: 0.3, nylonInsert: true, threadVisible: true, standard: 'ISO 10511', materialGrade: 'Class 8.8', finish: 'Zinc plated' },
    washer: { innerDiameter: 6.4, outerDiameter: 12, thickness: 1.6, chamfer: 0.1, standard: 'ISO 7089', materialGrade: 'A2-70', finish: 'Passivated' },
    'flat-head-screw': { diameter: 6, length: 20, pitch: 1, headDiameter: 12, headHeight: 3.6, socketAcrossFlats: 4, socketDepth: 2.2, chamfer: 0.3, threadVisible: true, standard: 'ISO 10642', materialGrade: 'A2-70', finish: 'Passivated' },
    shaft: { diameter: 20, length: 100, stepDiameter: 14, stepLength: 30, keywayWidth: 6, keywayDepth: 2.5, chamfer: 0.5, keyway: true, fit: 'H7/g6', standard: 'Custom', materialGrade: 'C45', finish: 'Ground' },
    spacer: { outerDiameter: 12, innerDiameter: 6, length: 20, chamfer: 0.2, fit: 'Custom', standard: 'Custom', materialGrade: 'Brass', finish: 'Plain' },
    flange: { outerDiameter: 80, boreDiameter: 30, thickness: 10, boltCircleDiameter: 60, boltHoles: 6, boltHoleDiameter: 8, chamfer: 0.5, standard: 'Custom', materialGrade: 'Cast iron', finish: 'Plain' },
    'spur-gear': { module: 2, teeth: 20, faceWidth: 10, boreDiameter: 10, pressureAngle: 20, chamfer: 0.2, standard: 'Custom', materialGrade: '20MnCr5', finish: 'Ground' },
    bearing: { innerDiameter: 10, outerDiameter: 30, width: 9, ballCount: 8, seal: 'Open', standard: '6200 reference', materialGrade: '52100', finish: 'Plain' },
    key: { width: 8, height: 7, length: 40, chamfer: 0.3, standard: 'DIN 6885', materialGrade: 'C45', finish: 'Plain' },
    'dowel-pin': { diameter: 6, length: 20, chamfer: 0.3, fit: 'm6', standard: 'ISO 2338', materialGrade: '52100', finish: 'Ground' },
  };
  return { kind, values: { ...defaults[kind] } };
}

export function validateParametricConfig(config: ParametricConfig): string[] {
  const definition = getParametricDefinition(config.kind);
  const errors: string[] = [];
  for (const parameter of definition.parameters) {
    const value = config.values[parameter.key];
    if (parameter.type === 'number') {
      if (typeof value !== 'number' || !Number.isFinite(value)) errors.push(`${parameter.label} is required.`);
      else if (parameter.min !== undefined && value < parameter.min) errors.push(`${parameter.label} must be at least ${parameter.min} ${parameter.unit ?? ''}.`);
      else if (parameter.max !== undefined && value > parameter.max) errors.push(`${parameter.label} must be at most ${parameter.max} ${parameter.unit ?? ''}.`);
    } else if (parameter.type === 'select') {
      if (typeof value !== 'string' || !parameter.options?.includes(value)) errors.push(`${parameter.label} is invalid.`);
    } else if (typeof value !== 'boolean') errors.push(`${parameter.label} is invalid.`);
  }
  if (errors.length) return errors;
  for (const key of ['teeth', 'boltHoles', 'ballCount']) {
    if (key in config.values && !Number.isInteger(config.values[key])) errors.push(`${key} must be a whole number.`);
  }
  if (errors.length) return errors;
  const v = config.values;
  const n = (key: string) => Number(v[key]);
  if (['washer', 'spacer', 'bearing', 'flange'].includes(config.kind) && n('innerDiameter') >= n('outerDiameter')) {
    errors.push('Inside diameter must be smaller than outside diameter.');
  }
  if (['hex-bolt', 'socket-head-screw', 'set-screw', 'hex-nut', 'lock-nut', 'flat-head-screw'].includes(config.kind)) {
    if (n('pitch') >= n('diameter')) errors.push('Thread pitch must be smaller than the nominal diameter.');
  }
  if ((config.kind === 'hex-bolt' || config.kind === 'hex-nut' || config.kind === 'lock-nut')
    && n('acrossFlats') <= n('diameter')) errors.push('Head or nut across-flats must leave material around the nominal diameter.');
  if (config.kind === 'socket-head-screw' && n('headDiameter') < n('diameter')) errors.push('Head diameter must be at least the nominal diameter.');
  if (config.kind === 'flat-head-screw') {
    if (n('headDiameter') <= n('diameter')) errors.push('Countersunk head diameter must be larger than the nominal diameter.');
    if (n('headHeight') > n('length')) errors.push('Total screw length must include the countersunk head.');
  }
  if (config.kind === 'flange') {
    if (n('boreDiameter') >= n('outerDiameter')) errors.push('Center bore must be smaller than the flange outside diameter.');
    if (n('boltCircleDiameter') + n('boltHoleDiameter') >= n('outerDiameter')) errors.push('Bolt holes extend beyond the flange outside diameter.');
    if (n('boltCircleDiameter') <= n('boreDiameter') + n('boltHoleDiameter')) errors.push('Bolt circle must clear the center bore and holes.');
    if (Math.PI * n('boltCircleDiameter') / n('boltHoles') <= n('boltHoleDiameter') * 1.1) errors.push('Bolt holes are too close to one another; use a larger bolt circle or fewer holes.');
    if (n('chamfer') >= (n('outerDiameter') - n('boltCircleDiameter') - n('boltHoleDiameter')) / 2) errors.push('Chamfer is too large for the ligament around the bolt holes.');
  }
  if (config.kind === 'spur-gear' && n('boreDiameter') >= n('module') * (n('teeth') - 2.5)) errors.push('Gear bore must be smaller than the tooth root diameter.');
  if (config.kind === 'shaft') {
    if (n('stepLength') >= n('length')) errors.push('Step length must be shorter than the overall shaft length.');
    if (n('stepDiameter') > n('diameter')) errors.push('Step diameter cannot exceed the main shaft diameter.');
    if (v.keyway && n('keywayWidth') >= n('diameter')) errors.push('Keyway width must be smaller than the shaft diameter.');
    if (v.keyway && n('keywayDepth') >= n('diameter') / 2) errors.push('Keyway depth must be less than half the shaft diameter.');
  }
  if (config.kind === 'socket-head-screw' || config.kind === 'set-screw' || config.kind === 'flat-head-screw') {
    if (n('socketDepth') >= n(config.kind === 'set-screw' ? 'length' : 'headHeight')) errors.push('Socket depth must be smaller than the head or screw length.');
    if (n('socketAcrossFlats') >= n(config.kind === 'set-screw' ? 'diameter' : 'headDiameter')) errors.push('Socket must fit inside the head.');
    const socketRadius = n('socketAcrossFlats') / Math.sqrt(3);
    if (config.kind === 'socket-head-screw' && socketRadius >= n('headDiameter') / 2 - n('chamfer')) errors.push('Socket corners must fit inside the chamfered head.');
    if (config.kind === 'flat-head-screw' && socketRadius >= n('diameter') / 2 - n('chamfer')) errors.push('Socket corners must fit inside the screw at the head opening.');
    if (config.kind === 'set-screw' && socketRadius >= n('diameter') / 2 - n('pitch') * 0.5) errors.push('Socket is too large for the chamfered screw end.');
  }
  return errors;
}

export function isParametricConfig(value: unknown): value is ParametricConfig {
  if (!value || typeof value !== 'object') return false;
  const candidate = value as { kind?: unknown; values?: unknown };
  if (typeof candidate.kind !== 'string' || !PARAMETRIC_KINDS.includes(candidate.kind as ParametricKind)) return false;
  if (!candidate.values || typeof candidate.values !== 'object' || Array.isArray(candidate.values)) return false;
  return validateParametricConfig(candidate as ParametricConfig).length === 0;
}

export function parametricDesignation(config: ParametricConfig): string {
  const v = config.values;
  const n = (key: string) => Number(v[key]);
  switch (config.kind) {
    case 'hex-bolt': return `M${n('diameter')} × ${n('length')} · ${n('pitch')} mm pitch`;
    case 'socket-head-screw': return `M${n('diameter')} × ${n('length')} · socket ${n('socketAcrossFlats')} mm`;
    case 'set-screw': return `M${n('diameter')} × ${n('length')} · ${n('pitch')} mm pitch`;
    case 'hex-nut':
    case 'lock-nut': return `M${n('diameter')} · AF ${n('acrossFlats')} mm · H ${n('height')} mm`;
    case 'washer': return `ID ${n('innerDiameter')} · OD ${n('outerDiameter')} · ${n('thickness')} mm`;
    case 'flat-head-screw': return `M${n('diameter')} × ${n('length')} · head Ø${n('headDiameter')}`;
    case 'shaft': return `Ø${n('diameter')} × ${n('length')} · step Ø${n('stepDiameter')}`;
    case 'spacer': return `OD ${n('outerDiameter')} · ID ${n('innerDiameter')} · ${n('length')} mm`;
    case 'flange': return `DN ${n('boreDiameter')} · Ø${n('outerDiameter')} · ${n('boltHoles')} × Ø${n('boltHoleDiameter')}`;
    case 'spur-gear': return `m${n('module')} · z${n('teeth')} · face ${n('faceWidth')} mm`;
    case 'bearing': return `${n('innerDiameter')} × ${n('outerDiameter')} × ${n('width')} mm`;
    case 'key': return `${n('width')} × ${n('height')} × ${n('length')} mm`;
    case 'dowel-pin': return `Ø${n('diameter')} × ${n('length')} mm`;
  }
}

const MATERIAL_DENSITIES: Record<string, number> = {
  'Class 8.8': 7850, 'Class 10.9': 7850, 'Class 12.9': 7850, 'A2-70': 8000,
  C45: 7850, '20MnCr5': 7850, '52100': 7810, Brass: 8500, 'Al 6061': 2700,
  'Cast iron': 7200, 'Custom steel': 7850,
};

export function materialDensity(grade: string): number {
  return MATERIAL_DENSITIES[grade] ?? 7850;
}

/** Analytical workshop envelope in millimetres, Y-up. */
export function parametricEnvelope(config: ParametricConfig): { x: number; y: number; z: number } {
  const v = config.values;
  const n = (key: string) => Number(v[key]);
  let x = 0, y = 0, z = 0;
  switch (config.kind) {
    case 'hex-bolt': x = Math.max(n('diameter'), n('acrossFlats')); z = Math.max(n('diameter'), n('acrossFlats') * 2 / Math.sqrt(3)); y = n('headHeight') + n('length'); break;
    case 'socket-head-screw': x = z = Math.max(n('diameter'), n('headDiameter')); y = n('headHeight') + n('length'); break;
    case 'set-screw': x = z = n('diameter'); y = n('length'); break;
    case 'hex-nut':
    case 'lock-nut': x = n('acrossFlats'); z = n('acrossFlats') * 2 / Math.sqrt(3); y = n('height'); break;
    case 'washer': x = z = n('outerDiameter'); y = n('thickness'); break;
    case 'flat-head-screw': x = z = Math.max(n('headDiameter'), n('diameter')); y = n('length'); break;
    case 'shaft': x = z = Math.max(n('diameter'), n('stepDiameter')); y = n('length'); break;
    case 'spacer': x = z = n('outerDiameter'); y = n('length'); break;
    case 'flange': x = z = n('outerDiameter'); y = n('thickness'); break;
    case 'spur-gear': x = z = n('module') * n('teeth') + 2 * n('module'); y = n('faceWidth'); break;
    case 'bearing': x = z = n('outerDiameter'); y = n('width'); break;
    case 'key': x = n('width'); y = n('length'); z = n('height'); break;
    case 'dowel-pin': x = z = n('diameter'); y = n('length'); break;
  }
  return { x, y, z };
}
