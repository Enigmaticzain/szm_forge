// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, describe, expect, it, vi } from 'vitest';
import ownedFixture from '../../../../docs/reports/13.003/owned_fixture.json';
import { createAssetRefsProject, decodeAssetRecord } from '../../offline/assetRefs';
import { ProjectTransferPreview, type ServiceTransferPreview } from './ProjectTransferPreview';

const record = decodeAssetRecord(ownedFixture);
const project = createAssetRefsProject([{ id: record.package_id, record }]);
const preview: ServiceTransferPreview = {
  contractVersion: 1,
  action: 'redistribute',
  bundleable: false,
  assets: [{ asset_id: record.package_id, package_id: record.package_id, receipt_id: 'a'.repeat(32), status: 'complete', bundleable: false }],
  items: [{
    asset_id: record.package_id,
    package_id: record.package_id,
    path: 'tests/fixtures/asset_permissions/owned_texture.txt',
    kind: 'texture',
    permission: 'denied',
    bundled: false,
    referenced: true,
    reason: 'redistribute permission is denied',
  }],
  placeholders: [{
    asset_id: record.package_id,
    name: 'tests/fixtures/asset_permissions/owned_texture.txt',
    item_path: 'tests/fixtures/asset_permissions/owned_texture.txt',
    occurrence_id: 'occ-owned-cube',
    pose: { translation_m: [0.1, 0, 0], rotation_xyzw: [0, 0, 0, 1], scale: [1, 1, 1] },
    reason: 'redistribute permission is denied',
  }],
  diagnostics: [],
};

afterEach(() => cleanup());

describe('ProjectTransferPreview', () => {
  it('calls the real service boundary and renders bundled/referenced rows and poses', async () => {
    const fetcher = vi.fn().mockResolvedValue(preview);
    render(<ProjectTransferPreview project={project} fetcher={fetcher} />);
    fireEvent.click(screen.getByRole('button', { name: 'Preview project transfer' }));
    expect(await screen.findByLabelText('Transfer items')).toHaveTextContent('referenced');
    expect(screen.getByLabelText('Transfer items')).toHaveTextContent('redistribute permission is denied');
    expect(screen.getByLabelText('Transfer placeholders')).toHaveTextContent('0.1');
    expect(fetcher).toHaveBeenCalledWith('/api/assets/transfer-preview', {
      project: { assetRefs: project },
      action: 'redistribute',
    });
  });

  it('retains the last good preview when a refresh fails', async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(preview).mockRejectedValueOnce(new Error('service offline'));
    render(<ProjectTransferPreview project={project} fetcher={fetcher} />);
    const button = screen.getByRole('button', { name: 'Preview project transfer' });
    fireEvent.click(button);
    expect(await screen.findByLabelText('Transfer items')).toBeTruthy();
    fireEvent.click(button);
    expect(await screen.findByRole('alert')).toHaveTextContent('service offline');
    expect(screen.getByLabelText('Transfer items')).toHaveTextContent('referenced');
  });

  it('rejects a malformed success payload instead of rendering it', async () => {
    const fetcher = vi.fn().mockResolvedValue({ contractVersion: 1 });
    render(<ProjectTransferPreview project={project} fetcher={fetcher} />);
    fireEvent.click(screen.getByRole('button', { name: 'Preview project transfer' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('invalid transfer preview');
  });

  it('does not offer a preview without staged asset references', () => {
    const fetcher = vi.fn();
    render(<ProjectTransferPreview project={{ ...project, assets: [] }} fetcher={fetcher} />);
    expect(screen.getByRole('button', { name: 'Preview project transfer' })).toBeDisabled();
    expect(fetcher).not.toHaveBeenCalled();
  });
});

it('discards a successful preview returned after another placement was committed', async () => {
  let complete!: (value: ServiceTransferPreview) => void;
  const fetcher = () => new Promise<ServiceTransferPreview>(resolve => { complete = resolve; });
  const { rerender } = render(<ProjectTransferPreview project={project} fetcher={fetcher} />);
  fireEvent.click(screen.getByRole('button', { name: 'Preview project transfer' }));
  const moved = structuredClone(project);
  moved.assets[0].occurrences[0].translation_m[0] += 0.1;
  rerender(<ProjectTransferPreview project={moved} fetcher={fetcher} />);
  await act(async () => complete(preview));
  expect(screen.queryByLabelText('Transfer items')).toBeNull();
});
