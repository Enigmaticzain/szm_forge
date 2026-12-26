// @vitest-environment jsdom
/**
 * 12.004 — LibraryShelf unit proofs (owned synthetic fixture, no payloads).
 *
 * The fetcher is the registry boundary (`/api/assets/*`); the fixture below
 * is the owned synthetic catalogue row pair: one stageable bearing-like
 * asset and one restricted asset whose stage must never reach the model.
 * Proofs: find by source text, inspect the credited preview (declared
 * fields, transfer size), insert twice with one stable source identity
 * and distinct occurrence ids, undo pops the last insertion, and a denied
 * entry cannot be inserted (button disabled; a refused stage inserts
 * nothing and reports the reason).
 */
import { render, screen, fireEvent, cleanup, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, it, expect, afterEach, vi } from 'vitest';
import { LibraryShelf, type LibraryInsertRequest } from './LibraryShelf';

const BEARING = {
  provider: 'owned-fixture',
  package_id: 'BRG-6204',
  revision: 'synthetic-1',
  path: 'fixtures/bearing-6204.usd',
  sha256: 'a'.repeat(64),
  status: 'complete',
  availability: { available: true, detail: 'offline fixture present' },
  required_bytes: { files: [{ path: 'fixtures/bearing-6204.usd', bytes: 62 }], total_bytes: 62 },
  missing_dependencies: [],
  restrictions: { export: 'allowed' },
  eligible: { view: true, export: true },
  stageable: true,
  stage_reason: null,
  diagnostics: [],
};

const RESTRICTED = {
  ...BEARING,
  package_id: 'RESTRICTED-9000',
  path: 'fixtures/restricted-9000.usd',
  sha256: 'b'.repeat(64),
  status: 'blocked',
  eligible: { view: false, export: false },
  stageable: false,
  stage_reason: 'redistribution denied by source rights',
};

const ASSET_RECORD = {
  provider: BEARING.provider,
  package_id: BEARING.package_id,
  revision: BEARING.revision,
  path: BEARING.path,
  sha256: BEARING.sha256,
  dependencies: [],
  source: { metres_per_unit: 1, up: 'Z', hand: 'right' },
  occurrences: [],
  properties: {},
  rights: { view: 'allowed', modify: 'allowed', export: 'allowed', redistribute: 'allowed', train: 'allowed' },
  eligible: { preview: true, collision: false, dynamics: false, manufacture: false, display: true },
  diagnostics: [],
};

function makeFetcher(stageErrorFor?: string, incompleteStage = false) {
  return vi.fn(async (path: string, body?: unknown) => {
    if (path === '/api/assets/providers') return { providers: [{ name: 'owned-fixture' }] };
    if (path === '/api/assets/query') {
      const text = (body as { text?: string })?.text ?? '';
      const all = [
        { provider: 'owned-fixture', package_id: 'BRG-6204', path: BEARING.path, format: '.usd', bytes: 62, available: true },
        { provider: 'owned-fixture', package_id: 'RESTRICTED-9000', path: RESTRICTED.path, format: '.usd', bytes: 10, available: true },
      ];
      return { entries: text ? all.filter(r => r.package_id.toLowerCase().includes(text.toLowerCase())) : all };
    }
    if (path === '/api/assets/inspect') {
      const p = (body as { path: string }).path;
      return p === RESTRICTED.path ? RESTRICTED : BEARING;
    }
    if (path === '/api/assets/stage') {
      const p = (body as { path: string }).path;
      if (p === stageErrorFor) throw new Error('stage refused: hash mismatch');
      return incompleteStage
        ? { receipt_id: 'rcpt-1', status: 'complete', package_id: 'BRG-6204' }
        : { receipt_id: 'rcpt-1', status: 'complete', package_id: 'BRG-6204', asset_record: ASSET_RECORD };
    }
    throw new Error(`unexpected fetch ${path}`);
  });
}

afterEach(() => cleanup());

describe('LibraryShelf (12.004)', () => {
  it('finds a bearing by source, previews declared fields, inserts twice with distinct occurrence ids, and undoes', async () => {
    const inserts: LibraryInsertRequest[] = [];
    const undone: string[] = [];
    render(
      <LibraryShelf
        fetcher={makeFetcher()}
        canUndo
        onInsert={r => inserts.push(r)}
        onUndoInsert={id => undone.push(id)}
      />,
    );

    fireEvent.change(screen.getByLabelText('Search assets'), { target: { value: 'BRG' } });
    fireEvent.click(screen.getByRole('button', { name: 'Search' }));
    const row = await screen.findByRole('button', { name: /BRG-6204/ });
    fireEvent.click(row);

    // Credited preview: declared identity, hash, transfer size; scale is
    // honestly "not declared" rather than inferred.
    expect(await screen.findByText('owned-fixture:BRG-6204@synthetic-1')).toBeTruthy();
    expect(screen.getByText(/62 bytes/)).toBeTruthy();
    expect(screen.getByText('not declared by provider')).toBeTruthy();

    const insert = screen.getByRole('button', { name: 'Insert into project' });
    fireEvent.click(insert);
    await waitFor(() => expect(inserts).toHaveLength(1));
    fireEvent.click(insert);
    await waitFor(() => expect(inserts).toHaveLength(2));

    expect(inserts[0].sourceId).toBe('owned-fixture:BRG-6204@synthetic-1');
    expect(inserts[1].sourceId).toBe(inserts[0].sourceId);
    expect(inserts[0].occurrenceId).not.toBe(inserts[1].occurrenceId);
    expect(inserts[0].position.x).not.toBe(inserts[1].position.x);
    expect(inserts[0].receiptId).toBe('rcpt-1');
    expect(inserts[0].assetRecord).toEqual(ASSET_RECORD);

    fireEvent.click(screen.getByRole('button', { name: 'Undo last insertion' }));
    expect(undone).toEqual([inserts[1].occurrenceId]);
  });

  it('a denied entry cannot be inserted and never mutates the model', async () => {
    const onInsert = vi.fn();
    render(<LibraryShelf fetcher={makeFetcher()} onInsert={onInsert} />);
    fireEvent.click(screen.getByRole('button', { name: 'Search' }));
    fireEvent.click(await screen.findByRole('button', { name: /RESTRICTED-9000/ }));
    expect(await screen.findByText(/Cannot be inserted: redistribution denied/)).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Insert into project' })).toBeDisabled();
    expect(onInsert).not.toHaveBeenCalled();
  });

  it('a refused stage inserts nothing and reports the reason', async () => {
    const onInsert = vi.fn();
    render(<LibraryShelf fetcher={makeFetcher(BEARING.path)} onInsert={onInsert} />);
    fireEvent.click(screen.getByRole('button', { name: 'Search' }));
    fireEvent.click(await screen.findByRole('button', { name: /BRG-6204/ }));
    fireEvent.click(await screen.findByRole('button', { name: 'Insert into project' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('stage refused: hash mismatch');
    expect(onInsert).not.toHaveBeenCalled();
  });

  it('refuses a complete receipt without its normalized record and reserves restored IDs', async () => {
    const onInsert = vi.fn();
    const { rerender } = render(
      <LibraryShelf
        fetcher={makeFetcher(undefined, true)}
        existingOccurrenceIds={['owned-fixture:BRG-6204@synthetic-1#1']}
        onInsert={onInsert}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Search' }));
    fireEvent.click(await screen.findByRole('button', { name: /BRG-6204/ }));
    fireEvent.click(await screen.findByRole('button', { name: 'Insert into project' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('incomplete staged receipt');
    expect(onInsert).not.toHaveBeenCalled();

    rerender(
      <LibraryShelf
        fetcher={makeFetcher()}
        existingOccurrenceIds={['owned-fixture:BRG-6204@synthetic-1#1']}
        onInsert={onInsert}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Insert into project' }));
    await waitFor(() => expect(onInsert).toHaveBeenCalledTimes(1));
    expect(onInsert.mock.calls[0][0].occurrenceId).toBe('owned-fixture:BRG-6204@synthetic-1#2');
  });
});
