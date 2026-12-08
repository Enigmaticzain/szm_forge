// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ComponentLibraryPanel } from './ComponentLibraryPanel';

vi.mock('../viewport/ViewportGuard', () => ({
  ViewportGuard: () => null,
}));

afterEach(cleanup);

describe('ComponentLibraryPanel', () => {
  it('filters the bundled models by category and search', () => {
    render(<ComponentLibraryPanel onAdd={vi.fn()} />);
    expect(screen.getAllByText('L-Bracket').length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole('button', { name: /ROBOTICS/i }));
    expect(screen.getAllByText('KUKA LBR iiwa 7 R800').length).toBeGreaterThan(0);
    expect(screen.queryByText('L-Bracket')).not.toBeInTheDocument();
    fireEvent.change(screen.getByRole('textbox', { name: 'Search 3D components' }), {
      target: { value: 'husky' },
    });
    expect(screen.getAllByText('Clearpath Husky UGV').length).toBeGreaterThan(0);
    expect(screen.queryByText('KUKA LBR iiwa 7 R800')).not.toBeInTheDocument();
  });

  it('adds the selected real model and shows provenance', () => {
    const onAdd = vi.fn();
    render(<ComponentLibraryPanel onAdd={onAdd} />);
    fireEvent.click(screen.getByRole('button', { name: 'Add Mounting Flange to scene' }));
    expect(onAdd).toHaveBeenCalledWith(expect.objectContaining({ id: 'asset-flange', format: 'stl' }));
    expect(screen.getByText(/SOURCE:/)).toBeInTheDocument();
    expect(screen.getByText(/SHA-256:/)).toBeInTheDocument();
  });

  it('exposes attributed KiCad electronics and searches their designations', () => {
    const onAdd = vi.fn();
    render(<ComponentLibraryPanel onAdd={onAdd} />);
    fireEvent.click(screen.getByRole('button', { name: /ELECTRONICS/i }));
    fireEvent.change(screen.getByRole('textbox', { name: 'Search 3D components' }), {
      target: { value: 'USB4105' },
    });
    expect(screen.getAllByText('USB-C Receptacle — GCT USB4105').length).toBeGreaterThan(0);
    expect(screen.getByText(/DATASET: codepawl\/kicad-3d-glb/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'View license' })).toHaveAttribute('href', '/models/workshop/licenses/kicad-LICENSE.md');
    expect(screen.getByRole('link', { name: 'View attribution' })).toHaveAttribute('href', '/models/workshop/licenses/kicad-DATASET-NOTICE.md');
    fireEvent.click(screen.getByRole('button', { name: 'Add USB-C Receptacle — GCT USB4105 to scene' }));
    expect(onAdd).toHaveBeenCalledWith(expect.objectContaining({
      id: 'asset-kicad-usb-c-gct-usb4105',
      category: 'electronics',
      units: 'mm',
    }));
  });
});
