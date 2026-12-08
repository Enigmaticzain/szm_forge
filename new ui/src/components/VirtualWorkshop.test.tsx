// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { VirtualWorkshop } from './VirtualWorkshop';

const mocks = vi.hoisted(() => ({
  showToast: vi.fn(),
  addEvent: vi.fn(),
}));

vi.mock('../store/ForgeStoreContext', () => ({
  useForgeStore: () => ({
    showToast: mocks.showToast,
    setWorkspace: vi.fn(),
    workspace: 'virtual-workshop',
  }),
}));

vi.mock('../store/SessionEventContext', () => ({
  useSessionEvents: () => ({ addEvent: mocks.addEvent }),
}));

// The real viewport needs WebGL; replace it with a stub so the surrounding
// workspace logic is exercised without a GPU.
vi.mock('./VirtualWorkshopViewport', () => ({
  VirtualWorkshopViewport: () => <div data-testid="vw-viewport" />,
}));

vi.mock('../services/virtualWorkshopApi', async importOriginal => {
  const actual = await importOriginal<typeof import('../services/virtualWorkshopApi')>();
  return {
    ...actual,
    probeXRSupport: vi.fn(async () => ({ webxr: false, vr: false, ar: false })),
    syncSessionToBackend: vi.fn(async () => ({ ok: false, engine: 'offline' })),
  };
});

beforeEach(() => {
  localStorage.clear();
  mocks.showToast.mockReset();
  mocks.addEvent.mockReset();
});

afterEach(cleanup);

describe('VirtualWorkshop workspace', () => {
  it('starts empty and loads a starter layout on demand', () => {
    render(<VirtualWorkshop />);
    expect(screen.getByRole('button', { name: /STARTER LAYOUT/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /STARTER LAYOUT/i }));
    expect(screen.getByText(/8 ITEMS/)).toBeInTheDocument();
    // The store room remains available after layout load.
    expect(screen.getByText(/OFFLINE STORE ROOM/)).toBeInTheDocument();
  });

  it('issues catalogue items into the workshop', () => {
    render(<VirtualWorkshop />);
    const addButtons = screen.getAllByRole('button', { name: 'ADD' });
    expect(addButtons.length).toBeGreaterThan(1);
    fireEvent.click(addButtons[0]);
    expect(screen.getByText(/1 ITEMS/)).toBeInTheDocument();
  });

  it('exposes real 3D components under categorized store-room families', () => {
    render(<VirtualWorkshop />);
    fireEvent.click(screen.getByRole('button', { name: /COMPONENTS/i }));
    expect(screen.getByText('L-Bracket')).toBeInTheDocument();
    expect(screen.getByText('KUKA LBR iiwa 7 R800')).toBeInTheDocument();
    expect(screen.getAllByText(/3D (STL|GLB)/).length).toBeGreaterThan(5);

    fireEvent.click(screen.getByRole('button', { name: /POWER TRANSMISSION/i }));
    expect(screen.getByText('Mounting Flange')).toBeInTheDocument();
    expect(screen.getByText('Spur Gear')).toBeInTheDocument();
    expect(screen.queryByText('L-Bracket')).not.toBeInTheDocument();
  });

  it('exposes attributed KiCad electronics through workshop family filters', () => {
    render(<VirtualWorkshop />);
    fireEvent.click(screen.getByRole('button', { name: /COMPONENTS/i }));
    fireEvent.click(screen.getByRole('button', { name: /USB CONNECTORS/i }));
    expect(screen.getByText('USB-C Receptacle — GCT USB4105')).toBeInTheDocument();
    expect(screen.getByText('USB-A Receptacle — Molex 67643')).toBeInTheDocument();
    expect(screen.queryByText('L-Bracket')).not.toBeInTheDocument();
    fireEvent.change(screen.getByPlaceholderText('Search store room'), { target: { value: 'USB4105' } });
    fireEvent.click(screen.getByRole('button', { name: 'ADD' }));
    fireEvent.click(screen.getByRole('button', { name: /LAYOUT/i }));
    expect(screen.getByText(/USB-C Receptacle — GCT USB4105 #/)).toBeInTheDocument();
  });

  it('places and edits a parametric fastener in the workshop', async () => {
    render(<VirtualWorkshop />);
    fireEvent.click(screen.getByRole('button', { name: /COMPONENTS/i }));
    fireEvent.change(screen.getByPlaceholderText('Search store room'), { target: { value: 'Hex Bolt' } });
    fireEvent.click(screen.getByRole('button', { name: 'ADD' }));
    fireEvent.click(screen.getByRole('button', { name: /LAYOUT/i }));
    fireEvent.click(screen.getByText(/Hex Bolt #/));
    expect(screen.getByTestId('parametric-object-editor')).toBeInTheDocument();
    fireEvent.change(screen.getByRole('spinbutton', { name: 'Length under head' }), { target: { value: '50' } });
    await waitFor(() => {
      const saved = JSON.parse(localStorage.getItem('szm-virtual-workshop/v1')!);
      expect(saved.placed[0].parametric.values.length).toBe(50);
    });
  });

  it('runs a virtual acceptance test and reports a verdict', async () => {
    render(<VirtualWorkshop />);
    fireEvent.click(screen.getByRole('button', { name: /STARTER LAYOUT/i }));

    const combos = screen.getAllByRole('combobox');
    // [0] machine · [1] profile · [2] fault · [3] time scale
    fireEvent.change(combos[1], { target: { value: 'prof-runin' } });
    fireEvent.change(combos[3], { target: { value: '60' } });

    fireEvent.click(screen.getByRole('button', { name: /RUN TEST/i }));
    expect(screen.getByRole('button', { name: /ABORT/i })).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/PASS|FAIL/)).toBeInTheDocument();
    }, { timeout: 20000 });
  }, 25000);

  it('builds a custom machine from the store room builder', () => {
    render(<VirtualWorkshop />);
    fireEvent.click(screen.getByRole('button', { name: /BUILD MACHINE/i }));

    fireEvent.change(screen.getByRole('textbox', { name: 'Machine name' }), {
      target: { value: 'Test Bay Mill' },
    });
    fireEvent.click(screen.getByRole('button', { name: /CREATE MACHINE/i }));

    expect(screen.getByText('Test Bay Mill')).toBeInTheDocument();
    expect(screen.getByText(/1 BUILT/)).toBeInTheDocument();
  });

  it('warns honestly when no immersive hardware is available', async () => {
    render(<VirtualWorkshop />);
    await waitFor(() => {
      expect(mocks.showToast).toHaveBeenCalledWith(
        expect.stringContaining('No immersive headset detected'),
      );
    });
  });
});
