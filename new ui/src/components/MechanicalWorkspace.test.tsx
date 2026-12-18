// @vitest-environment jsdom
import React from 'react';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MechanicalWorkspace } from './MechanicalWorkspace';
import { ForgeStoreProvider } from '../store/ForgeStoreContext';
import { ProjectProvider, useProject } from '../store/ProjectContext';

function stripSavedAt(raw: string): string {
  const parsed = JSON.parse(raw) as Record<string, unknown>;
  delete parsed.savedAt;
  return JSON.stringify(parsed);
}

interface ProjectHandle {
  exportProjectFile: () => string;
  openProjectFile: (raw: string) => void;
  getStudy: () => ReturnType<typeof useProject>['gearboxStudy'];
}

function renderWorkspace(): { handle: ProjectHandle; unmount: () => void } {
  const current: { ctx: ReturnType<typeof useProject> | null } = { ctx: null };
  const Probe: React.FC = () => {
    current.ctx = useProject();
    return null;
  };
  const { unmount } = render(
    <ForgeStoreProvider>
      <ProjectProvider>
        <Probe />
        <MechanicalWorkspace />
      </ProjectProvider>
    </ForgeStoreProvider>,
  );
  return {
    unmount,
    handle: {
      exportProjectFile: () => current.ctx!.exportProjectFile(),
      openProjectFile: (raw: string) => current.ctx!.openProjectFile(raw),
      getStudy: () => current.ctx!.gearboxStudy,
    },
  };
}

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = window.matchMedia || function() {
    return {
      matches: false,
      addListener: function() {},
      removeListener: function() {},
      addEventListener: function() {},
      removeEventListener: function() {},
      dispatchEvent: function() { return false; },
    };
  };
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('MechanicalWorkspace Integration', () => {
  it('renders the interactive isometric mechanical assembly viewer', () => {
    render(
      <ForgeStoreProvider>
        <ProjectProvider>
          <MechanicalWorkspace />
        </ProjectProvider>
      </ForgeStoreProvider>
    );

    expect(screen.getByRole('button', { name: 'Import scene component' })).toBeInTheDocument();
    expect(screen.getByLabelText('Output speed', { exact: true })).toHaveTextContent('240 RPM');
    expect(screen.getAllByText(/COMPOUND GEAR TRAIN/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Fig 1/i)).toBeInTheDocument();
    expect(screen.getByText('FURNITURE WORKSHOP')).toBeInTheDocument();
  });

  it('compares G4 = 48 vs 32 transiently, supports pause/reset/cancel, and preserves the saved fingerprint', () => {
    const { handle } = renderWorkspace();

    // Save the stock 48T study as revision 1
    fireEvent.click(screen.getByRole('button', { name: 'Add study to project' }));
    expect(screen.getByText('Study revision 1')).toBeInTheDocument();
    const beforeFingerprint = stripSavedAt(handle.exportProjectFile());

    // Enter comparison mode
    fireEvent.click(screen.getByRole('button', { name: 'Compare ratio' }));
    expect(screen.getByText(/Base rev 1/i)).toBeInTheDocument();
    expect(screen.getByLabelText('Output gear teeth (G4)')).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Apply preview' })).toBeDisabled();
    expect(screen.getByText(/Kinematic display only/i)).toBeInTheDocument();
    expect(screen.getByText(/no tooth strength/i)).toBeInTheDocument();

    // Preview G4 = 32 at 1440 RPM
    const previewInput = screen.getByLabelText('Preview output teeth (G4)');
    fireEvent.change(previewInput, { target: { value: '32' } });

    expect(screen.getByLabelText('Baseline reduction')).toHaveTextContent('6:1');
    expect(screen.getByLabelText('Preview reduction')).toHaveTextContent('4:1');
    expect(screen.getByLabelText('Reduction delta')).toHaveTextContent('-2 (-33.3%)');
    expect(screen.getByLabelText('Preview input speed')).toHaveTextContent('+1,440 RPM');
    expect(screen.getByLabelText('Preview intermediate speed')).toHaveTextContent('-720 RPM (rev)');
    expect(screen.getByLabelText('Baseline output speed')).toHaveTextContent('+240 RPM');
    expect(screen.getByLabelText('Preview output speed')).toHaveTextContent('+360 RPM');
    expect(screen.getByLabelText('Output speed delta')).toHaveTextContent('+120 RPM (+50%)');
    expect(screen.getByLabelText('Center distance delta')).toHaveTextContent('-32 mm (-25%)');
    expect(screen.getByLabelText('Ideal torque delta')).toHaveTextContent('-20 N·m (-33.3%)');
    expect(screen.getByLabelText('Output torque delta')).toHaveTextContent('-19 N·m (-33.3%)');
    expect(screen.getByLabelText('Comparison fingerprint')).toHaveTextContent(
      'g1=20,g2=40,g3=16,g4_base=48,g4_cmp=32,m=4,rpm=1440,torque=10,eff=0.95',
    );

    // Viewer renders dashed baseline ghost overlay, signed direction badges, and tier-ordered gears
    expect(screen.getByLabelText('Pinned baseline reference')).toBeInTheDocument();
    expect(screen.getByText('BASE G4 · 48T')).toBeInTheDocument();
    expect(screen.getByText('S2 - REV')).toBeInTheDocument();
    const g2Node = screen.getByRole('button', { name: /Gear G2:/ });
    const g4Node = screen.getByRole('button', { name: /Gear G4: 32 teeth/ });
    expect(g2Node.compareDocumentPosition(g4Node) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    // Saved study remains completely untouched during transient preview
    expect(handle.getStudy()).toMatchObject({ outputTeeth: 48, revision: 1 });
    expect(stripSavedAt(handle.exportProjectFile())).toBe(beforeFingerprint);
    expect(screen.getByRole('button', { name: 'Apply preview' })).toBeEnabled();

    // Pause / Play synchronization between comparison controls and viewer toolbar
    fireEvent.click(screen.getByRole('button', { name: 'Play preview' }));
    expect(screen.getByRole('button', { name: 'Pause preview' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByTitle('Pause (Space)')).toHaveAttribute('aria-pressed', 'true');

    fireEvent.click(screen.getByRole('button', { name: 'Pause preview' }));
    expect(screen.getByRole('button', { name: 'Play preview' })).toHaveAttribute('aria-pressed', 'false');
    expect(screen.getByTitle('Play (Space)')).toHaveAttribute('aria-pressed', 'false');

    // Reset preview returns candidate to pinned 48T baseline without mutating study
    fireEvent.click(screen.getByRole('button', { name: 'Reset preview' }));
    expect(previewInput).toHaveValue(48);
    expect(screen.getByRole('button', { name: 'Apply preview' })).toBeDisabled();
    expect(screen.queryByLabelText('Pinned baseline reference')).not.toBeInTheDocument();
    expect(stripSavedAt(handle.exportProjectFile())).toBe(beforeFingerprint);

    // Enter 32 again, then Cancel and verify exact saved fingerprint parity
    fireEvent.change(previewInput, { target: { value: '32' } });
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByLabelText('Preview output teeth (G4)')).not.toBeInTheDocument();
    expect(screen.getByLabelText('Output speed', { exact: true })).toHaveTextContent('240 RPM');
    expect(screen.getByText('Study revision 1')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Gear G4: 48 teeth/ })).toBeInTheDocument();
    expect(stripSavedAt(handle.exportProjectFile())).toBe(beforeFingerprint);
  });

  it('disables apply, halts playback, and hides stale candidate deltas on invalid preview counts', () => {
    const rafCallbacks: FrameRequestCallback[] = [];
    const rafSpy = vi.spyOn(window, 'requestAnimationFrame').mockImplementation(cb => {
      rafCallbacks.push(cb);
      return rafCallbacks.length;
    });
    const cancelSpy = vi.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => {});

    const { handle } = renderWorkspace();
    fireEvent.click(screen.getByRole('button', { name: 'Add study to project' }));
    const beforeFingerprint = stripSavedAt(handle.exportProjectFile());

    fireEvent.click(screen.getByRole('button', { name: 'Compare ratio' }));
    const previewInput = screen.getByLabelText('Preview output teeth (G4)');
    fireEvent.change(previewInput, { target: { value: '32' } });

    // Start playing the valid 32T preview
    fireEvent.click(screen.getByRole('button', { name: 'Play preview' }));
    expect(screen.getByRole('button', { name: 'Pause preview' })).toHaveAttribute('aria-pressed', 'true');
    expect(rafSpy).toHaveBeenCalled();

    for (const invalid of ['15', '65', '20.5', '', '-4']) {
      rafSpy.mockClear();
      fireEvent.change(previewInput, { target: { value: invalid } });

      expect(previewInput).toHaveAttribute('aria-invalid', 'true');
      expect(screen.getByRole('button', { name: 'Apply preview' })).toBeDisabled();
      expect(screen.getByRole('button', { name: 'Play preview' })).toBeDisabled();
      expect(screen.getByRole('button', { name: 'Play preview' })).toHaveAttribute('aria-pressed', 'false');
      expect(screen.getByTitle(/invalid/i)).toBeDisabled();
      expect(screen.getByRole('alert')).toHaveTextContent(/whole output tooth count from 16 to 64/i);
      expect(screen.getByText(/Preview paused — .*Baseline unchanged/i)).toBeInTheDocument();

      // No stale 32T delta readouts or ghost overlay remain visible
      expect(screen.queryByLabelText('Preview reduction')).not.toBeInTheDocument();
      expect(screen.queryByLabelText('Preview output speed')).not.toBeInTheDocument();
      expect(screen.queryByLabelText('Pinned baseline reference')).not.toBeInTheDocument();

      // Viewer falls back to baseline 48T and Space cannot restart playback while invalid
      expect(screen.getByRole('button', { name: /Gear G4: 48 teeth/ })).toBeInTheDocument();
      fireEvent.keyDown(window, { key: ' ' });
      expect(screen.getByRole('button', { name: 'Play preview' })).toHaveAttribute('aria-pressed', 'false');
      expect(rafSpy).not.toHaveBeenCalled();

      // Saved study unchanged
      expect(stripSavedAt(handle.exportProjectFile())).toBe(beforeFingerprint);
    }

    expect(cancelSpy).toHaveBeenCalled();

    // Entering a valid count restores comparison but stays paused until explicitly resumed
    fireEvent.change(previewInput, { target: { value: '24' } });
    expect(previewInput).toHaveAttribute('aria-invalid', 'false');
    expect(screen.getByLabelText('Preview reduction')).toHaveTextContent('3:1');
    expect(screen.getByLabelText('Preview output speed')).toHaveTextContent('+480 RPM');
    expect(screen.getByRole('button', { name: 'Apply preview' })).toBeEnabled();
    expect(screen.getByRole('button', { name: 'Play preview' })).toBeEnabled();
    expect(screen.getByRole('button', { name: 'Play preview' })).toHaveAttribute('aria-pressed', 'false');
  });

  it('applies a previewed count through the existing study update and survives save/reopen', () => {
    const first = renderWorkspace();
    fireEvent.click(screen.getByRole('button', { name: 'Add study to project' }));
    const originalId = first.handle.getStudy()!.id;

    fireEvent.click(screen.getByRole('button', { name: 'Compare ratio' }));
    fireEvent.change(screen.getByLabelText('Preview output teeth (G4)'), { target: { value: '32' } });
    fireEvent.click(screen.getByRole('button', { name: 'Apply preview' }));

    expect(screen.getByText('Study revision 2')).toBeInTheDocument();
    expect(screen.getByLabelText('Output speed', { exact: true })).toHaveTextContent('360 RPM');
    expect(screen.getByLabelText('Output gear teeth (G4)')).toHaveValue(32);
    expect(first.handle.getStudy()).toMatchObject({ id: originalId, revision: 2, outputTeeth: 32, inputRpm: 1440 });

    const savedFile = first.handle.exportProjectFile();
    first.unmount();

    // Reopen in a completely clean profile/provider
    localStorage.clear();
    const reopened = renderWorkspace();
    expect(reopened.handle.getStudy()).toBeUndefined();
    act(() => {
      reopened.handle.openProjectFile(savedFile);
    });

    expect(screen.getByText('Study revision 2')).toBeInTheDocument();
    expect(screen.getByLabelText('Output speed', { exact: true })).toHaveTextContent('360 RPM');
    expect(screen.getByLabelText('Output gear teeth (G4)')).toHaveValue(32);
    expect(screen.getByRole('button', { name: /Gear G4: 32 teeth/ })).toBeInTheDocument();
    expect(reopened.handle.getStudy()).toMatchObject({ id: originalId, revision: 2, outputTeeth: 32 });
  });

  it('keeps an unsaved project free of gearboxStudy when comparison is cancelled', () => {
    const { handle } = renderWorkspace();
    expect(handle.getStudy()).toBeUndefined();

    fireEvent.click(screen.getByRole('button', { name: 'Compare ratio' }));
    expect(screen.getByText(/Base unsaved/i)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Preview output teeth (G4)'), { target: { value: '32' } });
    expect(handle.getStudy()).toBeUndefined();

    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(handle.getStudy()).toBeUndefined();
    expect(JSON.parse(handle.exportProjectFile()).gearboxStudy).toBeUndefined();
  });

  it('exits comparison and hydrates when a different project file is opened while comparing', () => {
    const first = renderWorkspace();
    fireEvent.change(screen.getByLabelText('Output gear teeth (G4)'), { target: { value: '24' } });
    const file24 = first.handle.exportProjectFile();
    first.unmount();

    localStorage.clear();
    const second = renderWorkspace();
    fireEvent.click(screen.getByRole('button', { name: 'Add study to project' }));
    fireEvent.click(screen.getByRole('button', { name: 'Compare ratio' }));
    fireEvent.change(screen.getByLabelText('Preview output teeth (G4)'), { target: { value: '32' } });

    act(() => {
      second.handle.openProjectFile(file24);
    });

    expect(screen.queryByLabelText('Preview output teeth (G4)')).not.toBeInTheDocument();
    expect(screen.getByLabelText('Output gear teeth (G4)')).toHaveValue(24);
    expect(screen.getByLabelText('Output speed', { exact: true })).toHaveTextContent('480 RPM');
  });

  it('supports zero-RPM comparison without enabling playback and shows shaft direction on inspection', () => {
    renderWorkspace();
    fireEvent.change(screen.getByLabelText('Input speed (RPM)'), { target: { value: '0' } });
    fireEvent.click(screen.getByRole('button', { name: 'Compare ratio' }));
    fireEvent.change(screen.getByLabelText('Preview output teeth (G4)'), { target: { value: '32' } });

    expect(screen.getByLabelText('Preview reduction')).toHaveTextContent('4:1');
    expect(screen.getByLabelText('Preview intermediate speed')).toHaveTextContent('0 RPM (rev)');
    expect(screen.getByLabelText('Output speed delta')).toHaveTextContent('0 RPM');
    expect(screen.getByRole('button', { name: 'Play preview' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Apply preview' })).toBeEnabled();

    // Inspect G2 (intermediate shaft, reversed) and G4 (output shaft, same direction)
    fireEvent.click(screen.getByRole('button', { name: /Gear G2:/ }));
    expect(screen.getByText('Reversed (-)')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Gear G4:/ }));
    expect(screen.getByText('Same as input (+)')).toBeInTheDocument();
  });

  it('keeps the existing direct-edit gearbox workflow intact when not comparing', () => {
    const { handle } = renderWorkspace();
    fireEvent.change(screen.getByLabelText('Output gear teeth (G4)'), { target: { value: '32' } });
    expect(screen.getByLabelText('Reduction', { exact: true })).toHaveTextContent('4:1');
    expect(screen.getByLabelText('Output speed', { exact: true })).toHaveTextContent('360 RPM');
    expect(screen.getByRole('button', { name: /Gear G4/ })).toBeInTheDocument();
    expect(screen.getByTitle('Play (Space)')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Input speed (RPM)'), { target: { value: '720' } });
    expect(screen.getByText('OUTPUT: 180.0 RPM', { exact: true })).toBeInTheDocument();
    expect(screen.getByText('Study revision 2')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Assumed efficiency (%)'), { target: { value: '101' } });
    expect(screen.getByRole('alert')).toHaveTextContent(/between 0 and 100%/i);
    expect(screen.getByText('Operating speed unavailable', { exact: true })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Compare ratio' })).toBeDisabled();

    fireEvent.change(screen.getByLabelText('Assumed efficiency (%)'), { target: { value: '95' } });
    expect(screen.getByText('Study revision 2')).toBeInTheDocument();
    expect(handle.getStudy()).toMatchObject({ outputTeeth: 32, inputRpm: 720, revision: 2 });

    fireEvent.click(screen.getByRole('button', { name: /^Reset$/ }));
    expect(screen.getByLabelText('Output speed', { exact: true })).toHaveTextContent('240 RPM');
  });
});
