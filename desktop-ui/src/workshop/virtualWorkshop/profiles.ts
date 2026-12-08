/**
 * Named acceptance / commissioning procedures used by the virtual workshop.
 * Mirrors real machine-tool acceptance tests (e.g. ISO 10791 for machining
 * centres, ISO 10218 for robots) in a simplified, deterministic form.
 */
import type { TestProfile } from './types';

export const TEST_PROFILES: TestProfile[] = [
  {
    id: 'prof-runin',
    name: 'Run-in / Break-in',
    description:
      'Low-load warm-up that seats bearings and verifies the control, coolant and lubrication systems before production.',
    durationSec: 90,
    targetRpm: 3500,
    loadPercent: 25,
    checks: [
      { id: 'runin-temp', label: 'Spindle bearing temperature', kind: 'temperature', limit: 55, unit: '°C' },
      { id: 'runin-vib', label: 'Vibration velocity (RMS)', kind: 'vibration', limit: 2.5, unit: 'mm/s' },
      { id: 'runin-power', label: 'Peak power draw', kind: 'power', limit: 12, unit: 'kW' },
      { id: 'runin-rpm', label: 'Speed accuracy vs target', kind: 'rpm', limit: 3, unit: '%' },
    ],
  },
  {
    id: 'prof-acceptance',
    name: 'ISO 10791 Acceptance',
    description:
      'Production acceptance: run at working speed under load, verify accuracy, temperature, vibration and power against limits.',
    durationSec: 180,
    targetRpm: 8000,
    loadPercent: 60,
    checks: [
      { id: 'acc-temp', label: 'Spindle bearing temperature', kind: 'temperature', limit: 70, unit: '°C' },
      { id: 'acc-vib', label: 'Vibration velocity (RMS)', kind: 'vibration', limit: 4.5, unit: 'mm/s' },
      { id: 'acc-power', label: 'Peak power draw', kind: 'power', limit: 22, unit: 'kW' },
      { id: 'acc-rpm', label: 'Speed accuracy vs target', kind: 'rpm', limit: 2, unit: '%' },
      { id: 'acc-safety', label: 'E-stop response', kind: 'safety', limit: 0, unit: 'fault' },
    ],
  },
  {
    id: 'prof-thermal',
    name: 'Thermal Soak',
    description:
      'Sustained high-speed operation to measure thermal growth and drift of the work envelope.',
    durationSec: 240,
    targetRpm: 10000,
    loadPercent: 80,
    checks: [
      { id: 'th-temp', label: 'Spindle bearing temperature', kind: 'temperature', limit: 85, unit: '°C' },
      { id: 'th-vib', label: 'Vibration velocity (RMS)', kind: 'vibration', limit: 5.5, unit: 'mm/s' },
      { id: 'th-power', label: 'Peak power draw', kind: 'power', limit: 26, unit: 'kW' },
      { id: 'th-rpm', label: 'Speed accuracy vs target', kind: 'rpm', limit: 2, unit: '%' },
    ],
  },
  {
    id: 'prof-overload',
    name: 'Overload Ride-through',
    description:
      'Intentional 110 % load to verify overload protection trips and the machine does not damage itself.',
    durationSec: 60,
    targetRpm: 6000,
    loadPercent: 110,
    checks: [
      { id: 'ov-temp', label: 'Spindle bearing temperature', kind: 'temperature', limit: 95, unit: 'C' },
      { id: 'ov-vib', label: 'Vibration velocity (RMS)', kind: 'vibration', limit: 7.5, unit: 'mm/s' },
      { id: 'ov-power', label: 'Peak power draw', kind: 'power', limit: 30, unit: 'kW' },
      { id: 'ov-safety', label: 'Overload protection trip', kind: 'safety', limit: 0, unit: 'fault' },
    ],
  },
];

const profileIndex = new Map(TEST_PROFILES.map(p => [p.id, p]));

export function getProfile(id: string): TestProfile | undefined {
  return profileIndex.get(id);
}

export function listProfiles(): TestProfile[] {
  return TEST_PROFILES.slice();
}
