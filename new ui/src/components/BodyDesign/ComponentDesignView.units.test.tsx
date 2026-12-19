// @vitest-environment jsdom
/**
 * Assignment 007 — inspector round-trip through the REAL component path.
 *
 * Only the WebGL canvas is stubbed (it cannot render in jsdom); the spawn
 * path, unit tagging, inspector mm ↔ authored storage conversion, the legacy
 * unknown-unit warning and the USD hand-off all run for real.
 */
import { useState } from 'react';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { formatMetricDesignation, measureSignedCrestShift } from './ThreadSection';
import { ComponentDesignView } from './ComponentDesignView';
import type { SceneObject } from './InteractivePartEditor';
import { sceneToUsda } from '../../offline/usdExport';
import * as THREE from 'three';

vi.mock('./InteractivePartEditor', () => ({
  // Expose the editor's onPerformCut callback as buttons so the REAL boolean
  // handler in ComponentDesignView can be driven without a WebGL canvas.
  InteractivePartEditor: ({ objects, onPerformCut }: {
    objects: SceneObject[];
    onPerformCut?: (targetId: string, toolId: string) => void;
  }) => (
    <div data-testid="part-editor">
      {objects.length >= 2 && (
        <button onClick={() => onPerformCut?.(objects[0].id, objects[1].id)}>CUT</button>
      )}
    </div>
  ),
}));

afterEach(cleanup);

function Editor({ initial = [] }: { initial?: SceneObject[] }) {
  const [parts, setParts] = useState(initial);
  return (
    <>
      <ComponentDesignView parts={parts} setParts={setParts} />
      <output data-testid="usd">{parts.length ? sceneToUsda(parts).usda : ''}</output>
      <output data-testid="stored">{JSON.stringify(parts)}</output>
    </>
  );
}

function inputFor(label: string): HTMLInputElement {
  const row = screen.getByText(label, { exact: true }).parentElement!;
  return row.querySelector('input[type="number"]')!;
}

const metreCube: SceneObject = {
  id: 'm1',
  name: 'Imported cube',
  type: 'box',
  lengthUnit: 'm',
  position: { x: 0.05, y: 0, z: 0 },
  size: { x: 0.1, y: 0.1, z: 0.1 },
};

it('spawns a manual block tagged in millimetres and exports it at 0.1 m', () => {
  render(<Editor />);
  fireEvent.click(screen.getByRole('button', { name: 'Block' }));
  fireEvent.click(screen.getByRole('button', { name: 'SPAWN' }));
  const stored = JSON.parse(screen.getByTestId('stored').textContent!);
  expect(stored[0].lengthUnit).toBe('mm');
  expect(stored[0].size).toEqual({ x: 100, y: 100, z: 100 });
  const usda = screen.getByTestId('usd').textContent!;
  expect(usda).toContain('float3[] extent = [(-0.05, -0.05, -0.05), (0.05, 0.05, 0.05)]');
});

it('shows a metre-tagged part in mm and writes 50 mm back as 0.05 m', () => {
  render(<Editor initial={[metreCube]} />);
  fireEvent.click(screen.getByRole('button', { name: 'Imported cube' }));
  expect(inputFor('WIDTH (X)').valueAsNumber).toBe(100);
  expect(inputFor('POS X').valueAsNumber).toBe(50);

  fireEvent.change(inputFor('POS X'), { target: { value: '50' } });
  const moved = JSON.parse(screen.getByTestId('stored').textContent!)[0];
  expect(moved.position.x).toBeCloseTo(0.05, 12);
  expect(moved.lengthUnit).toBe('m');

  // Move it to 0.1 m by typing 100 mm.
  fireEvent.change(inputFor('POS X'), { target: { value: '100' } });
  const movedAgain = JSON.parse(screen.getByTestId('stored').textContent!)[0];
  expect(movedAgain.position.x).toBeCloseTo(0.1, 12);
  expect(screen.getByTestId('usd').textContent).toContain('float3 xformOp:translate = (0.1, 0, 0)');
});

it('warns before editing a legacy part whose unit is unknown', () => {
  const legacy: SceneObject = {
    id: 'legacy', name: 'Legacy plate', type: 'box',
    position: { x: 1, y: 0, z: 0 }, size: { x: 2, y: 1, z: 1 },
  };
  render(<Editor initial={[legacy]} />);
  fireEvent.click(screen.getByRole('button', { name: 'Legacy plate' }));
  expect(screen.getByText(/Unit not recorded — this part is shown as metres/i)).toBeTruthy();
  expect(screen.getByText(/DIMENSIONS \(mm — unit not recorded\)/)).toBeTruthy();
  expect(inputFor('WIDTH (X)').valueAsNumber).toBe(2000);
});

it('does not tag a legacy part when only its position is edited', () => {
  const legacy: SceneObject = {
    id: 'legacy2', name: 'Legacy block', type: 'box',
    position: { x: 0, y: 0, z: 0 }, size: { x: 1, y: 1, z: 1 },
  };
  render(<Editor initial={[legacy]} />);
  fireEvent.click(screen.getByRole('button', { name: 'Legacy block' }));
  fireEvent.change(inputFor('POS X'), { target: { value: '2500' } });
  const stored = JSON.parse(screen.getByTestId('stored').textContent!)[0];
  // 2500 mm = 2.5 m under the recorded metre assumption; the tag stays absent
  // so the warning keeps showing instead of silently blessing the guess.
  expect(stored.position.x).toBeCloseTo(2.5, 12);
  expect(stored.lengthUnit).toBeUndefined();
});

it('keeps mm and m parts at a 10:1 displayed ratio in the inspector', () => {
  const manual: SceneObject = {
    id: 'manual', name: 'Manual cube', type: 'box', lengthUnit: 'mm',
    position: { x: 0, y: 0, z: 0 }, size: { x: 100, y: 100, z: 100 },
  };
  const imported: SceneObject = {
    id: 'imported', name: 'Imported 10 mm', type: 'box', lengthUnit: 'm',
    position: { x: 0, y: 0, z: 0 }, size: { x: 0.01, y: 0.01, z: 0.01 },
  };
  render(<Editor initial={[manual, imported]} />);
  fireEvent.click(screen.getByRole('button', { name: 'Manual cube' }));
  expect(inputFor('WIDTH (X)').valueAsNumber).toBe(100);
  fireEvent.click(screen.getByRole('button', { name: 'Imported 10 mm' }));
  expect(inputFor('WIDTH (X)').valueAsNumber).toBeCloseTo(10, 6);
});

it('refuses a boolean with a legacy operand and preserves both sources', () => {
  const manual: SceneObject = {
    id: 'manual', name: 'Manual cube', type: 'box', lengthUnit: 'mm',
    position: { x: 0, y: 0, z: 0 }, size: { x: 100, y: 100, z: 100 },
  };
  const legacy: SceneObject = {
    id: 'legacy', name: 'Legacy cube', type: 'box',
    position: { x: 1, y: 0, z: 0 }, size: { x: 0.5, y: 0.5, z: 0.5 },
  };
  const before = JSON.stringify([manual, legacy]);
  render(<Editor initial={[manual, legacy]} />);
  // onPerformCut(manual, legacy) — the untagged tool cannot share a frame.
  fireEvent.click(screen.getByRole('button', { name: 'CUT' }));
  expect(screen.getByRole('alert').textContent).toMatch(/Boolean cancelled/i);
  expect(screen.getByRole('alert').textContent).toContain('Legacy cube');
  expect(screen.getByTestId('stored').textContent).toBe(before);
});

it('runs a mixed-unit boolean between tagged parts in the shared frame', () => {
  const manual: SceneObject = {
    id: 'manual', name: 'Manual cube', type: 'box', lengthUnit: 'mm',
    position: { x: 0, y: 0, z: 0 }, size: { x: 100, y: 100, z: 100 },
  };
  const imported: SceneObject = {
    id: 'imported', name: 'Imported cube', type: 'box', lengthUnit: 'm',
    position: { x: 0.05, y: 0, z: 0 }, size: { x: 0.02, y: 0.02, z: 0.02 },
  };
  // Stand-in for the viewport's CSG hook. Contract: the hook evaluates the
  // operands in the shared display frame, then re-authors the result into the
  // TARGET's unit before returning — so a 100 mm target gets millimetre
  // numbers back (see viewportUnits.test.ts for that conversion itself).
  (window as unknown as { _performCSG: unknown })._performCSG = () =>
    new THREE.BoxGeometry(100, 100, 100);
  try {
    render(<Editor initial={[manual, imported]} />);
    fireEvent.click(screen.getByRole('button', { name: 'CUT' }));
    const stored = JSON.parse(screen.getByTestId('stored').textContent!);
    expect(stored).toHaveLength(1); // tool consumed only on success
    expect(stored[0].id).toBe('manual');
    expect(stored[0].lengthUnit).toBe('mm');
    // Result geometry is re-authored to the target unit: 0.1 m -> 100 mm.
    expect(stored[0].size.x).toBeCloseTo(100, 6);
  } finally {
    delete (window as unknown as { _performCSG?: unknown })._performCSG;
  }
});

it('keeps metric pitch/designation in millimetres and expresses the M8 quarter-turn as signed axial displacement', () => {
  expect(formatMetricDesignation(8, 1.25)).toBe('M8');
  expect(formatMetricDesignation(8, 1)).toBe('M8x1');
  const right = measureSignedCrestShift([0, 1.25, 2.5], [0.3125, 1.5625, 2.8125], 1);
  const left = measureSignedCrestShift([0, 1.25, 2.5], [0.9375, 2.1875, 3.4375], -1);
  expect(right?.deltaZ).toBe(0.3125);
  expect(left?.deltaZ).toBe(-0.3125);
  expect(measureSignedCrestShift([], [1], 1)).toBeNull();
});
