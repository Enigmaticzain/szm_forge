/**
 * Virtual store room — the catalogue of everything an engineer can "issue"
 * into a virtual workshop. Data is modelled on real shop equipment so the
 * acceptance tests and telemetry behave like the physical machine.
 */
import type { CatalogItem } from './types';
import {
  COMPONENT_LIBRARY,
  FAMILY_LABELS,
  libraryFootprint,
} from '../../components/library/componentLibrary.ts';
import {
  PARAMETRIC_DEFINITIONS,
  defaultParametricConfig,
  parametricEnvelope,
} from '../../components/library/parametricComponents.ts';

/** Real mesh-backed entries; mass stays unknown rather than being invented. */
const LIBRARY_CATALOG_ITEMS: CatalogItem[] = COMPONENT_LIBRARY
  .filter(model => model.category !== 'reference')
  .map(model => ({
    id: model.id,
    sku: `3D-${model.id.replace(/^asset-/, '').toUpperCase()}`,
    name: model.name,
    category: 'component',
    shape: 'box',
    description: model.description,
    footprint: libraryFootprint(model),
    massKg: 0,
    color: model.category === 'robotics' ? '#d08a35' : model.category === 'electronics' ? '#73b58b' : '#8fb8c8',
    material: 'Visual mesh',
    assetId: model.id,
    specs: {
      format: model.format.toUpperCase(),
      family: FAMILY_LABELS[model.family] ?? model.family,
      ...(model.designation ? { designation: model.designation } : {}),
      sourceUnits: model.units,
      license: model.source.license,
      ...(model.source.dataset ? { dataset: model.source.dataset.id } : {}),
      massKg: 'unknown',
      visualOnly: true,
    },
  }));

/** Editable standard parts use a default metric recipe and a metre footprint. */
const PARAMETRIC_CATALOG_ITEMS: CatalogItem[] = PARAMETRIC_DEFINITIONS.map(definition => {
  const config = defaultParametricConfig(definition.kind);
  const envelope = parametricEnvelope(config);
  return {
    id: `editable-${definition.kind}`,
    sku: `PARAM-${definition.kind.toUpperCase()}`,
    name: definition.name,
    category: 'component',
    shape: definition.kind === 'key' || definition.kind === 'spur-gear' ? 'box' : 'cylinder',
    description: `${definition.description} Edit dimensions and specifications after placement.`,
    footprint: { x: envelope.x / 1000, y: envelope.y / 1000, z: envelope.z / 1000 },
    massKg: 0,
    color: '#79b8d1',
    material: String(config.values.materialGrade),
    parametricKind: definition.kind,
    specs: {
      family: definition.family,
      standard: definition.standard,
      editable: true,
      visualOnly: true,
      massKg: 'estimated per instance',
    },
  };
});

export const CATALOG: CatalogItem[] = [
  // ── Machine tools ──────────────────────────────────────────────────────────
  {
    id: 'mac-cnc-mill',
    sku: 'MAC-CNC-3AX',
    name: '3-Axis CNC Machining Centre',
    category: 'machine',
    shape: 'box',
    description: 'Vertical machining centre with 3 linear axes, coolant and a 24-tool carousel.',
    footprint: { x: 2.2, y: 2.1, z: 2.0 },
    massKg: 3800,
    powerKw: 18.5,
    material: 'Cast iron / steel',
    color: '#4a6b8a',
    machine: {
      axes: 3,
      control: 'Syntec 11Ma',
      spindleRpm: [6000, 12000],
      maxFeedMmMin: 8000,
      accuracyMicron: 8,
      hasCoolant: true,
      hasProbe: true,
      workEnvelopeMm: [850, 500, 500],
      payloadKg: 500,
    },
    specs: {
      spindleTaper: 'BT40',
      tableSizeMm: '1000 × 500',
      toolPositions: 24,
      positioningAccuracyUm: 8,
    },
  },
  {
    id: 'mac-cnc-lathe',
    sku: 'MAC-CNC-LATHE',
    name: 'CNC Turning Centre',
    category: 'machine',
    shape: 'box',
    description: '2-axis slant-bed lathe with live tooling and parts catcher.',
    footprint: { x: 2.6, y: 1.9, z: 1.6 },
    massKg: 3200,
    powerKw: 15,
    material: 'Cast iron / steel',
    color: '#5a6e5a',
    machine: {
      axes: 2,
      control: 'Fanuc 0i-TF',
      spindleRpm: [500, 5000],
      maxFeedMmMin: 3000,
      accuracyMicron: 6,
      hasCoolant: true,
      hasProbe: false,
      workEnvelopeMm: [380, 650, 0],
      payloadKg: 180,
    },
    specs: {
      maxTurnDiameterMm: 380,
      maxTurnLengthMm: 650,
      chuckSizeIn: 8,
      liveTooling: true,
    },
  },
  {
    id: 'mac-3d-printer',
    sku: 'MAC-AM-FDM',
    name: 'Industrial FDM Additive Cell',
    category: 'machine',
    shape: 'box',
    description: 'Enclosed FDM additive cell with HEPA filtration and chamber heating.',
    footprint: { x: 1.4, y: 1.8, z: 1.2 },
    massKg: 220,
    powerKw: 3.2,
    material: 'Steel frame / PC-ABS',
    color: '#8a5a4a',
    machine: {
      axes: 3,
      control: 'PrusaConnect',
      spindleRpm: [0, 0],
      maxFeedMmMin: 200,
      accuracyMicron: 20,
      hasCoolant: false,
      hasProbe: true,
      workEnvelopeMm: [300, 300, 300],
      payloadKg: 2,
    },
    specs: {
      nozzleDiameterMm: 0.4,
      layerResolutionUm: '50–300',
      chamberTempC: 60,
      filtration: 'HEPA + carbon',
    },
  },
  {
    id: 'mac-robot-arm',
    sku: 'MAC-ROB-6AX',
    name: '6-Axis Robotic Arm Cell',
    category: 'machine',
    shape: 'robot',
    description: 'Collaborative 6-axis arm on a steel base with a gripper and fenced cell.',
    footprint: { x: 1.6, y: 1.4, z: 1.6 },
    massKg: 640,
    powerKw: 2.4,
    material: 'Aluminium / steel',
    color: '#c08a3e',
    machine: {
      axes: 6,
      control: 'UR PolyScope',
      spindleRpm: [0, 0],
      maxFeedMmMin: 1000,
      accuracyMicron: 100,
      hasCoolant: false,
      hasProbe: false,
      workEnvelopeMm: [1300, 1300, 1300],
      payloadKg: 12,
    },
    specs: {
      reachMm: 1300,
      repeatabilityMm: 0.1,
      payloadKg: 12,
      safety: 'Power & force limiting (ISO/TS 15066)',
    },
  },
  {
    id: 'mac-band-saw',
    sku: 'MAC-SAW-H',
    name: 'Horizontal Bandsaw',
    category: 'machine',
    shape: 'box',
    description: 'Semi-automatic horizontal bandsaw for bar and tube stock.',
    footprint: { x: 1.5, y: 1.3, z: 0.9 },
    massKg: 480,
    powerKw: 2.2,
    material: 'Steel',
    color: '#6b6b6b',
    machine: {
      axes: 1,
      control: 'Manual / PLC',
      spindleRpm: [20, 90],
      maxFeedMmMin: 120,
      accuracyMicron: 200,
      hasCoolant: true,
      hasProbe: false,
      workEnvelopeMm: [400, 300, 0],
      payloadKg: 300,
    },
    specs: {
      bladeSpeedMmin: '20–90',
      cutCapacityMm: 'Ø300 / 400×300',
      driveKw: 2.2,
    },
  },
  {
    id: 'mac-drill-press',
    sku: 'MAC-DRILL',
    name: 'Pedestal Drill Press',
    category: 'machine',
    shape: 'cylinder',
    description: '16-speed pedestal drill with laser crosshair and table elevation.',
    footprint: { x: 0.8, y: 1.9, z: 0.8 },
    massKg: 145,
    powerKw: 0.75,
    material: 'Cast iron',
    color: '#3e6b8a',
    machine: {
      axes: 1,
      control: 'Manual',
      spindleRpm: [120, 3000],
      maxFeedMmMin: 300,
      accuracyMicron: 50,
      hasCoolant: false,
      hasProbe: false,
      workEnvelopeMm: [300, 300, 400],
      payloadKg: 25,
    },
    specs: {
      chuckCapacityMm: 16,
      spindleTravelMm: 80,
      speeds: 16,
    },
  },
  {
    id: 'mac-welder',
    sku: 'MAC-WELD-TIG',
    name: 'TIG/MMA Welding Station',
    category: 'machine',
    shape: 'cabinet',
    description: '400 A TIG/MMA inverter station with gas solenoid and water cooler.',
    footprint: { x: 0.9, y: 1.2, z: 1.0 },
    massKg: 95,
    powerKw: 9.5,
    material: 'Steel',
    color: '#8a3e3e',
    machine: {
      axes: 0,
      control: 'Digital TIG',
      spindleRpm: [0, 0],
      maxFeedMmMin: 0,
      accuracyMicron: 0,
      hasCoolant: true,
      hasProbe: false,
      workEnvelopeMm: [0, 0, 0],
      payloadKg: 0,
    },
    specs: {
      outputA: '10–400',
      processes: 'TIG DC / MMA',
      dutyCycle60: '400 A',
      gas: 'Argon',
    },
  },
  {
    id: 'mac-surface-grinder',
    sku: 'MAC-GRIND-S',
    name: 'Surface Grinder',
    category: 'machine',
    shape: 'box',
    description: 'Hydraulic surface grinder with magnetic chuck and coolant.',
    footprint: { x: 2.0, y: 1.8, z: 1.5 },
    massKg: 2900,
    powerKw: 7.5,
    material: 'Cast iron / steel',
    color: '#5a5a8a',
    machine: {
      axes: 3,
      control: 'Hydraulic + DRO',
      spindleRpm: [1400, 2800],
      maxFeedMmMin: 1500,
      accuracyMicron: 2,
      hasCoolant: true,
      hasProbe: false,
      workEnvelopeMm: [600, 300, 400],
      payloadKg: 200,
    },
    specs: {
      tableSizeMm: '600 × 300',
      wheelDiaMm: 305,
      surfaceFinishRa: '0.4',
    },
  },

  // ── Hand & measuring tools ─────────────────────────────────────────────────
  {
    id: 'tl-torque-wrench',
    sku: 'TL-TQ-200',
    name: 'Torque Wrench 20–200 N·m',
    category: 'tool',
    shape: 'box',
    description: 'Click-type torque wrench, calibrated, with certificate.',
    footprint: { x: 0.5, y: 0.08, z: 0.08 },
    massKg: 1.8,
    color: '#c0c0c0',
    material: 'Chrome vanadium',
    specs: { rangeNm: '20–200', accuracy: '±3 %', drive: '1/2 in', certified: true },
  },
  {
    id: 'tl-caliper',
    sku: 'TL-CAL-150',
    name: 'Digital Caliper 150 mm',
    category: 'tool',
    shape: 'box',
    description: 'IP54 digital caliper with data output.',
    footprint: { x: 0.22, y: 0.03, z: 0.05 },
    massKg: 0.16,
    color: '#e0e0e0',
    material: 'Stainless steel',
    specs: { rangeMm: 150, resolutionMm: 0.01, accuracyMm: 0.03, ipRating: 'IP54' },
  },
  {
    id: 'tl-multimeter',
    sku: 'TL-DMM-TRUE',
    name: 'True-RMS Multimeter',
    category: 'tool',
    shape: 'box',
    description: '6000-count True-RMS multimeter with CAT III 1000 V.',
    footprint: { x: 0.09, y: 0.18, z: 0.04 },
    massKg: 0.35,
    color: '#d0a020',
    material: 'ABS',
    specs: { counts: 6000, trueRms: true, catRating: 'CAT III 1000 V', bluetooth: true },
  },
  {
    id: 'tl-endmill-set',
    sku: 'TL-EM-SET',
    name: 'Solid Carbide End Mill Set',
    category: 'tool',
    shape: 'box',
    description: '10-piece TiAlN-coated carbide end mill set, Ø3–12 mm.',
    footprint: { x: 0.2, y: 0.05, z: 0.12 },
    massKg: 0.6,
    color: '#8a8a9a',
    material: 'Carbide',
    specs: { pieces: 10, diametersMm: '3–12', coating: 'TiAlN', helix: '35°' },
  },

  // ── Material stock ─────────────────────────────────────────────────────────
  {
    id: 'mat-steel-bar',
    sku: 'MAT-ST-BAR',
    name: 'Steel Bar Stock Rack',
    category: 'material',
    shape: 'rack',
    description: 'Rack of 42CrMo4 round bar, Ø20–80 mm, 3 m lengths.',
    footprint: { x: 2.4, y: 1.6, z: 0.8 },
    massKg: 850,
    color: '#7a7a7a',
    material: '42CrMo4 steel',
    specs: { densityKgm3: 7850, diametersMm: '20–80', lengthMm: 3000, quantity: 40 },
  },
  {
    id: 'mat-alu-sheet',
    sku: 'MAT-AL-SHT',
    name: 'Aluminium Sheet Rack',
    category: 'material',
    shape: 'rack',
    description: '6061-T6 sheet and plate, 1–12 mm, 1.2 × 2.4 m sheets.',
    footprint: { x: 2.6, y: 1.5, z: 0.7 },
    massKg: 620,
    color: '#b8b8c0',
    material: 'Al-6061-T6',
    specs: { densityKgm3: 2700, thicknessesMm: '1–12', sheetMm: '1200 × 2400' },
  },
  {
    id: 'mat-ti-bar',
    sku: 'MAT-TI-BAR',
    name: 'Titanium Bar (Controlled)',
    category: 'material',
    shape: 'rack',
    description: 'Ti-6Al-4V bar stock in a locked, batch-tracked cabinet.',
    footprint: { x: 1.2, y: 1.4, z: 0.6 },
    massKg: 300,
    color: '#a8a8b8',
    material: 'Ti-6Al-4V',
    specs: { densityKgm3: 4430, grade: 'Grade 5', traceability: 'Heat-number lot', locked: true },
  },
  {
    id: 'mat-filament',
    sku: 'MAT-AM-PA',
    name: 'PA12 Filament Spools',
    category: 'material',
    shape: 'cabinet',
    description: 'Dry-boxed PA12 and PETG spools for the additive cell.',
    footprint: { x: 0.6, y: 0.9, z: 0.6 },
    massKg: 24,
    color: '#4a8a7a',
    material: 'PA12 / PETG',
    specs: { spoolKg: 1, quantity: 12, dryBoxC: 45, diameterMm: 1.75 },
  },

  // ── Components & controls ──────────────────────────────────────────────────
  {
    id: 'cp-bearing',
    sku: 'CP-BRG-7200',
    name: 'Angular Contact Bearing Kit',
    category: 'component',
    shape: 'cylinder',
    description: 'Matched pair of 7200B angular contact bearings, ABEC-7.',
    footprint: { x: 0.14, y: 0.04, z: 0.14 },
    massKg: 0.2,
    color: '#d0d0d8',
    material: '52100 bearing steel',
    specs: { boreMm: 10, odMm: 30, widthMm: 9, precision: 'ABEC-7', paired: true },
  },
  {
    id: 'cp-leadscrew',
    sku: 'CP-SCR-1605',
    name: 'Ball Screw 1605',
    category: 'component',
    shape: 'cylinder',
    description: 'Ø16 mm × 5 mm lead ground ball screw, C7, 1 m.',
    footprint: { x: 1.0, y: 0.03, z: 0.03 },
    massKg: 1.9,
    color: '#c8c8d0',
    material: 'SUJ2',
    specs: { diameterMm: 16, leadMm: 5, accuracy: 'C7', lengthMm: 1000 },
  },
  {
    id: 'cp-plc',
    sku: 'CP-PLC-IO',
    name: 'Compact PLC I/O Module',
    category: 'component',
    shape: 'box',
    description: '16 DI / 16 DO compact PLC with EtherCAT master.',
    footprint: { x: 0.15, y: 0.11, z: 0.09 },
    massKg: 0.4,
    color: '#2e2e38',
    material: 'Aluminium / FR4',
    specs: { di: 16, do: 16, fieldbus: 'EtherCAT', supplyV: 24 },
  },

  // ── Safety ─────────────────────────────────────────────────────────────────
  {
    id: 'sf-extinguisher',
    sku: 'SF-EXT-6',
    name: 'CO₂ Fire Extinguisher 6 kg',
    category: 'safety',
    shape: 'cylinder',
    description: '6 kg CO₂ extinguisher, inspected, for electrical/fire points.',
    footprint: { x: 0.16, y: 0.62, z: 0.16 },
    massKg: 12,
    color: '#c02020',
    material: 'Steel cylinder',
    specs: { agent: 'CO₂', capacityKg: 6, inspected: true, mount: 'Wall / post' },
  },
  {
    id: 'sf-eyewash',
    sku: 'SF-EYE-STD',
    name: 'Eyewash Station',
    category: 'safety',
    shape: 'cylinder',
    description: 'Plumbed eyewash + face wash station, ANSI Z358.1.',
    footprint: { x: 0.5, y: 1.1, z: 0.4 },
    massKg: 18,
    color: '#2e8a2e',
    material: 'Stainless steel',
    specs: { standard: 'ANSI Z358.1', flowLmin: 11.4, activation: 'Push flag' },
  },
  {
    id: 'sf-ppe',
    sku: 'SF-PPE-CAB',
    name: 'PPE Cabinet',
    category: 'safety',
    shape: 'cabinet',
    description: 'Personal-protective-equipment cabinet: glasses, gloves, helmets.',
    footprint: { x: 1.0, y: 1.8, z: 0.45 },
    massKg: 70,
    color: '#e0a020',
    material: 'Steel',
    specs: { shelves: 4, contents: 'Glasses, gloves, helmets, vests', stocked: true },
  },

  // ── Real 3D component library (STL / GLB) ──────────────────────────────────
  ...LIBRARY_CATALOG_ITEMS,

  // ── Editable parametric mechanical components ─────────────────────────────
  ...PARAMETRIC_CATALOG_ITEMS,
];

const catalogIndex = new Map(CATALOG.map(item => [item.id, item]));

/**
 * Operator-defined machines (built in the workshop) are registered here so the
 * viewport, layout solver, test bench and inventory resolve them exactly like
 * built-in catalogue items.
 */
const extraIndex = new Map<string, CatalogItem>();

/** Add items to the live catalogue. Idempotent per id; built-ins win. */
export function registerCatalogItems(items: CatalogItem[]): void {
  for (const item of items) {
    if (!item || typeof item.id !== 'string' || catalogIndex.has(item.id)) continue;
    extraIndex.set(item.id, item);
  }
}

export function getCatalogItem(id: string): CatalogItem | undefined {
  return catalogIndex.get(id) ?? extraIndex.get(id);
}

export function listCatalog(category?: CatalogItem['category']): CatalogItem[] {
  const all = extraIndex.size > 0 ? [...CATALOG, ...extraIndex.values()] : CATALOG.slice();
  if (!category) return all;
  return all.filter(item => item.category === category);
}

/** Total live catalogue size (built-ins + operator-defined). */
export function catalogSize(): number {
  return CATALOG.length + extraIndex.size;
}

export function catalogCategories(): CatalogItem['category'][] {
  const order: CatalogItem['category'][] = ['machine', 'tool', 'material', 'component', 'safety'];
  return order.filter(cat => CATALOG.some(item => item.category === cat));
}

/** Machines are the only items that can be test-run. */
export function isMachine(item: CatalogItem | undefined): boolean {
  return Boolean(item && item.category === 'machine' && item.machine);
}
