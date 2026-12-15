// @vitest-environment jsdom
/**
 * 1.007 — exercise the real inspector and ProjectProvider persistence path.
 * The WebGL viewport alone is stubbed; scene selection, inspector handlers,
 * undo/redo, autosave, and fresh-provider reopen use product code unchanged.
 *
 * This file lives in the declared handoff scope so it can be copied unchanged
 * into an isolated product worktree and run against that worktree's sources.
 */
import React from 'react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { ComponentDesignView } from '../../new ui/src/components/BodyDesign/ComponentDesignView';
import { ProjectProvider, useProject } from '../../new ui/src/store/ProjectContext';
import {
  loadPersistedProject,
  persistProject,
} from '../../new ui/src/offline/projectPersistence';

vi.mock('../../new ui/src/components/BodyDesign/InteractivePartEditor', async () => {
  const { createElement } = await import('react');
  return {
    InteractivePartEditor: () => createElement('div', { 'data-testid': 'viewport-stub' }),
  };
});

const metreTarget = {
  id: 'occurrence-metre-target',
  name: 'Metre target',
  type: 'box' as const,
  lengthUnit: 'm' as const,
  position: { x: 0, y: 0, z: 0 },
  size: { x: 0.1, y: 0.1, z: 0.1 },
  materialId: 'm1',
};

const metreSibling = {
  id: 'occurrence-metre-sibling',
  name: 'Untouched metre sibling',
  type: 'box' as const,
  lengthUnit: 'm' as const,
  position: { x: 0.14, y: 0, z: 0 },
  size: { x: 0.1, y: 0.1, z: 0.1 },
  materialId: 'm1',
};

const manualTarget = {
  id: 'occurrence-manual-target',
  name: 'Manual mm target',
  type: 'box' as const,
  lengthUnit: 'mm' as const,
  position: { x: 0, y: 0, z: 0 },
  size: { x: 100, y: 100, z: 100 },
  materialId: 'm1',
};

const manualSibling = {
  id: 'occurrence-manual-sibling',
  name: 'Untouched manual sibling',
  type: 'box' as const,
  lengthUnit: 'mm' as const,
  position: { x: 140, y: 0, z: 0 },
  size: { x: 100, y: 100, z: 100 },
  materialId: 'm1',
};

function seedProject(bodyParts: unknown[]) {
  const result = persistProject({
    project: null,
    members: [],
    bodyParts: bodyParts as never[],
    bodyJoints: [],
    parts: [],
    customMaterials: [],
  });
  expect(result.ok, result.error).toBe(true);
}

function Probe() {
  const project = useProject() as ReturnType<typeof useProject> & {
    partContract?: { occurrences: Array<Record<string, unknown>> } | null;
  };
  const snapshot = JSON.stringify({
    bodyParts: project.bodyParts,
    partContract: project.partContract ?? null,
  });
  return React.createElement(
    React.Fragment,
    null,
    React.createElement(ComponentDesignView, {
      parts: project.bodyParts,
      setParts: project.setBodyParts,
    }),
    React.createElement('output', { 'data-testid': 'placement-state' }, snapshot),
  );
}

function mountProject() {
  return render(
    React.createElement(
      ProjectProvider,
      null,
      React.createElement(Probe),
    ),
  );
}

function readState() {
  return JSON.parse(screen.getByTestId('placement-state').textContent ?? '{}') as {
    bodyParts: Array<Record<string, any>>;
    partContract: { occurrences: Array<Record<string, any>> } | null;
  };
}

function partFrom(parts: Array<Record<string, any>>, id: string) {
  const part = parts.find(candidate => candidate.id === id);
  expect(part, `missing SceneObject ${id}`).toBeDefined();
  return part!;
}

function occurrenceFrom(contract: { occurrences: Array<Record<string, any>> } | null, id: string) {
  return contract?.occurrences.find(candidate => candidate.instanceId === `occ-${id}`) ?? null;
}

function positionInput(): HTMLInputElement {
  const label = screen.getByText('POS X', { exact: true });
  const input = label.parentElement?.querySelector<HTMLInputElement>('input[type="number"]');
  expect(input, 'POS X inspector input').toBeTruthy();
  return input!;
}

function selectSceneObject(name: string) {
  fireEvent.click(screen.getByRole('button', { name }));
}

function savedProject() {
  const data = loadPersistedProject().data as (ReturnType<typeof loadPersistedProject>['data'] & {
    partContract?: { occurrences: Array<Record<string, any>> } | null;
  });
  expect(data, 'expected the autosaved project snapshot').not.toBeNull();
  return data!;
}

async function waitForSavedPosition(id: string, x: number, unit: 'm' | 'mm') {
  await waitFor(() => {
    const data = savedProject();
    const part = partFrom(data.bodyParts as unknown as Array<Record<string, any>>, id);
    expect(part.position.x).toBeCloseTo(x, 10);
    expect(part.lengthUnit).toBe(unit);
  }, { timeout: 3000, interval: 25 });
  return savedProject();
}

beforeEach(() => localStorage.clear());
afterEach(() => {
  cleanup();
  localStorage.clear();
});

it('saves and reopens the metre-tagged +50/−25 mm inspector sequence, checking occurrence revisions and undo', async () => {
  seedProject([metreTarget, metreSibling]);
  const firstMount = mountProject();

  const initial = readState();
  const initialTargetRevision = occurrenceFrom(initial.partContract, metreTarget.id)?.revision ?? null;
  const initialSibling = partFrom(initial.bodyParts, metreSibling.id);
  expect(initialSibling).toMatchObject(metreSibling);

  selectSceneObject(metreTarget.name);
  expect(positionInput().valueAsNumber).toBe(0);

  // POS X is an absolute millimetre field: 50 mm from zero, then 25 mm is a
  // relative −25 mm edit. The expected net authored placement is +0.025 m.
  fireEvent.change(positionInput(), { target: { value: '50' } });
  expect(partFrom(readState().bodyParts, metreTarget.id).position.x).toBeCloseTo(0.05, 12);
  const afterPlus = await waitForSavedPosition(metreTarget.id, 0.05, 'm');
  const plusOccurrence = occurrenceFrom(afterPlus.partContract ?? null, metreTarget.id);
  const revisionAfterPlus = plusOccurrence?.revision ?? null;
  expect(partFrom(afterPlus.bodyParts as unknown as Array<Record<string, any>>, metreSibling.id).position)
    .toEqual(metreSibling.position);

  fireEvent.change(positionInput(), { target: { value: '25' } });
  expect(partFrom(readState().bodyParts, metreTarget.id).position.x).toBeCloseTo(0.025, 12);
  const afterMinus = await waitForSavedPosition(metreTarget.id, 0.025, 'm');
  const minusOccurrence = occurrenceFrom(afterMinus.partContract ?? null, metreTarget.id);
  const revisionAfterMinus = minusOccurrence?.revision ?? null;
  expect(partFrom(afterMinus.bodyParts as unknown as Array<Record<string, any>>, metreTarget.id).id)
    .toBe(metreTarget.id);
  expect(partFrom(afterMinus.bodyParts as unknown as Array<Record<string, any>>, metreSibling.id))
    .toMatchObject({ id: metreSibling.id, lengthUnit: 'm', position: metreSibling.position });

  // Undo restores the prior +50 mm state; redo returns to the required net +25 mm.
  fireEvent.click(screen.getByTitle('Undo'));
  expect(partFrom(readState().bodyParts, metreTarget.id).position.x).toBeCloseTo(0.05, 12);
  expect(partFrom(readState().bodyParts, metreSibling.id).position).toEqual(metreSibling.position);
  await waitForSavedPosition(metreTarget.id, 0.05, 'm');

  fireEvent.click(screen.getByTitle('Redo'));
  expect(partFrom(readState().bodyParts, metreTarget.id).position.x).toBeCloseTo(0.025, 12);
  const finalSaved = await waitForSavedPosition(metreTarget.id, 0.025, 'm');
  expect(finalSaved.bodyParts.map(part => part.id)).toEqual([metreTarget.id, metreSibling.id]);

  const savedTarget = partFrom(finalSaved.bodyParts as unknown as Array<Record<string, any>>, metreTarget.id);
  const savedSibling = partFrom(finalSaved.bodyParts as unknown as Array<Record<string, any>>, metreSibling.id);
  expect(savedTarget.position).toEqual({ x: 0.025, y: 0, z: 0 });
  expect(savedTarget.lengthUnit).toBe('m');
  expect(savedSibling).toMatchObject({ id: metreSibling.id, lengthUnit: 'm', position: metreSibling.position });

  firstMount.unmount();
  const reopenedMount = mountProject();
  const reopened = readState();
  const reopenedTarget = partFrom(reopened.bodyParts, metreTarget.id);
  const reopenedSibling = partFrom(reopened.bodyParts, metreSibling.id);
  expect(reopenedTarget.position).toEqual({ x: 0.025, y: 0, z: 0 });
  expect(reopenedTarget.lengthUnit).toBe('m');
  expect(reopenedSibling).toMatchObject({ id: metreSibling.id, lengthUnit: 'm', position: metreSibling.position });
  expect(reopened.bodyParts.map(part => part.id)).toEqual([metreTarget.id, metreSibling.id]);

  const reopenedOccurrence = occurrenceFrom(reopened.partContract, metreTarget.id);
  const reopenedSiblingOccurrence = occurrenceFrom(reopened.partContract, metreSibling.id);
  console.info('1.007 metre sequence:', JSON.stringify({
    sha: process.env.SZM_1_007_SHA ?? 'set SZM_1_007_SHA to label the tested commit',
    inspectorMm: [50, 25],
    expectedNetMetres: 0.025,
    measuredSavedMetres: savedTarget.position.x,
    measuredReopenedMetres: reopenedTarget.position.x,
    siblingMetres: reopenedSibling.position.x,
    occurrenceIds: reopened.partContract?.occurrences.map(row => row.instanceId) ?? null,
    initialTargetRevision,
    revisionAfterPlus,
    revisionAfterMinus,
    reopenedTargetRevision: reopenedOccurrence?.revision ?? null,
    reopenedSiblingRevision: reopenedSiblingOccurrence?.revision ?? null,
    undoPositionMetres: 0.05,
    redoPositionMetres: 0.025,
  }));

  // The reviewer input is expected to carry the occurrence identity/revision
  // contract as well as scene rows. A missing contract or a revision that does
  // not advance on both saved placement edits is a reproducible product failure.
  expect(reopened.partContract, 'saved project has no occurrence identity/revision contract').toBeTruthy();
  const initialRevision = typeof initialTargetRevision === 'number' ? initialTargetRevision : 1;
  expect({ afterPlus: revisionAfterPlus, afterMinus: revisionAfterMinus }).toEqual({
    afterPlus: initialRevision + 1,
    afterMinus: initialRevision + 2,
  });
  expect(reopenedOccurrence?.instanceId).toBe(`occ-${metreTarget.id}`);
  expect(reopenedSiblingOccurrence).toMatchObject({
    instanceId: `occ-${metreSibling.id}`,
    revision: 1,
    placement: { unit: 'm', translation: metreSibling.position },
  });
  reopenedMount.unmount();
});

it('passes a manual mm-tagged control through the same inspector, undo, autosave, and reopen path', async () => {
  seedProject([manualTarget, manualSibling]);
  const firstMount = mountProject();
  selectSceneObject(manualTarget.name);
  expect(positionInput().valueAsNumber).toBe(0);

  fireEvent.change(positionInput(), { target: { value: '50' } });
  expect(partFrom(readState().bodyParts, manualTarget.id).position.x).toBe(50);
  await waitForSavedPosition(manualTarget.id, 50, 'mm');

  fireEvent.change(positionInput(), { target: { value: '25' } });
  expect(partFrom(readState().bodyParts, manualTarget.id).position.x).toBe(25);
  const afterMinus = await waitForSavedPosition(manualTarget.id, 25, 'mm');
  expect(partFrom(afterMinus.bodyParts as unknown as Array<Record<string, any>>, manualSibling.id).position)
    .toEqual(manualSibling.position);

  fireEvent.click(screen.getByTitle('Undo'));
  expect(partFrom(readState().bodyParts, manualTarget.id).position.x).toBe(50);
  fireEvent.click(screen.getByTitle('Redo'));
  expect(partFrom(readState().bodyParts, manualTarget.id).position.x).toBe(25);
  const finalSaved = await waitForSavedPosition(manualTarget.id, 25, 'mm');
  expect(finalSaved.bodyParts.map(part => part.id)).toEqual([manualTarget.id, manualSibling.id]);
  expect(partFrom(finalSaved.bodyParts as unknown as Array<Record<string, any>>, manualTarget.id))
    .toMatchObject({ id: manualTarget.id, lengthUnit: 'mm', position: { x: 25, y: 0, z: 0 } });

  firstMount.unmount();
  const reopenedMount = mountProject();
  const reopened = readState();
  expect(partFrom(reopened.bodyParts, manualTarget.id))
    .toMatchObject({ id: manualTarget.id, lengthUnit: 'mm', position: { x: 25, y: 0, z: 0 } });
  expect(partFrom(reopened.bodyParts, manualSibling.id))
    .toMatchObject({ id: manualSibling.id, lengthUnit: 'mm', position: manualSibling.position });
  console.info('1.007 manual-mm control:', JSON.stringify({
    sha: process.env.SZM_1_007_SHA ?? 'set SZM_1_007_SHA to label the tested commit',
    inspectorMm: [50, 25],
    expectedNetStoredMm: 25,
    measuredSavedMm: partFrom(finalSaved.bodyParts as unknown as Array<Record<string, any>>, manualTarget.id).position.x,
    measuredReopenedMm: partFrom(reopened.bodyParts, manualTarget.id).position.x,
    siblingMm: partFrom(reopened.bodyParts, manualSibling.id).position.x,
  }));
  reopenedMount.unmount();
});
