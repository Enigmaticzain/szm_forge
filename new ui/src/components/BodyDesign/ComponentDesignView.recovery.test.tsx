// @vitest-environment jsdom
import { useState } from 'react';
import * as THREE from 'three';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { ComponentDesignView } from './ComponentDesignView';
import type { SceneObject } from './InteractivePartEditor';

vi.mock('./InteractivePartEditor', () => ({
  InteractivePartEditor: ({
    onSelect, onPerformCut, objects, selectedId, booleanToolMode,
  }: {
    onSelect: (id: string) => void;
    onPerformCut?: (targetId: string, toolId: string) => void;
    objects: SceneObject[];
    selectedId?: string | null;
    booleanToolMode?: boolean;
  }) => (
    <>
      {objects.map(object => (
        <button key={object.id} onClick={() => onSelect(object.id)}>Select {object.name}</button>
      ))}
      {booleanToolMode && selectedId && objects
        .filter(object => object.id !== selectedId)
        .map(object => (
          <button key={`cut-${object.id}`} onClick={() => onPerformCut?.(selectedId, object.id)}>
            Cut with {object.name}
          </button>
        ))}
    </>
  ),
}));

afterEach(cleanup);

function Editor() {
  const [parts, setParts] = useState<SceneObject[]>([]);
  const importedPart: SceneObject = {
    id: 'restored-part', name: 'Restored Part', type: 'box',
    position: { x: 0, y: 0, z: 0 }, size: { x: 25, y: 10, z: 5 },
  };
  return <>
    <ComponentDesignView parts={parts} setParts={setParts} />
    <button onClick={() => setParts([importedPart])}>Restore imported project</button>
    <output data-testid="scene">{JSON.stringify(parts.map(part => ({
      id: part.id,
      name: part.name,
      size: part.size,
      position: part.position,
      hasCustomGeometry: Boolean(part.customGeometry),
    })))}</output>
  </>;
}

function inputFor(label: string): HTMLInputElement {
  return screen.getByText(label).parentElement!.querySelector('input')!;
}

function scene(): Array<{
  id: string;
  name: string;
  size: { x: number; y: number; z: number };
  position: { x: number; y: number; z: number };
  hasCustomGeometry: boolean;
}> {
  return JSON.parse(screen.getByTestId('scene').textContent || '[]');
}

it('starts a fresh history baseline after restoring a different project', () => {
  render(<Editor />);
  fireEvent.click(screen.getByRole('button', { name: 'Restore imported project' }));
  expect(scene().map(part => part.id)).toEqual(['restored-part']);

  fireEvent.click(screen.getByRole('button', { name: 'Block' }));
  fireEvent.click(screen.getByRole('button', { name: 'SPAWN' }));
  expect(scene().map(part => part.id)).toEqual(['restored-part', expect.any(String)]);
  fireEvent.click(screen.getByTitle('Undo'));
  expect(scene().map(part => part.id)).toEqual(['restored-part']);
  fireEvent.click(screen.getByTitle('Redo'));
  expect(scene().map(part => part.id)).toEqual(['restored-part', expect.any(String)]);
});

it('undoes and redoes placement, dimensions, and CSG while retaining scene-object IDs', () => {
  // Return geometry in the target part’s authored millimetre frame.
  const csgGeometry = new THREE.BoxGeometry(120, 100, 100);
  const performCSG = vi.fn(() => csgGeometry);
  const csgWindow = window as Window & {
    _performCSG?: (targetId: string, toolId: string) => THREE.BufferGeometry;
  };
  csgWindow._performCSG = performCSG;

  try {
    render(<Editor />);
    fireEvent.click(screen.getByRole('button', { name: 'Block' }));
    fireEvent.click(screen.getByRole('button', { name: 'SPAWN' }));
    const boxId = scene()[0].id;

    fireEvent.change(inputFor('WIDTH (X)'), { target: { value: '120' } });
    fireEvent.change(inputFor('POS X'), { target: { value: '50' } });
    expect(scene()[0]).toMatchObject({
      id: boxId, size: { x: 120, y: 100, z: 100 }, position: { x: 50, y: 0, z: 0 },
    });

    fireEvent.click(screen.getByTitle('Undo'));
    expect(scene()[0]).toMatchObject({ id: boxId, size: { x: 120, y: 100, z: 100 }, position: { x: 0, y: 0, z: 0 } });
    fireEvent.click(screen.getByTitle('Undo'));
    expect(scene()[0]).toMatchObject({ id: boxId, size: { x: 100, y: 100, z: 100 } });
    fireEvent.click(screen.getByTitle('Redo'));
    expect(scene()[0]).toMatchObject({ id: boxId, size: { x: 120, y: 100, z: 100 } });
    fireEvent.click(screen.getByTitle('Redo'));
    expect(scene()[0]).toMatchObject({ id: boxId, position: { x: 50, y: 0, z: 0 } });

    fireEvent.click(screen.getByRole('button', { name: 'Cylinder' }));
    fireEvent.click(screen.getByRole('button', { name: 'SPAWN' }));
    const cylinderId = scene().find(part => part.name === 'Cylinder 2')!.id;
    fireEvent.click(screen.getByRole('button', { name: 'Select Box 1' }));
    fireEvent.click(screen.getByRole('button', { name: 'BOOLEAN (CSG)' }));
    fireEvent.click(screen.getByRole('button', { name: 'Cut with Cylinder 2' }));

    expect(performCSG).toHaveBeenCalledWith(boxId, cylinderId);
    expect(scene()).toEqual([expect.objectContaining({
      id: boxId, name: 'Box 1', size: { x: 120, y: 100, z: 100 },
      position: { x: 50, y: 0, z: 0 }, hasCustomGeometry: true,
    })]);

    fireEvent.click(screen.getByTitle('Undo'));
    expect(scene()).toHaveLength(2);
    expect(scene().map(part => part.id)).toEqual([boxId, cylinderId]);
    expect(scene()[0].hasCustomGeometry).toBe(false);
    fireEvent.click(screen.getByTitle('Redo'));
    expect(scene()).toEqual([expect.objectContaining({ id: boxId, hasCustomGeometry: true })]);
  } finally {
    delete csgWindow._performCSG;
    csgGeometry.dispose();
  }
});
