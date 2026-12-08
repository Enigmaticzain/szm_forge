/**
 * Virtual Workshop — domain types.
 *
 * A Virtual Workshop is a digital twin of a physical engineering workshop.
 * An engineer (desktop, AR or VR) can lay out real machines/tools/materials,
 * interact with them, and run commissioning & acceptance tests that produce
 * the same kind of telemetry and pass/fail evidence a real workshop would.
 *
 * Everything here is plain data so it can be serialised to JSON, persisted in
 * localStorage, and mirrored by the C++/Python backend without conversion.
 */

export type ItemCategory = 'machine' | 'tool' | 'material' | 'component' | 'safety';

/** Which immersive runtime the session is using. */
export type XRMode = 'desktop' | 'vr' | 'ar' | 'simulated';

/** Operational state of a placed machine. */
export type MachineState = 'idle' | 'running' | 'fault' | 'maintenance';

/** How the 3D viewport should draw an item. */
export type ItemShape = 'box' | 'cylinder' | 'bench' | 'rack' | 'robot' | 'cabinet';

import type { ParametricConfig, ParametricKind } from '../../components/library/parametricComponents';

/** A purchasable / issuable thing in the virtual store room. */
export interface CatalogItem {
  id: string;
  sku: string;
  name: string;
  category: ItemCategory;
  shape: ItemShape;
  description: string;
  /** Footprint in metres (x = width, y = height, z = depth). */
  footprint: { x: number; y: number; z: number };
  massKg: number;
  /** Power draw in kW — required for machines, optional elsewhere. */
  powerKw?: number;
  /** Default colour used by the 3D viewport (hex). */
  color: string;
  /** Material the item is chiefly made from / stores. */
  material?: string;
  /** Links to a real STL/GLB entry in the shared 3D component library. */
  assetId?: string;
  /** Editable mechanical-part recipe offered by the store room. */
  parametricKind?: ParametricKind;
  /** Category-specific capability block. Only present for machines. */
  machine?: MachineCapabilities;
  /** Free-form spec sheet shown in the inspector. */
  specs: Record<string, string | number | boolean>;
}

/** Control & motion capabilities of a machine (mirrors C++ MachineConfiguration). */
export interface MachineCapabilities {
  axes: number;
  control: string;
  spindleRpm: [number, number];
  maxFeedMmMin: number;
  accuracyMicron: number;
  hasCoolant: boolean;
  hasProbe: boolean;
  workEnvelopeMm: [number, number, number];
  payloadKg: number;
}

/** An item that has been placed into the workshop. */
export interface PlacedItem {
  instanceId: string;
  catalogId: string;
  name: string;
  category: ItemCategory;
  position: { x: number; y: number; z: number };
  /** Yaw in degrees. */
  rotationDeg: number;
  state: MachineState;
  /** Editable recipe for a placed mechanical component. */
  parametric?: ParametricConfig;
  /** Per-instance mass estimate; undefined uses the catalogue mass. */
  massKg?: number;
  /** Test profile currently assigned, if any. */
  testProfileId?: string;
}

/** A named acceptance/commissioning procedure. */
export interface TestProfile {
  id: string;
  name: string;
  description: string;
  durationSec: number;
  targetRpm: number;
  loadPercent: number;
  checks: TestCheck[];
}

/** A single measurable acceptance criterion. */
export interface TestCheck {
  id: string;
  label: string;
  kind: 'temperature' | 'vibration' | 'power' | 'rpm' | 'safety';
  /** Limit the observed value must stay under (rpm is a band, handled in telemetry). */
  limit: number;
  unit: string;
}

/** One telemetry frame captured during a test run. */
export interface TelemetrySample {
  /** Seconds since test start. */
  t: number;
  rpm: number;
  tempC: number;
  powerKw: number;
  vibrationMms: number;
  loadPercent: number;
}

export interface CheckResult {
  checkId: string;
  label: string;
  passed: boolean;
  observed: number;
  limit: number;
  unit: string;
  detail: string;
}

export type TestRunStatus = 'running' | 'passed' | 'failed' | 'aborted';

/** A completed (or in-flight) test run on a placed machine. */
export interface TestRun {
  id: string;
  instanceId: string;
  catalogId: string;
  profileId: string;
  profileName: string;
  startedAt: string;
  durationSec: number;
  status: TestRunStatus;
  samples: TelemetrySample[];
  results: CheckResult[];
  summary: string;
}

/** A whole workshop layout + its test history. */
export interface WorkshopSession {
  id: string;
  name: string;
  createdAt: string;
  updatedAt: string;
  xrMode: XRMode;
  placed: PlacedItem[];
  runs: TestRun[];
}

/** Result of an XR capability probe. */
export interface XRSupport {
  /** True when the browser exposes the WebXR Device API at all. */
  webxr: boolean;
  vr: boolean;
  ar: boolean;
  reason?: string;
}

/** Payload returned by the offline/backend test evaluator. */
export interface TestEvaluation {
  passed: boolean;
  results: CheckResult[];
  summary: string;
}

/** Persisted shape for localStorage. */
export const WORKSHOP_STORAGE_KEY = 'szm-virtual-workshop/v1';

export const XR_MODE_LABELS: Record<XRMode, string> = {
  desktop: 'Desktop',
  vr: 'VR Headset',
  ar: 'AR Headset',
  simulated: 'Simulated HMD',
};

export const CATEGORY_LABELS: Record<ItemCategory, string> = {
  machine: 'Machines',
  tool: 'Tools',
  material: 'Materials',
  component: 'Components',
  safety: 'Safety',
};
