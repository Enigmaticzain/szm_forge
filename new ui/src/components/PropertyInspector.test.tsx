// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { PropertyInspector } from './PropertyInspector';

const mocks = vi.hoisted(() => ({
  bodyParts: [] as any[],
  members: [] as any[],
  parts: [] as any[],
  occurrences: [] as any[],
  customMaterials: [] as any[],
  project: null as any,
  selectedOccurrenceId: null as string | null,
  inspect: vi.fn(),
}));

vi.mock('../store/ProjectContext', () => ({
  useProject: () => ({
    project: mocks.project,
    bodyParts: mocks.bodyParts,
    members: mocks.members,
    parts: mocks.parts,
    occurrences: mocks.occurrences,
    selectedOccurrenceId: mocks.selectedOccurrenceId,
    inspect: mocks.inspect,
    customMaterials: mocks.customMaterials,
  }),
}));
vi.mock('./ui/HelpHint', () => ({ HelpHint: () => null }));

const body = {
  id: 'part-1', name: 'Cube', type: 'box', lengthUnit: 'm',
  position: { x: 0, y: 0, z: 0 }, size: { x: 0.01, y: 0.01, z: 0.01 },
  materialId: 'raw-material',
};
const occurrence = {
  occurrenceId: 'body:part-1', definitionId: 'box', instanceIndex: 0,
  label: 'Cube', kind: 'body', materialId: 'override-material',
  unit: 'm', localSize: { x: 0.01, y: 0.01, z: 0.01 },
  placement: { x: 0, y: 0, z: 0, rotationDeg: { x: 0, y: 0, z: 0 } },
};
const report = {
  occurrenceId: 'body:part-1', definitionId: 'box', instanceIndex: 0,
  label: 'Cube', materialId: 'override-material', materialName: 'Effective override',
  densityKgM3: 1234, unit: 'm', revision: 1,
  local: { size: { x: 0.01, y: 0.01, z: 0.01 }, volumeM3: 0.000001, massKg: 0.001234, center: { x: 0, y: 0, z: 0 } },
  world: { size: { x: 0.01, y: 0.01, z: 0.01 }, position: { x: 0, y: 0, z: 0 }, center: { x: 0, y: 0, z: 0 } },
  valueSources: { local: 'estimate', world: 'estimate', mass: 'estimate', bom: 'estimate' },
  live: null, serviceStatus: 'idle', error: null,
};

beforeEach(() => {
  mocks.bodyParts = [body];
  mocks.members = [];
  mocks.parts = [];
  mocks.occurrences = [occurrence];
  mocks.customMaterials = [
    { id: 'raw-material', name: 'Raw material', density: 7000 },
    { id: 'override-material', name: 'Catalogue override', density: 9000 },
  ];
  mocks.project = null;
  mocks.selectedOccurrenceId = null;
  mocks.inspect.mockReset();
  mocks.inspect.mockReturnValue(report);
});

afterEach(cleanup);

describe('PropertyInspector effective identity', () => {
  it('shows the effective occurrence material and density instead of the raw row', () => {
    render(<PropertyInspector selectedNode="body:part-1" />);
    expect(screen.getByText('Effective override')).toBeInTheDocument();
    expect(screen.getByText('1,234 kg/m³')).toBeInTheDocument();
    expect(screen.queryByText('Raw material')).not.toBeInTheDocument();
    expect(screen.queryByText('7,000 kg/m³')).not.toBeInTheDocument();
  });

  it('does not choose between duplicate solver rows for one member ID', () => {
    const member = { id: 'member-a', name: 'Beam', kind: 'beam', materialId: 'raw-material' };
    mocks.bodyParts = [];
    mocks.members = [member];
    mocks.occurrences = [{ ...occurrence, occurrenceId: 'member:member-a', kind: 'member', label: 'Beam' }];
    mocks.parts = [
      { name: 'Beam', memberId: 'member-a', stress_MPa: 10, stressRatio: 0.2, status: 'CALCULATED' },
      { name: 'Beam', memberId: 'member-a', stress_MPa: 80, stressRatio: 0.8, status: 'ABOVE_YIELD' },
    ];
    mocks.inspect.mockReturnValue(null);
    render(<PropertyInspector selectedNode="member:member-a" />);
    expect(screen.queryByText('Latest result')).not.toBeInTheDocument();
    expect(screen.queryByText('10.00 MPa')).not.toBeInTheDocument();
    expect(screen.queryByText('80.00 MPa')).not.toBeInTheDocument();
  });

  it('matches a latest result by member ID, never by a duplicate name', () => {
    const memberA = { id: 'member-a', name: 'Beam', kind: 'beam', materialId: 'raw-material' };
    const memberB = { id: 'member-b', name: 'Beam', kind: 'beam', materialId: 'raw-material' };
    mocks.bodyParts = [];
    mocks.members = [memberA, memberB];
    mocks.occurrences = [{ ...occurrence, occurrenceId: 'member:member-a', kind: 'member', label: 'Beam' }];
    mocks.parts = [
      { name: 'Beam', memberId: 'member-a', stress_MPa: 10, stressRatio: 0.2, status: 'CALCULATED' },
      { name: 'Beam', memberId: 'member-b', stress_MPa: 80, stressRatio: 0.8, status: 'ABOVE_YIELD' },
      { name: 'Beam', stress_MPa: 99, stressRatio: 0.99, status: 'CALCULATED' },
    ];
    mocks.inspect.mockReturnValue(null);
    render(<PropertyInspector selectedNode="member:member-a" />);
    expect(screen.getByText('10.00 MPa')).toBeInTheDocument();
    expect(screen.getByText('20.0%')).toBeInTheDocument();
    expect(screen.queryByText('80.00 MPa')).not.toBeInTheDocument();
    expect(screen.queryByText('99.00 MPa')).not.toBeInTheDocument();
  });
});
