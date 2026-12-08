// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import * as THREE from 'three';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { GeometryWorkspace } from './GeometryWorkspace';

const mocks = vi.hoisted(() => ({
  setBodyParts: vi.fn(),
  showToast: vi.fn(),
  addEvent: vi.fn(),
}));

vi.mock('../store/ForgeStoreContext', () => ({
  useForgeStore: () => ({ showToast: mocks.showToast, renderMode: 'shaded' }),
}));
vi.mock('../store/SessionEventContext', () => ({
  useSessionEvents: () => ({ addEvent: mocks.addEvent }),
}));
vi.mock('../store/ProjectContext', () => ({
  useProject: () => ({ bodyParts: [], setBodyParts: mocks.setBodyParts }),
}));
vi.mock('./viewport/ViewportGuard', () => ({ ViewportGuard: () => null }));
vi.mock('./ViewportThree', () => ({ ViewportThree: () => <div data-testid="scene-viewport" /> }));
vi.mock('./library/modelLoader', async importOriginal => {
  const actual = await importOriginal<typeof import('./library/modelLoader')>();
  return {
    ...actual,
    loadLibraryGeometry: vi.fn(async () => new THREE.BoxGeometry(80, 40, 40)),
  };
});

beforeEach(() => {
  mocks.setBodyParts.mockReset();
  mocks.showToast.mockReset();
  mocks.addEvent.mockReset();
});
afterEach(cleanup);

describe('GeometryWorkspace component library', () => {
  it('adds a generated parametric fastener with its editable recipe', async () => {
    render(<GeometryWorkspace />);
    fireEvent.click(screen.getByRole('button', { name: 'Add Hex Bolt to scene' }));
    await waitFor(() => expect(mocks.setBodyParts).toHaveBeenCalledTimes(1));
    const updater = mocks.setBodyParts.mock.calls[0][0];
    const [part] = updater([]);
    expect(part.parametric).toMatchObject({ kind: 'hex-bolt', values: { diameter: 6, length: 30, pitch: 1 } });
    expect(part.customGeometry).toBeInstanceOf(THREE.BufferGeometry);
    expect(part.size.y).toBeGreaterThan(30);
    expect(mocks.addEvent).toHaveBeenCalledWith('import', expect.stringContaining('Parametric component: Hex Bolt'), 'success');
  });

  it('adds a real library mesh to the persisted scene', async () => {
    render(<GeometryWorkspace />);
    fireEvent.click(screen.getByRole('button', { name: 'Add L-Bracket to scene' }));
    await waitFor(() => expect(mocks.setBodyParts).toHaveBeenCalledTimes(1));
    const updater = mocks.setBodyParts.mock.calls[0][0];
    const parts = updater([]);
    expect(parts).toHaveLength(1);
    expect(parts[0]).toMatchObject({
      name: 'L-Bracket',
      type: 'custom',
      size: { x: 80, y: 40, z: 40 },
    });
    expect(parts[0].customGeometry).toBeInstanceOf(THREE.BufferGeometry);
    expect(mocks.addEvent).toHaveBeenCalledWith('import', expect.stringContaining('3D library: L-Bracket'), 'success');
  });
});
