// @vitest-environment jsdom
/**
 * UI-path regression for assignment 006: the sketch workspace receives a DXF
 * profile through the real handoff (ProjectContext.enqueueSketchImport) and must
 * draw it at its physical size, with the unit decision visible.
 */
import React from 'react';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { SketchEditor } from './SketchEditor';
import { ProjectProvider, useProject } from '../../store/ProjectContext';
import { SessionEventProvider } from '../../store/SessionEventContext';
import {
  prepareDxfSketchImport,
  sketchImportPayloadFrom,
  type DxfSketchImport,
} from '../../offline/dxfSketchImport';

const FIXTURES = join(__dirname, '..', '..', '..', 'tests', 'fixtures', 'dxf');
const load = (name: string) => new Uint8Array(readFileSync(join(FIXTURES, name)));

function ready(name: string, units?: Parameters<typeof prepareDxfSketchImport>[2]): Extract<DxfSketchImport, { status: 'ready' }> {
  const prepared = prepareDxfSketchImport(load(name), name, units);
  if (prepared.status !== 'ready') throw new Error(`expected ready import for ${name}, got ${prepared.status}`);
  return prepared;
}

/** Pushes an import into the store once, the way ModernApp does. */
const ImportProbe: React.FC<{ prepared: Extract<DxfSketchImport, { status: 'ready' }> }> = ({ prepared }) => {
  const { enqueueSketchImport } = useProject();
  const pushed = React.useRef(false);
  // One-shot: ModernApp enqueues exactly once per chosen file.
  if (!pushed.current) {
    pushed.current = true;
    enqueueSketchImport(sketchImportPayloadFrom(prepared));
  }
  return <SketchEditor />;
};

function renderImport(prepared: Extract<DxfSketchImport, { status: 'ready' }>) {
  return render(
    <SessionEventProvider>
      <ProjectProvider>
        <ImportProbe prepared={prepared} />
      </ProjectProvider>
    </SessionEventProvider>,
  );
}

beforeEach(() => localStorage.clear());
afterEach(() => {
  cleanup();
  localStorage.clear();
});

describe('SketchEditor DXF handoff at physical scale', () => {
  it('draws a 100 mm square as four 200-pixel (100 mm) edges', async () => {
    const prepared = ready('square-100mm.dxf');
    const { container } = renderImport(prepared);
    await waitFor(() => {
      expect(container.querySelectorAll('line[stroke="#00d4ff"]').length).toBe(4);
    });
    // 2 content pixels per millimetre ⇒ 100 mm edge = 200 px
    const svgLines = [...container.querySelectorAll('line[stroke="#00d4ff"]')];
    const lengths = svgLines.map(line => {
      const x1 = Number(line.getAttribute('x1'));
      const y1 = Number(line.getAttribute('y1'));
      const x2 = Number(line.getAttribute('x2'));
      const y2 = Number(line.getAttribute('y2'));
      return Math.hypot(x2 - x1, y2 - y1);
    }).sort((a, b) => a - b);
    expect(lengths).toHaveLength(4);
    // three edges are exactly 200 px; the closing edge is asserted by the
    // geometry tests (SVG rounding can be sub-pixel)
    for (const length of lengths) expect(length).toBeGreaterThanOrEqual(199.9);
    for (const length of lengths) expect(length).toBeLessThanOrEqual(200.1);
  });

  it('draws a 10 mm square as ~20-pixel edges, clearly distinct from the 100 mm case', async () => {
    const prepared = ready('square-10mm.dxf');
    const { container } = renderImport(prepared);
    await waitFor(() => {
      expect(container.querySelectorAll('line[stroke="#00d4ff"]').length).toBe(4);
    });
    const svgLines = [...container.querySelectorAll('line[stroke="#00d4ff"]')];
    for (const line of svgLines) {
      const length = Math.hypot(
        Number(line.getAttribute('x2')) - Number(line.getAttribute('x1')),
        Number(line.getAttribute('y2')) - Number(line.getAttribute('y1')),
      );
      expect(length).toBeCloseTo(20, 3);
    }
  });

  it('records the unit decision and physical size in the sketch status bar', async () => {
    const prepared = ready('square-1inch.dxf');
    renderImport(prepared);
    await waitFor(() => {
      expect(screen.getByTestId('sketch-units')).toHaveTextContent('Units: mm');
    });
    const record = screen.getByTestId('sketch-import-record');
    expect(record).toHaveTextContent('square-1inch.dxf');
    expect(record).toHaveTextContent('25.4 × 25.4 mm');
    expect(record.textContent ?? '').not.toMatch(/unit assumed/);
  });

  it('visibly marks an assumed unit', async () => {
    const prepared = ready('square-1inch-unitless.dxf', { unknownUnits: 'assume-mm' });
    renderImport(prepared);
    await waitFor(() => {
      expect(screen.getByTestId('sketch-import-record')).toHaveTextContent('unit assumed');
    });
  });

  it('fits the camera to the import instead of resizing the geometry', async () => {
    const prepared = ready('square-100mm.dxf');
    const { container } = renderImport(prepared);
    await waitFor(() => {
      expect(container.querySelectorAll('line[stroke="#00d4ff"]').length).toBe(4);
    });
    const svg = container.querySelector('svg.w-full.h-full')!;
    expect(svg).not.toBeNull();
    const raw = svg.getAttribute('viewBox') ?? '';
    const [vx, vy, vw, vh] = raw.split(/\s+/).map(Number);
    expect([vx, vy, vw, vh].every(Number.isFinite)).toBe(true);
    // 100 mm of content = 200 px; the camera covers slightly more for the margin
    expect(vw).toBeGreaterThan(200);
    expect(vw).toBeLessThan(400);
    expect(vh).toBeGreaterThan(200);
  });
});
