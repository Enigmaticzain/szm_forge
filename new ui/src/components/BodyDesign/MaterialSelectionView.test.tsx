// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MaterialSelectionView } from './MaterialSelectionView';

const mocks = vi.hoisted(() => ({
  bodyParts: [{
    id: 'part-1', name: 'Plate', type: 'box' as const,
    position: { x: 0, y: 0, z: 0 }, size: { x: 10, y: 10, z: 1 },
    materialId: undefined as string | undefined,
  }],
  customMaterials: [] as Array<{
    id: string; name: string; density: number; yieldStrength: number; restitution: number;
    color: string; category: string; provenance: 'authored' | 'unverified'; source: string;
  }>,
  setBodyParts: vi.fn(),
}));

vi.mock('../../store/ProjectContext', () => ({
  useProject: () => ({
    bodyParts: mocks.bodyParts,
    setBodyParts: mocks.setBodyParts,
    customMaterials: mocks.customMaterials,
    occurrences: [],
  }),
}));

vi.mock('../ViewportThree', () => ({ ViewportThree: () => null }));

beforeEach(() => {
  mocks.bodyParts[0].materialId = undefined;
  mocks.customMaterials = [];
  mocks.setBodyParts.mockReset();
});

afterEach(cleanup);

describe('material selection catalogue', () => {
  it('offers bundled materials and records the selected assignment', () => {
    render(<MaterialSelectionView />);
    expect(screen.getByText('6061-T6 Aluminum')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Plate'));
    fireEvent.click(screen.getByText('6061-T6 Aluminum'));
    expect(mocks.setBodyParts).toHaveBeenCalledOnce();
    const update = mocks.setBodyParts.mock.calls[0][0] as (parts: typeof mocks.bodyParts) => typeof mocks.bodyParts;
    expect(update(mocks.bodyParts)[0].materialId).toBe('MAT-AL-6061-T6');
  });

  it('does not borrow engineering values from a bundled record with the same ID', () => {
    mocks.customMaterials = [{
      id: 'MAT-AL-6061-T6', name: 'Notebook 6061', density: 1234, yieldStrength: 111,
      restitution: 0.3, color: '#aaaaaa', category: 'custom', provenance: 'authored',
      source: 'User measurement notebook',
    }];
    render(<MaterialSelectionView />);
    expect(screen.getByText('Notebook 6061')).toBeInTheDocument();
    expect(screen.getByText('1234 kg/m³')).toBeInTheDocument();
    expect(screen.getByText('111 MPa')).toBeInTheDocument();
    expect(screen.queryByText('276 MPa')).not.toBeInTheDocument();
  });

  it('keeps authored source and provenance visible for custom materials', () => {
    mocks.customMaterials = [{
      id: 'notebook-alloy', name: 'Notebook alloy', density: 2700, yieldStrength: 276,
      restitution: 0.3, color: '#aaaaaa', category: 'custom', provenance: 'authored',
      source: 'User measurement notebook',
    }];
    render(<MaterialSelectionView />);
    expect(screen.getByText('Notebook alloy')).toBeInTheDocument();
    expect(screen.getByText(/User measurement notebook · authored assumption/)).toBeInTheDocument();
  });
});
