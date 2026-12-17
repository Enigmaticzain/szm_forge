/**
 * MechanicalView — real engineering workbench for SZM Forge.
 *
 * Schema-driven UI backed by /api/mechanical/* (ai_service), which combines:
 *   - sectionproperties (MIT) — FEM beam cross-section analysis + outline viz
 *   - fluids/ChEDL (MIT) — pipe friction, valve sizing, motor curves
 *   - CoolProp 8 (MIT) — reference fluid properties (NPSH, phase, ρ/μ/k/cp)
 *   - urdfpy + pybullet (Apache-2.0) — robot URDF parsing & drop simulation
 *   - standard formulae (Shigley / ASME VIII / ISO 898 / DIN 6885 / HI)
 *     cross-linked to SZM KB entities.
 *
 * Extras: material library picker, cross-calculator result chaining,
 * cross-section canvas, JSON export, engine status strip.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

// ---------------------------------------------------------------------------
// Types (mirror of the backend registry schema)
// ---------------------------------------------------------------------------

interface InputSpec {
  key: string;
  label: string;
  unit: string;
  type: 'number' | 'select';
  default?: number | string | null;
  min?: number;
  max?: number;
  step?: number;
  options?: { value: string | number; label: string }[];
  dynamic?: string; // 'coolprop_fluids'
}

interface CalculatorMeta {
  id: string;
  name: string;
  category: string;
  description: string;
  formula?: string;
  source?: string;
  kb_reference?: string;
  material_aware?: boolean;
  kind?: 'robot';
  inputs: InputSpec[];
}

interface SolveOutput {
  label: string;
  value: number | string | null;
  unit: string;
  note?: string;
}

interface SectionRing {
  hole: boolean;
  points: [number, number][];
}

interface SolveResult {
  status: string;
  calculator: string;
  name: string;
  inputs: Record<string, unknown>;
  outputs: SolveOutput[];
  notes: string[];
  formula?: string;
  kb_reference?: string | null;
  source?: string;
  visualization?: {
    type: string;
    rings: SectionRing[];
    bbox_mm: { min_x: number; max_x: number; min_y: number; min_z?: number; max_y: number };
    triangles?: number;
  } | null;
}

interface Material {
  name: string;
  class: string;
  youngs: number;
  shear: number;
  density: number;
  yield: number | null;
  ultimate: number;
  endurance: number | null;
  cte: number;
  conductivity: number;
  cp: number;
  poissons: number;
}

interface EngineStatus {
  sectionproperties?: string | null;
  fluids?: string | null;
  CoolProp?: boolean;
  urdfpy?: boolean;
  pybullet?: boolean;
  openfoam?: boolean;
  elmer?: boolean;
  su2?: boolean;
}

interface RobotLinkResult {
  name: string;
  mass_kg: number | null;
  com_m: number[] | null;
}

interface RobotJointResult {
  name: string;
  type: string;
  parent: string | null;
  child: string | null;
  limits?: {
    lower_rad?: number;
    upper_rad?: number;
    effort_n?: number;
    velocity_rad_s?: number;
  };
}

interface RobotUrdfResult {
  status: 'success';
  robot: string | null;
  root_link: string | null;
  link_count: number;
  joint_count: number;
  actuated_joints: number;
  total_mass_kg: number;
  links: RobotLinkResult[];
  joints: RobotJointResult[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

function isInputSpec(value: unknown): value is InputSpec {
  if (!isRecord(value)
    || typeof value.key !== 'string'
    || typeof value.label !== 'string'
    || typeof value.unit !== 'string'
    || (value.type !== 'number' && value.type !== 'select')) return false;
  const defaultValue = value.default;
  if (defaultValue !== undefined && defaultValue !== null
    && typeof defaultValue !== 'string' && !isFiniteNumber(defaultValue)) return false;
  if (value.dynamic !== undefined && typeof value.dynamic !== 'string') return false;
  if (value.options !== undefined && (!Array.isArray(value.options) || !value.options.every(option =>
    isRecord(option)
      && (typeof option.value === 'string' || isFiniteNumber(option.value))
      && typeof option.label === 'string'))) return false;
  return ['min', 'max', 'step'].every(key => value[key] === undefined || isFiniteNumber(value[key]));
}

function isCalculatorMeta(value: unknown): value is CalculatorMeta {
  return isRecord(value)
    && typeof value.id === 'string'
    && typeof value.name === 'string'
    && typeof value.category === 'string'
    && typeof value.description === 'string'
    && Array.isArray(value.inputs)
    && value.inputs.every(isInputSpec);
}

function isRobotLinkResult(value: unknown): value is RobotLinkResult {
  return isRecord(value)
    && typeof value.name === 'string'
    && (value.mass_kg === null || isFiniteNumber(value.mass_kg))
    && (value.com_m === null || (Array.isArray(value.com_m) && value.com_m.every(isFiniteNumber)));
}

function isRobotJointResult(value: unknown): value is RobotJointResult {
  if (!isRecord(value) || typeof value.name !== 'string' || typeof value.type !== 'string'
    || !(typeof value.parent === 'string' || value.parent === null)
    || !(typeof value.child === 'string' || value.child === null)) return false;
  const limits = value.limits;
  if (limits === undefined) return true;
  if (!isRecord(limits)) return false;
  return ['lower_rad', 'upper_rad', 'effort_n', 'velocity_rad_s']
    .every(key => limits[key] === undefined || isFiniteNumber(limits[key]));
}

function isRobotUrdfResult(value: unknown): value is RobotUrdfResult {
  return isRecord(value)
    && value.status === 'success'
    && (typeof value.robot === 'string' || value.robot === null)
    && (typeof value.root_link === 'string' || value.root_link === null)
    && isFiniteNumber(value.link_count)
    && isFiniteNumber(value.joint_count)
    && isFiniteNumber(value.actuated_joints)
    && isFiniteNumber(value.total_mass_kg)
    && Array.isArray(value.links) && value.links.every(isRobotLinkResult)
    && Array.isArray(value.joints) && value.joints.every(isRobotJointResult);
}

// Material field → input key convention
const MATERIAL_KEYS: [keyof Material, string][] = [
  ['youngs', 'youngs'],
  ['shear', 'shear_modulus'],
  ['yield', 'yield'],
  ['ultimate', 'ultimate'],
  ['endurance', 'endurance'],
  ['density', 'density'],
  ['cte', 'cte'],
];

// Result chaining: output-label substring → target calculator + input key
const CHAINS: { match: string; to: string; key: string; factor?: number; hint: string }[] = [
  { match: 'I (strong axis', to: 'beam-bending', key: 'inertia', hint: 'I into bending' },
  { match: 'I (strong axis', to: 'buckling-euler', key: 'inertia', hint: 'I into buckling' },
  { match: 'I (weak axis', to: 'buckling-euler', key: 'inertia', hint: 'I-min into buckling' },
  { match: 'Max bending stress', to: 'von-mises', key: 'sx', hint: 'σ into von Mises' },
  { match: 'Torque T', to: 'gear-drive', key: 'torque', hint: 'T into gear' },
  { match: 'Torque T', to: 'shaft-key', key: 'torque', hint: 'T into key' },
  { match: 'Pump shaft power', to: 'shaft-torsion', key: 'power', hint: 'kW into shaft' },
  { match: 'Area', to: 'buckling-euler', key: 'area', factor: 0.01, hint: 'A (mm²→cm²) into buckling' },
  { match: 'Critical (Euler) load', to: 'column-inelastic', key: 'load', hint: 'Pcr as applied load (SF check)' },
  { match: 'Critical load Pcr', to: 'column-inelastic', key: 'load', hint: 'Pcr as applied load (SF check)' },
  { match: 'Bending stress σF (pinion)', to: 'von-mises', key: 'sx', hint: 'σF into von Mises' },
  { match: 'Torque to raise', to: 'servo-inertia', key: 'friction_torque', hint: 'screw torque into servo' },
];

// Working presets per calculator
const PRESETS: Record<string, { label: string; params: Record<string, unknown> }[]> = {
  'beam-section': [
    { label: 'RHS 100×50×4', params: { shape: 'hollow_rect', d: 100, b: 50, t: 4 } },
    { label: 'Solid 200×100', params: { shape: 'rect', d: 200, b: 100 } },
    { label: 'Shaft Ø50', params: { shape: 'circle', d: 50 } },
    { label: 'IPE 200', params: { shape: 'i_section', d: 200, b: 100, t_f: 8.5, t_w: 5.6, r: 12 } },
  ],
  'beam-bending': [
    { label: 'Cantilever tip load', params: { case: 'cant_tip', load: 2000, length: 1.5, youngs: 200, inertia: 835.6, neutral_offset: 40 } },
    { label: 'SS centre load', params: { case: 'ss_center', load: 5000, length: 3, youngs: 210, inertia: 835.6 } },
    { label: 'SS UDL', params: { case: 'ss_udl', load: 2000, length: 4, youngs: 200, inertia: 6666.7 } },
  ],
  'buckling-euler': [
    { label: 'Pin–pin column', params: { youngs: 200, inertia: 500, length: 3, end_factor: '1.0', area: 60, yield: 250 } },
    { label: 'Fixed–free mast', params: { youngs: 70, inertia: 300, length: 2.5, end_factor: '2.0', area: 40, yield: 240 } },
  ],
  'von-mises': [
    { label: 'Shaft + bending', params: { sx: 120, sy: 40, sz: 0, txy: 55, tyz: 0, tzx: 0, yield: 355 } },
    { label: 'Pure shear', params: { sx: 0, sy: 0, sz: 0, txy: 80, tyz: 0, tzx: 0, yield: 250 } },
  ],
  'shaft-torsion': [
    { label: '15 kW @ 1450 rpm', params: { power: 15, rpm: 1450, diameter: 40, length: 1.2, shear_modulus: 79, allowable: 40 } },
    { label: '5.5 kW @ 2900 rpm', params: { power: 5.5, rpm: 2900, diameter: 25, length: 0.6, shear_modulus: 79, allowable: 40 } },
  ],
  'gear-drive': [
    { label: '20:60 reducer', params: { teeth_driver: 20, teeth_driven: 60, module: 3, rpm_driver: 1450, torque: 98.8, efficiency: 98 } },
    { label: '17:51 gearbox', params: { teeth_driver: 17, teeth_driven: 51, module: 2, rpm_driver: 2900, torque: 18.1, efficiency: 97 } },
  ],
  'spring-rate': [
    { label: 'Music wire 0.8', params: { shear_modulus: 79, wire_diameter: 0.8, coil_diameter: 8, active_coils: 10, load: 5 } },
    { label: 'Valve spring', params: { shear_modulus: 79, wire_diameter: 4, coil_diameter: 32, active_coils: 8, load: 200 } },
  ],
  'bearing-life': [
    { label: '6205 @ 1500 rpm', params: { dynamic_capacity: 14.2, load: 1.8, rpm: 1500, type: 'ball' } },
    { label: 'Tapered roller', params: { dynamic_capacity: 62, load: 12, rpm: 750, type: 'roller' } },
  ],
  'bolt-torque': [
    { label: 'M12 8.8 dry', params: { diameter: 12, preload: 15, nut_factor: 0.2, proof: 600 } },
    { label: 'M8 lubricated', params: { diameter: 8, preload: 8, nut_factor: 0.16, proof: 600 } },
  ],
  'pipe-flow': [
    { label: 'DN50 water 10 m³/h', params: { flow: 10, diameter: 52, length: 30, roughness: 0.045, density: 998, viscosity: 0.001 } },
    { label: 'DN80 oil', params: { flow: 25, diameter: 80, length: 60, roughness: 0.05, density: 870, viscosity: 0.05 } },
  ],
  'control-valve': [
    { label: 'Size liquid 12 m³/h', params: { mode: 'size_liquid', flow: 12, delta_p: 1.5, specific_gravity: 1.0 } },
    { label: 'Kv→Cv 16', params: { mode: 'kv_to_cv', value: 16 } },
  ],
  'motor-sizing': [
    { label: '20 m³/h @ 25 m', params: { flow: 20, head: 25, specific_gravity: 1.0, pump_efficiency: 70 } },
    { label: 'Cooling loop', params: { flow: 45, head: 12, specific_gravity: 1.04, pump_efficiency: 78 } },
  ],
  'hydraulic-cylinder': [
    { label: 'Press 63/36 @160 bar', params: { bore: 63, rod: 36, pressure: 160, flow: 25 } },
    { label: 'Clamp 40/20 @80 bar', params: { bore: 40, rod: 20, pressure: 80, flow: 12 } },
  ],
  npsh: [
    { label: 'Water 85 °C pump', params: { fluid: 'Water', temperature: 85, static_head: 1.0, friction_loss: 0.8, npshr: 3.5 } },
    { label: 'Cold water 25 °C', params: { fluid: 'Water', temperature: 25, static_head: 3.0, friction_loss: 0.5, npshr: 2.5 } },
  ],
  'pressure-vessel': [
    { label: 'Air receiver Ø300', params: { shape: 'cylinder', pressure: 16, diameter: 300, allowable: 138, joint_eff: 0.85, corrosion: 1.5 } },
    { label: 'Gas sphere Ø1000', params: { shape: 'sphere', pressure: 20, diameter: 1000, allowable: 150, joint_eff: 1.0, corrosion: 1.0 } },
  ],
  'fatigue-goodman': [
    { label: 'Gear shaft 4140', params: { sigma_a: 180, sigma_m: 60, ultimate: 850, yield: 655, surface: 'machined', diameter: 40, load: 'bending', reliability: '99', kt: 1.8, q: 0.85 } },
    { label: 'Axial rod C45', params: { sigma_a: 90, sigma_m: 30, ultimate: 620, yield: 340, surface: 'machined', diameter: 25, load: 'axial', reliability: '90', kt: 1.5, q: 0.8 } },
  ],
  'metric-thread': [
    { label: 'M12 8.8', params: { size: 'M12', property_class: '8.8', preload_pct: 75, nut_factor: 0.2 } },
    { label: 'M6 A2-70', params: { size: 'M6', property_class: 'A2-70', preload_pct: 70, nut_factor: 0.25 } },
  ],
  'fillet-weld': [
    { label: 'Bracket 2× welds', params: { leg: 6, length: 120, count: 2, load: 25, tau_allow: 115 } },
    { label: 'Lap joint', params: { leg: 5, length: 200, count: 1, load: 40, tau_allow: 100 } },
  ],
  'bend-allowance': [
    { label: '2 mm box 90°', params: { thickness: 2, inner_radius: 2, angle: 90, k_factor: 0.44, flange1: 60, flange2: 60 } },
    { label: '3 mm 45° K=0.33', params: { thickness: 3, inner_radius: 3, angle: 45, k_factor: 0.33, flange1: 40, flange2: 40 } },
  ],
  'shaft-key': [
    { label: 'Ø30 drive 100 Nm', params: { shaft_diameter: 30, torque: 100, key_length: 50, tau_allow: 80, bearing_allow: 180 } },
    { label: 'Ø45 gearbox', params: { shaft_diameter: 45, torque: 320, key_length: 70, tau_allow: 80, bearing_allow: 160 } },
  ],
  flywheel: [
    { label: 'Steel rim 20 kg', params: { shape: 'rim', mass: 20, radius: 200, rpm: 3000, allowable: 160, density: 7850 } },
    { label: 'Al disc 5 kg', params: { shape: 'disc', mass: 5, radius: 120, rpm: 8000, allowable: 120, density: 2700 } },
  ],
  'shaft-critical': [
    { label: 'Fan shaft 1450 rpm', params: { diameter: 30, length: 1.0, disc_mass: 15, youngs: 210, operating_rpm: 1450 } },
    { label: 'Grinder 8000 rpm', params: { diameter: 20, length: 0.4, disc_mass: 2, youngs: 210, operating_rpm: 8000 } },
  ],
  'lmtd-exchanger': [
    { label: 'Cooler 90→60/20→45', params: { th_in: 90, th_out: 60, tc_in: 20, tc_out: 45, arrangement: 'counter', u_value: 800, area: 4 } },
    { label: 'Parallel check', params: { th_in: 90, th_out: 70, tc_in: 25, tc_out: 55, arrangement: 'parallel', u_value: 600, area: 2 } },
  ],
  'heat-sink': [
    { label: '50 W natural', params: { power: 50, ambient: 40, tj_max: 105, rjc: 0.5, rcs: 0.3, regime: 'natural', fin_eff: 0.85 } },
    { label: '150 W forced', params: { power: 150, ambient: 45, tj_max: 110, rjc: 0.3, rcs: 0.2, regime: 'forced', fin_eff: 0.9 } },
  ],
  'thermal-expansion': [
    { label: 'Steel rail 10 m', params: { cte: 12, length: 10000, delta_t: 60, youngs: 210, yield: 355, constraint: 'constrained' } },
    { label: 'Al plate free', params: { cte: 23.4, length: 500, delta_t: 100, youngs: 69, yield: 276, constraint: 'free' } },
  ],
  'fluid-properties': [
    { label: 'Water 25 °C', params: { fluid: 'Water', temperature: 25, pressure: 1.013 } },
    { label: 'R410A suction', params: { fluid: 'R410A', temperature: 7, pressure: 8 } },
    { label: 'Steam 300 °C (superheated)', params: { fluid: 'Water', temperature: 300, pressure: 16 } },
  ],
  'tolerance-fit': [
    { label: '⌀30 H7/g6 bearing seat', params: { nominal: 30, hole_grade: 'H7', shaft_class: 'g6' } },
    { label: '⌀40 H7/k6 locational', params: { nominal: 40, hole_grade: 'H7', shaft_class: 'k6' } },
    { label: '⌀25 H7/p6 press fit', params: { nominal: 25, hole_grade: 'H7', shaft_class: 'p6' } },
  ],
  'interference-fit': [
    { label: 'Bearing 6204 on ⌀20 shaft', params: { diameter: 20, interference: 0.015, fit_length: 14, hub_od: 47, yield: 340 } },
    { label: 'Gear on ⌀40 shaft', params: { diameter: 40, interference: 0.040, fit_length: 50, hub_od: 90, yield: 355 } },
  ],
  'gear-rating': [
    { label: 'm2 z17/51 reducer', params: { module: 2, teeth_pinion: 17, teeth_gear: 51, face_width: 20, rpm_pinion: 1450, power: 3, quality: 'cut' } },
    { label: 'm3 z20/z60 heavy', params: { module: 3, teeth_pinion: 20, teeth_gear: 60, face_width: 30, rpm_pinion: 960, power: 7.5, quality: 'hobbed' } },
  ],
  'screw-drive': [
    { label: 'Ball screw ⌀20×10, 800 mm', params: { screw_type: 'ball', thrust: 2, lead: 10, pitch_diameter: 20, length: 800, rpm: 600, end_support: 'fixed_supported' } },
    { label: 'Tr16×4 vertical axis', params: { screw_type: 'trapezoidal', thrust: 3, lead: 4, pitch_diameter: 16, length: 1000, rpm: 300, end_support: 'fixed_supported', friction: 15 } },
  ],
  'chain-drive': [
    { label: 'Conveyor 4 kW 1450 rpm', params: { power: 4, rpm_driver: 1450, teeth_driver: 19, teeth_driven: 57, center_distance: 500 } },
    { label: 'Light 0.75 kW timing-ish', params: { power: 0.75, rpm_driver: 1400, teeth_driver: 17, teeth_driven: 34, center_distance: 250 } },
  ],
  'linear-guide': [
    { label: 'HSR20 block, 40 kg axis', params: { dynamic_rating: 22, static_rating: 35, equivalent_load: 2.5, stroke: 300, cycles_per_hour: 600 } },
    { label: 'Heavy roller guide', params: { dynamic_rating: 100, static_rating: 200, equivalent_load: 20, rolling_element: 'roller', stroke: 500, cycles_per_hour: 300 } },
  ],
  'servo-inertia': [
    { label: 'Ball screw axis 40 kg', params: { motor_inertia: 0.3, load_inertia: 8, gear_ratio: 3, moving_mass: 40, screw_lead: 10, stroke: 200, rated_torque: 1.27 } },
    { label: 'Direct-drive rotary', params: { motor_inertia: 0.9, load_inertia: 120, gear_ratio: 1, stroke: 0, screw_lead: 0, target_rpm: 1500, rated_torque: 2.4 } },
  ],
  'column-inelastic': [
    { label: 'S235 column 3 m pinned', params: { youngs: 210, yield: 235, area: 20, gyration: 25, length: 3, end_factor: '1.0', load: 120 } },
    { label: 'Short stub (Johnson)', params: { youngs: 210, yield: 355, area: 50, gyration: 40, length: 0.8, end_factor: '0.5', load: 800 } },
  ],
  'bend-force': [
    { label: 'Mild steel 2 mm × 1 m', params: { ultimate: 400, thickness: 2, bend_length: 1000 } },
    { label: 'Stainless 3 mm × 2 m', params: { ultimate: 700, thickness: 3, bend_length: 2000 } },
  ],
  'punch-shear': [
    { label: '⌀20 hole in 3 mm plate', params: { ultimate: 400, thickness: 3, cut_perimeter: 63, punch_diameter: 20 } },
    { label: '100 mm profile cut 5 mm', params: { ultimate: 500, thickness: 5, cut_perimeter: 400, punch_diameter: 25 } },
  ],
};

const SAMPLE_URDF = `<?xml version="1.0"?>
<robot name="pick_arm">
  <link name="base_link">
    <inertial><origin xyz="0 0 0.1"/><mass value="3.2"/>
      <inertia ixx="0.02" ixy="0" ixz="0" iyy="0.02" iyz="0" izz="0.03"/></inertial>
  </link>
  <link name="shoulder">
    <inertial><origin xyz="0 0 0.2"/><mass value="1.4"/>
      <inertia ixx="0.05" ixy="0" ixz="0" iyy="0.05" iyz="0" izz="0.004"/></inertial>
  </link>
  <link name="forearm">
    <inertial><origin xyz="0 0 0.25"/><mass value="0.9"/>
      <inertia ixx="0.06" ixy="0" ixz="0" iyy="0.06" iyz="0" izz="0.002"/></inertial>
  </link>
  <joint name="j1" type="revolute">
    <parent link="base_link"/><child link="shoulder"/><axis xyz="0 0 1"/>
    <limit lower="-2.9" upper="2.9" effort="120" velocity="3.5"/>
  </joint>
  <joint name="j2" type="revolute">
    <parent link="shoulder"/><child link="forearm"/><axis xyz="0 1 0"/>
    <limit lower="-2.0" upper="2.4" effort="80" velocity="4.0"/>
  </joint>
</robot>`;

const panel = 'rounded-lg border border-white/10 bg-black/40 p-3';
const lbl = 'mb-1 block text-[9px] font-bold uppercase tracking-wider text-slate-400';
const field =
  'w-full rounded border border-white/10 bg-slate-950/80 px-2.5 py-1.5 text-[12px] text-slate-100 outline-none focus:border-amber-400/60';
const btn =
  'rounded bg-amber-500/25 px-3 py-1.5 text-[11px] font-semibold text-amber-100 hover:bg-amber-500/40 disabled:opacity-40';

type Params = Record<string, string>;

// ---------------------------------------------------------------------------
// Cross-section canvas
// ---------------------------------------------------------------------------

function SectionCanvas({ viz }: { viz: NonNullable<SolveResult['visualization']> }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const { rings, bbox_mm } = viz;
  const w = bbox_mm.max_x - bbox_mm.min_x || 1;
  const h = bbox_mm.max_y - bbox_mm.min_y || 1;

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const dpr = window.devicePixelRatio || 1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    canvas.width = W * dpr; canvas.height = H * dpr;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, W, H);
    const scale = Math.min((W - 40) / w, (H - 40) / h);
    const cx = W / 2 - ((bbox_mm.min_x + bbox_mm.max_x) / 2) * scale;
    const cy = H / 2 + ((bbox_mm.min_y + bbox_mm.max_y) / 2) * scale;
    const toPx = ([x, y]: [number, number]) => [cx + x * scale, cy - y * scale] as const;

    // grid
    ctx.strokeStyle = 'rgba(148,163,184,0.08)';
    ctx.lineWidth = 1;
    const step = Math.pow(10, Math.floor(Math.log10(Math.max(w, h) / 4))) * (Math.max(w, h) / 4 / Math.pow(10, Math.floor(Math.log10(Math.max(w, h) / 4))) > 2 ? 5 : 1);
    for (let gx = 0; gx <= Math.max(w, h) + step; gx += step) {
      const [px] = toPx([gx, 0]);
      ctx.beginPath(); ctx.moveTo(px, 0); ctx.lineTo(px, H); ctx.stroke();
    }
    // section: evenodd fill handles holes
    const path = new Path2D();
    for (const ring of rings) {
      ring.points.forEach(([x, y], i) => {
        const [px, py] = toPx([x, y]);
        if (i === 0) path.moveTo(px, py); else path.lineTo(px, py);
      });
      path.closePath();
    }
    ctx.fillStyle = 'rgba(251,191,36,0.28)';
    ctx.fill(path, 'evenodd');
    ctx.strokeStyle = '#fbbf24';
    ctx.lineWidth = 1.6;
    ctx.stroke(path);

    // centroid cross
    ctx.strokeStyle = 'rgba(251,191,36,0.5)';
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    ctx.moveTo(W / 2 - 14, H / 2); ctx.lineTo(W / 2 + 14, H / 2);
    ctx.moveTo(W / 2, H / 2 - 14); ctx.lineTo(W / 2, H / 2 + 14);
    ctx.stroke();
    ctx.setLineDash([]);
    // dims
    ctx.fillStyle = 'rgba(203,213,225,0.75)';
    ctx.font = '10px ui-monospace, monospace';
    ctx.fillText(`${w.toFixed(1)} mm`, W / 2 - 20, H - 8);
    ctx.save();
    ctx.translate(12, H / 2 + 20); ctx.rotate(-Math.PI / 2);
    ctx.fillText(`${h.toFixed(1)} mm`, 0, 0);
    ctx.restore();
  }, [rings, w, h, bbox_mm]);

  return <canvas ref={ref} className="h-56 w-full rounded border border-white/5 bg-slate-950/70" />;
}

// ---------------------------------------------------------------------------
// Trajectory canvas (robot drop test)
// ---------------------------------------------------------------------------

function TrajectoryCanvas({ traj }: { traj: number[][] }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || !traj.length) return;
    const dpr = window.devicePixelRatio || 1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    canvas.width = W * dpr; canvas.height = H * dpr;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, W, H);
    const zs = traj.map((p) => p[2]);
    const zMin = Math.min(...zs), zMax = Math.max(...zs);
    const span = zMax - zMin || 1;
    const pad = 24;
    const xs = traj.map((p) => p[0]);
    const xMin = Math.min(...xs), xMax = Math.max(...xs);
    const xSpan = xMax - xMin || 1;
    // axes
    ctx.strokeStyle = 'rgba(148,163,184,0.25)';
    ctx.beginPath();
    ctx.moveTo(pad, H - pad); ctx.lineTo(W - 8, H - pad);
    ctx.moveTo(pad, 8); ctx.lineTo(pad, H - pad);
    ctx.stroke();
    // z(t)
    ctx.strokeStyle = '#fbbf24';
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    traj.forEach((p, i) => {
      const px = pad + ((p[0] - xMin) / xSpan) * (W - pad - 12);
      const py = H - pad - ((p[2] - zMin) / span) * (H - pad - 16);
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    });
    ctx.stroke();
    // x(t) faint
    const ys = traj.map((p) => p[1]);
    const yMin = Math.min(...ys), yMax = Math.max(...ys);
    const ySpan = yMax - yMin || 1;
    ctx.strokeStyle = 'rgba(103,232,249,0.5)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    traj.forEach((p, i) => {
      const px = pad + ((p[0] - xMin) / xSpan) * (W - pad - 12);
      const py = H - pad - ((p[1] - yMin) / ySpan) * (H - pad - 16);
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    });
    ctx.stroke();
    ctx.fillStyle = 'rgba(203,213,225,0.7)';
    ctx.font = '9px ui-monospace, monospace';
    ctx.fillText('z(t) height', pad + 4, 14);
    ctx.fillText(`z: ${zMin.toFixed(2)} → ${zMax.toFixed(2)} m`, W - 150, 14);
  }, [traj]);
  return <canvas ref={ref} className="h-40 w-full rounded border border-white/5 bg-slate-950/70" />;
}

// ---------------------------------------------------------------------------
// Robot tools panel
// ---------------------------------------------------------------------------

function RobotPanel() {
  const [models, setModels] = useState<string[]>([]);
  const [model, setModel] = useState('r2d2.urdf');
  const [steps, setSteps] = useState(480);
  const [dropHeight, setDropHeight] = useState(0.5);
  const [sim, setSim] = useState<{ trajectory: number[][]; final_position: number[]; steps: number } | null>(null);
  const [simBusy, setSimBusy] = useState(false);
  const [simErr, setSimErr] = useState<string | null>(null);
  const [urdfText, setUrdfText] = useState(SAMPLE_URDF);
  const [parsed, setParsed] = useState<RobotUrdfResult | null>(null);
  const [parseErr, setParseErr] = useState<string | null>(null);
  const [parseBusy, setParseBusy] = useState(false);

  useEffect(() => {
    fetch('/api/mechanical/robot/models')
      .then((r) => r.json())
      .then((d) => setModels(d.models || []))
      .catch(() => setModels([]));
  }, []);

  const runSim = async () => {
    setSimBusy(true); setSimErr(null);
    try {
      const res = await fetch('/api/mechanical/robot/simulate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model, steps, drop_height: dropHeight }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`);
      setSim(data);
    } catch (e) {
      setSimErr(e instanceof Error ? e.message : 'Simulation failed');
      setSim(null);
    } finally { setSimBusy(false); }
  };

  const runParse = async () => {
    setParseBusy(true); setParseErr(null);
    try {
      const res = await fetch('/api/mechanical/robot/urdf', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content: urdfText }),
      });
      const data: unknown = await res.json();
      if (!res.ok) {
        const detail = isRecord(data) && typeof data.detail === 'string' ? data.detail : `HTTP ${res.status}`;
        throw new Error(detail);
      }
      if (!isRobotUrdfResult(data)) throw new Error('URDF service returned an invalid response.');
      setParsed(data);
    } catch (e) {
      setParseErr(e instanceof Error ? e.message : 'Parse failed');
      setParsed(null);
    } finally { setParseBusy(false); }
  };

  const links = parsed?.links ?? [];
  const joints = parsed?.joints ?? [];

  return (
    <div className="grid gap-4 xl:grid-cols-2">
      {/* URDF inspector */}
      <div className={panel}>
        <div className="mb-2 flex items-center justify-between">
          <div className="text-[10px] font-bold uppercase tracking-widest text-slate-400">URDF inspector</div>
          <div className="flex gap-1.5">
            <button onClick={() => setUrdfText(SAMPLE_URDF)} className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[9.5px] text-slate-300 hover:text-amber-200">
              sample
            </button>
            <button onClick={runParse} disabled={parseBusy} className={btn}>{parseBusy ? 'Parsing…' : 'Parse URDF'}</button>
          </div>
        </div>
        <textarea
          value={urdfText}
          onChange={(e) => setUrdfText(e.target.value)}
          spellCheck={false}
          className={`${field} h-44 resize-y font-mono text-[10px] leading-relaxed`}
        />
        {parseErr && <div className="mt-2 rounded border border-rose-400/30 bg-rose-500/10 px-2.5 py-1.5 text-[11px] text-rose-200">{parseErr}</div>}
        {parsed && (
          <div className="mt-2 space-y-2">
            <div className="flex flex-wrap gap-1.5 text-[10px]">
              <span className="rounded bg-cyan-500/15 px-2 py-0.5 text-cyan-200">{String(parsed.robot)}</span>
              <span className="rounded bg-white/5 px-2 py-0.5 text-slate-300">{parsed.link_count} links</span>
              <span className="rounded bg-white/5 px-2 py-0.5 text-slate-300">{parsed.joint_count} joints</span>
              <span className="rounded bg-amber-500/15 px-2 py-0.5 text-amber-200">{parsed.actuated_joints} actuated</span>
              <span className="rounded bg-white/5 px-2 py-0.5 text-slate-300">Σm {parsed.total_mass_kg} kg</span>
            </div>
            <div className="max-h-40 overflow-y-auto rounded border border-white/5">
              <table className="w-full text-left text-[10px]">
                <thead className="sticky top-0 bg-slate-950 text-slate-500">
                  <tr><th className="px-2 py-1">joint</th><th className="px-2 py-1">type</th><th className="px-2 py-1">parent → child</th><th className="px-2 py-1">limits</th></tr>
                </thead>
                <tbody>
                  {joints.map((j) => (
                    <tr key={j.name} className="border-t border-white/5 text-slate-300">
                      <td className="px-2 py-1 font-mono text-amber-200">{j.name}</td>
                      <td className="px-2 py-1">{j.type}</td>
                      <td className="px-2 py-1 text-slate-400">{j.parent} → {j.child}</td>
                      <td className="px-2 py-1 font-mono text-slate-500">
                        {j.limits ? `${j.limits.lower_rad}…${j.limits.upper_rad} rad · ${j.limits.effort_n} N · ${j.limits.velocity_rad_s} rad/s` : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex flex-wrap gap-1">
              {links.map((l) => (
                <span key={l.name} className="rounded border border-white/10 px-1.5 py-0.5 text-[9.5px] text-slate-400">
                  {l.name}{l.mass_kg ? ` · ${l.mass_kg} kg` : ''}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Drop test */}
      <div className={panel}>
        <div className="mb-2 text-[10px] font-bold uppercase tracking-widest text-slate-400">Physics drop test (pybullet)</div>
        <div className="grid grid-cols-3 gap-2.5">
          <div className="col-span-3 sm:col-span-1">
            <label className={lbl}>Model</label>
            <select className={field} value={model} onChange={(e) => setModel(e.target.value)}>
              {(models.includes(model) || !models.length ? [model, ...models.filter((m) => m !== model)] : models).map((m) => (
                <option key={m} value={m} className="bg-slate-950">{m}</option>
              ))}
            </select>
          </div>
          <div>
            <label className={lbl}>Steps (240 Hz)</label>
            <input type="number" className={field} value={steps} min={24} max={4800} step={24}
              onChange={(e) => setSteps(Number(e.target.value))} />
          </div>
          <div>
            <label className={lbl}>Drop height (m)</label>
            <input type="number" className={field} value={dropHeight} min={0} max={20} step={0.1}
              onChange={(e) => setDropHeight(Number(e.target.value))} />
          </div>
        </div>
        <button onClick={runSim} disabled={simBusy} className={`${btn} mt-3 w-full`}>
          {simBusy ? 'Simulating…' : '▶ RUN DROP TEST'}
        </button>
        {simErr && <div className="mt-2 rounded border border-rose-400/30 bg-rose-500/10 px-2.5 py-1.5 text-[11px] text-rose-200">{simErr}</div>}
        {sim && (
          <div className="mt-3 space-y-2">
            <div className="flex flex-wrap gap-1.5 text-[10px]">
              <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-200">{sim.steps} steps · {(sim.steps / 240).toFixed(2)} s</span>
              <span className="rounded bg-white/5 px-2 py-0.5 text-slate-300 font-mono">
                x {sim.final_position[0]?.toFixed(3)} · y {sim.final_position[1]?.toFixed(3)} · z {sim.final_position[2]?.toFixed(3)} m
              </span>
            </div>
            <TrajectoryCanvas traj={sim.trajectory} />
          </div>
        )}
        {!sim && !simErr && (
          <div className="mt-3 flex h-32 items-center justify-center text-[11px] text-slate-600">
            Pick a pybullet model and run a gravity drop test
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main view
// ---------------------------------------------------------------------------

export default function MechanicalView() {
  const [calculators, setCalculators] = useState<CalculatorMeta[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [params, setParams] = useState<Params>({});
  const [result, setResult] = useState<SolveResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [material, setMaterial] = useState('');
  const [fluids, setFluids] = useState<string[]>([]);
  const [engines, setEngines] = useState<EngineStatus | null>(null);
  const pendingFill = useRef<{ id: string; fill: Record<string, string> } | null>(null);

  const active = calculators.find((c) => c.id === activeId) || null;

  useEffect(() => {
    (async () => {
      try {
        const res = await fetch('/api/mechanical/calculators');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data: unknown = await res.json();
        if (!isRecord(data) || !isRecord(data.categories)) {
          throw new Error('Calculator service returned an invalid registry.');
        }
        const all = Object.values(data.categories).flat().filter(isCalculatorMeta);
        setCalculators(all);
        setCategories(Object.keys(data.categories));
        if (all.length) setActiveId(all[0].id);
      } catch (e) {
        setLoadError(e instanceof Error ? e.message : 'Failed to load calculator registry');
      }
    })();
    fetch('/api/mechanical/materials').then((r) => r.json())
      .then((d) => setMaterials(d.materials || [])).catch(() => {});
    fetch('/api/mechanical/fluids').then((r) => r.json())
      .then((d) => setFluids(d.fluids || [])).catch(() => {});
    fetch('/api/mechanical/engines').then((r) => r.json())
      .then(setEngines).catch(() => {});
  }, []);

  // Reset params when switching calculator (merging any pending chain fill)
  useEffect(() => {
    if (!activeId) return;
    const calc = calculators.find((c) => c.id === activeId);
    if (!calc) return;
    const next: Params = {};
    for (const spec of calc.inputs) {
      next[spec.key] = spec.default !== null && spec.default !== undefined ? String(spec.default) : '';
    }
    if (pendingFill.current && pendingFill.current.id === activeId) {
      Object.assign(next, pendingFill.current.fill);
      pendingFill.current = null;
    }
    setParams(next);
    setResult(null);
    setError(null);
    setMaterial('');
  }, [activeId, calculators]);

  const solve = useCallback(async () => {
    if (!active) return;
    setBusy(true);
    setError(null);
    try {
      const numeric: Record<string, unknown> = {};
      for (const spec of active.inputs) {
        const raw = params[spec.key];
        if (raw === '' || raw === undefined) continue;
        numeric[spec.key] = spec.type === 'select' ? raw : Number(raw);
      }
      const res = await fetch('/api/mechanical/solve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: active.id, params: numeric }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`);
      setResult(data as SolveResult);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Solve failed');
      setResult(null);
    } finally {
      setBusy(false);
    }
  }, [active, params]);

  const applyPreset = (p: Record<string, unknown>) => {
    const next: Params = {};
    for (const spec of active?.inputs || []) {
      const v = p[spec.key];
      next[spec.key] = v !== undefined && v !== null ? String(v) : '';
    }
    setParams(next);
  };

  const applyMaterial = (name: string) => {
    setMaterial(name);
    const mat = materials.find((m) => m.name === name);
    if (!mat || !active) return;
    const next = { ...params };
    for (const [mkey, inputKey] of MATERIAL_KEYS) {
      const v = mat[mkey];
      if (v !== null && inputKey in next) next[inputKey] = String(v);
    }
    setParams(next);
  };

  const chainTo = (to: string, key: string, value: number, factor?: number) => {
    if (!calculators.some((c) => c.id === to)) return;
    pendingFill.current = { id: to, fill: { [key]: String(factor ? value * factor : value) } };
    setActiveId(to);
  };

  const chainsFor = useMemo(() => {
    if (!result) return new Map<number, typeof CHAINS>();
    const map = new Map<number, typeof CHAINS>();
    result.outputs.forEach((o, i) => {
      const numeric = typeof o.value === 'number' ? o.value : parseFloat(String(o.value));
      if (Number.isNaN(numeric)) return;
      const matches = CHAINS.filter((c) => o.label.includes(c.match));
      if (matches.length) map.set(i, matches);
    });
    return map;
  }, [result]);

  const exportJson = () => {
    if (!result) return;
    const blob = new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${result.calculator}-result.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const isRobot = active?.kind === 'robot';

  return (
    <div className="flex h-full w-full overflow-hidden bg-slate-950 text-slate-100">
      {/* Sidebar — calculator registry */}
      <div className="flex w-60 shrink-0 flex-col border-r border-white/10 bg-slate-900/60">
        <div className="border-b border-white/10 px-3 py-2.5">
          <div className="text-[11px] font-bold tracking-widest text-amber-300">⚙ MECHANICAL</div>
          <div className="mt-0.5 text-[9px] leading-relaxed text-slate-500">
            sectionproperties · fluids · CoolProp · pybullet<br />Shigley · ASME · ISO · DIN
          </div>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          {loadError && <div className="p-2 text-[11px] text-rose-300">{loadError}</div>}
          {categories.map((cat) => (
            <div key={cat} className="mb-3">
              <div className="mb-1 px-1 text-[9px] font-bold uppercase tracking-widest text-slate-500">{cat}</div>
              {calculators
                .filter((c) => c.category === cat)
                .map((c) => (
                  <button
                    key={c.id}
                    onClick={() => setActiveId(c.id)}
                    className={`mb-0.5 block w-full rounded px-2 py-1.5 text-left text-[11px] transition ${
                      c.id === activeId
                        ? 'bg-amber-500/20 text-amber-200'
                        : 'text-slate-300 hover:bg-white/5'
                    }`}
                  >
                    {c.name}
                  </button>
                ))}
            </div>
          ))}
          {!loadError && !calculators.length && (
            <div className="p-2 text-[11px] text-slate-500">Loading registry…</div>
          )}
        </div>
        {/* engine status strip */}
        {engines && (
          <div className="border-t border-white/10 px-3 py-2">
            <div className="mb-1 text-[8.5px] font-bold uppercase tracking-widest text-slate-600">Engines</div>
            <div className="flex flex-wrap gap-1 text-[8.5px]">
              {([
                ['secprop', engines.sectionproperties ? 'on' : 'off'],
                ['fluids', engines.fluids ? 'on' : 'off'],
                ['CoolProp', engines.CoolProp ? 'on' : 'off'],
                ['urdfpy', engines.urdfpy ? 'on' : 'off'],
                ['pybullet', engines.pybullet ? 'on' : 'off'],
                ['OpenFOAM', engines.openfoam ? 'on' : 'off'],
              ] as [string, string][]).map(([name, state]) => (
                <span key={name} className={`rounded px-1.5 py-0.5 ${state === 'on' ? 'bg-emerald-500/15 text-emerald-300' : 'bg-white/5 text-slate-600'}`}>
                  {name}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Main panel */}
      <div className="flex-1 overflow-y-auto p-4">
        {active && (
          <>
            <div className="mb-3 flex items-start justify-between gap-3">
              <div>
                <h2 className="text-[15px] font-bold text-slate-100">{active.name}</h2>
                <p className="mt-0.5 max-w-xl text-[11px] leading-relaxed text-slate-400">{active.description}</p>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                {active.kb_reference && (
                  <span className="rounded border border-cyan-400/30 bg-cyan-500/10 px-2 py-1 text-[9px] font-bold text-cyan-300">
                    KB · {active.kb_reference}
                  </span>
                )}
                {result && (
                  <button onClick={exportJson} className="rounded border border-white/10 bg-white/5 px-2 py-1 text-[9.5px] text-slate-300 hover:text-amber-200">
                    ⤓ JSON
                  </button>
                )}
              </div>
            </div>

            {isRobot ? (
              <RobotPanel />
            ) : (
              <>
                {/* Presets + material picker */}
                <div className="mb-3 flex flex-wrap items-center gap-1.5">
                  {PRESETS[active.id]?.map((p) => (
                    <button
                      key={p.label}
                      onClick={() => applyPreset(p.params)}
                      className="rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-[10px] text-slate-300 hover:border-amber-400/40 hover:text-amber-200"
                    >
                      {p.label}
                    </button>
                  ))}
                  {active.material_aware && materials.length > 0 && (
                    <span className="ml-auto flex items-center gap-1.5">
                      <span className="text-[9px] font-bold uppercase tracking-wider text-slate-500">Material</span>
                      <select
                        className={`${field} !w-56 !py-1`}
                        value={material}
                        onChange={(e) => applyMaterial(e.target.value)}
                      >
                        <option value="" className="bg-slate-950">— pick to fill E / G / σy / ρ —</option>
                        {materials.map((m) => (
                          <option key={m.name} value={m.name} className="bg-slate-950">{m.name}</option>
                        ))}
                      </select>
                    </span>
                  )}
                </div>

                <div className="grid gap-4 lg:grid-cols-2">
                  {/* Inputs */}
                  <div className={panel}>
                    <div className="mb-2 text-[10px] font-bold uppercase tracking-widest text-slate-400">Inputs</div>
                    <div className="grid grid-cols-2 gap-2.5">
                      {active.inputs.map((spec) => (
                        <div key={spec.key} className={spec.type === 'select' ? 'col-span-2' : ''}>
                          <label className={lbl}>
                            {spec.label}
                            {spec.unit && <span className="ml-1 text-slate-600">({spec.unit})</span>}
                          </label>
                          {spec.type === 'select' ? (
                            <select className={field} value={params[spec.key] ?? ''}
                              onChange={(e) => setParams({ ...params, [spec.key]: e.target.value })}>
                              {spec.dynamic === 'coolprop_fluids'
                                ? (fluids.length ? fluids : (spec.options || []).map((o) => o.value)).map((f) => (
                                    <option key={f} value={f} className="bg-slate-950">{f}</option>
                                  ))
                                : (spec.options || []).map((o) => (
                                    <option key={o.value} value={o.value} className="bg-slate-950">{o.label}</option>
                                  ))}
                            </select>
                          ) : (
                            <input
                              type="number"
                              className={field}
                              value={params[spec.key] ?? ''}
                              min={spec.min}
                              max={spec.max}
                              step={spec.step ?? 'any'}
                              onChange={(e) => setParams({ ...params, [spec.key]: e.target.value })}
                              onKeyDown={(e) => e.key === 'Enter' && solve()}
                            />
                          )}
                        </div>
                      ))}
                    </div>
                    <button onClick={solve} disabled={busy} className={`${btn} mt-3 w-full`}>
                      {busy ? 'Solving…' : '▶ SOLVE'}
                    </button>
                    {active.formula && (
                      <div className="mt-3 rounded border border-white/5 bg-slate-950/60 px-2.5 py-2 font-mono text-[10px] leading-relaxed text-slate-400">
                        {active.formula}
                      </div>
                    )}
                  </div>

                  {/* Results */}
                  <div className={panel}>
                    <div className="mb-2 text-[10px] font-bold uppercase tracking-widest text-slate-400">Results</div>
                    {error && (
                      <div className="mb-2 rounded border border-rose-400/30 bg-rose-500/10 px-2.5 py-2 text-[11px] text-rose-200">
                        {error}
                      </div>
                    )}
                    {result ? (
                      <>
                        {result.visualization && result.visualization.type === 'section' && (
                          <div className="mb-2.5">
                            <SectionCanvas viz={result.visualization} />
                            <div className="mt-1 text-center text-[9px] text-slate-500">
                              cross-section · {result.visualization.rings.length} outline ring(s)
                              {result.visualization.triangles ? ` · ${result.visualization.triangles} FEM triangles` : ''}
                            </div>
                          </div>
                        )}
                        <div className="space-y-1.5">
                          {result.outputs.map((o, i) => {
                            const chains = chainsFor.get(i);
                            return (
                              <div key={i} className="flex items-baseline justify-between gap-2 rounded border border-white/5 bg-slate-950/60 px-2.5 py-1.5">
                                <div className="min-w-0">
                                  <div className="truncate text-[11px] text-slate-300">{o.label}</div>
                                  {o.note && <div className="text-[9px] italic text-slate-500">{o.note}</div>}
                                  {chains && (
                                    <div className="mt-1 flex flex-wrap gap-1">
                                      {chains.map((c, ci) => (
                                        <button
                                          key={ci}
                                          onClick={() => {
                                            const v = typeof o.value === 'number' ? o.value : parseFloat(String(o.value));
                                            chainTo(c.to, c.key, v, c.factor);
                                          }}
                                          className="rounded-full border border-cyan-400/25 bg-cyan-500/10 px-1.5 py-0.5 text-[8.5px] text-cyan-300 hover:bg-cyan-500/25"
                                          title={`Send to ${c.to}.${c.key}`}
                                        >
                                          → {c.hint}
                                        </button>
                                      ))}
                                    </div>
                                  )}
                                </div>
                                <div className="shrink-0 text-right">
                                  <span className="font-mono text-[13px] font-semibold text-amber-200">
                                    {o.value === null ? '—' : o.value}
                                  </span>
                                  <span className="ml-1 text-[9px] text-slate-500">{o.unit}</span>
                                </div>
                              </div>
                            );
                          })}
                        </div>
                        {result.notes.map((n, i) => (
                          <div key={i} className="mt-2 text-[9.5px] leading-relaxed text-slate-500">▸ {n}</div>
                        ))}
                        <div className="mt-3 border-t border-white/5 pt-2 text-[9px] text-slate-600">
                          Engine: {result.source || '—'}
                          {result.kb_reference ? ` · cross-linked to KB ${result.kb_reference}` : ''}
                        </div>
                      </>
                    ) : (
                      !error && (
                        <div className="flex h-40 items-center justify-center text-[11px] text-slate-600">
                          Set inputs and press SOLVE
                        </div>
                      )
                    )}
                  </div>
                </div>
              </>
            )}
          </>
        )}
      </div>
    </div>
  );
}
