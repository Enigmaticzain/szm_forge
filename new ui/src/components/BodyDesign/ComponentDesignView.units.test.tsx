// @vitest-environment jsdom
import React, { useState } from 'react';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { ComponentDesignView } from './ComponentDesignView';
import type { SceneObject } from './InteractivePartEditor';
import { sceneToUsda } from '../../offline/usdExport';

vi.mock('./InteractivePartEditor', () => ({
  InteractivePartEditor: ({ onSelect, objects }: { onSelect: (id: string) => void; objects: SceneObject[] }) =>
    <>{objects.map(o => <button key={o.id} onClick={() => onSelect(o.id)}>Select {o.name}</button>)}</>,
}));

afterEach(cleanup);

function Editor({ initial = [] }: { initial?: SceneObject[] }) {
  const [parts, setParts] = useState(initial);
  return <>
    <ComponentDesignView parts={parts} setParts={setParts} />
    <output data-testid="usd">{parts.length ? sceneToUsda(parts).usda : ''}</output>
  </>;
}

function inputFor(label: string): HTMLInputElement {
  return screen.getByText(label).parentElement!.querySelector('input')!;
}

it('exports a manually spawned 100 mm block at the typed 50 mm placement', () => {
  render(<Editor />);
  fireEvent.click(screen.getByRole('button', { name: 'Block' }));
  fireEvent.click(screen.getByRole('button', { name: 'SPAWN' }));
  fireEvent.change(inputFor('POS X'), { target: { value: '50' } });
  const stage = screen.getByTestId('usd').textContent;
  expect(stage).toContain('float3[] extent = [(-0.05, -0.05, -0.05), (0.05, 0.05, 0.05)]');
  expect(stage).toContain('float3 xformOp:translate = (0.05, 0, 0)');
});

it('reads and edits a metre-authored part through the millimetre inspector', () => {
  render(<Editor initial={[{ id: 'metric', name: 'Metric', type: 'box', lengthUnit: 'm',
    position: { x: 0.05, y: 0, z: 0 }, size: { x: 0.1, y: 0.1, z: 0.1 } }]} />);
  fireEvent.click(screen.getByRole('button', { name: 'Select Metric' }));
  expect(inputFor('WIDTH (X)').valueAsNumber).toBe(100);
  expect(inputFor('POS X').valueAsNumber).toBe(50);
  fireEvent.change(inputFor('POS X'), { target: { value: '25' } });
  fireEvent.change(inputFor('WIDTH (X)'), { target: { value: '80' } });
  const stage = screen.getByTestId('usd').textContent;
  expect(stage).toContain('float3 xformOp:translate = (0.025, 0, 0)');
  expect(stage).toContain('float3[] extent = [(-0.04, -0.05, -0.05), (0.04, 0.05, 0.05)]');
});
