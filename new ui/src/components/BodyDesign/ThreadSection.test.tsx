// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  extractErrorMessage,
  formatMetricDesignation,
  measureSignedCrestShift,
  ThreadSection,
  type ThreadAxialSection,
} from './ThreadSection';

vi.mock('./InteractivePartEditor', () => ({
  InteractivePartEditor: () => <div data-testid="mock-part-editor" />,
}));

import { ComponentDesignView } from './ComponentDesignView';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function makeJsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => JSON.stringify(body),
  } as Response;
}

function buildSectionFixture(opts: {
  size: string;
  d: number;
  p: number;
  leftHand?: boolean;
  display?: 'helical' | 'simplified';
  fingerprint: string;
}): ThreadAxialSection {
  const { size, d, p, leftHand = false, display = 'helical', fingerprint } = opts;
  const rMaj = d / 2;
  const h = 0.6134 * p;
  const rMin = Number((rMaj - h).toFixed(6));
  const crestHalf = p / 16;
  const rootHalf = crestHalf + h * Math.tan(Math.PI / 6);
  const sign = leftHand ? -1 : 1;
  const zMin = 8.0;
  const zMax = Number((8.0 + 4 * p).toFixed(6));

  const makeHalf = (azDeg: number, rSign: number): { pts: [number, number][]; crests: number[] } => {
    if (display === 'simplified') {
      return {
        pts: [
          [zMin, rSign * rMaj],
          [zMax, rSign * rMaj],
        ],
        crests: [],
      };
    }
    const pts: [number, number][] = [];
    const crests: number[] = [];
    const kStart = Math.floor(zMin / p) - 1;
    const kEnd = Math.ceil(zMax / p) + 1;
    for (let k = kStart; k <= kEnd; k++) {
      const zc = (k + sign * (azDeg / 360)) * p;
      const tooth: [number, number][] = [
        [zc - rootHalf, rSign * rMin],
        [zc - crestHalf, rSign * rMaj],
        [zc + crestHalf, rSign * rMaj],
        [zc + rootHalf, rSign * rMin],
      ];
      if (tooth[0][0] >= zMin && tooth[3][0] <= zMax) {
        crests.push(Number(zc.toFixed(6)));
      }
      for (const [zv, rv] of tooth) {
        if (zv >= zMin && zv <= zMax) {
          pts.push([Number(zv.toFixed(6)), Number(rv.toFixed(6))]);
        }
      }
    }
    if (pts.length === 0 || pts[0][0] > zMin) pts.unshift([zMin, rSign * rMin]);
    if (pts[pts.length - 1][0] < zMax) pts.push([zMax, rSign * rMin]);
    return { pts, crests };
  };

  const zero = makeHalf(0, 1);
  const slices = [0, 45, 90, 180].map((angle) => {
    const up = makeHalf(angle, 1);
    const lo = makeHalf(angle + 180, -1);
    const spacings = up.crests.slice(1).map((z, i) => Number((z - up.crests[i]).toFixed(6)));
    const shift =
      display === 'helical' ? measureSignedCrestShift(zero.crests, up.crests, sign)?.deltaZ ?? null : null;
    const opp =
      display === 'helical' ? measureSignedCrestShift(up.crests, lo.crests, 1)?.deltaZ ?? null : null;
    return {
      angle_deg: angle,
      upper_azimuth_deg: angle,
      lower_azimuth_deg: (angle + 180) % 360,
      upper_mm: up.pts,
      lower_mm: lo.pts,
      measured: {
        major_diameter_mm: d,
        minor_diameter_mm: display === 'helical' ? Number((2 * rMin).toFixed(6)) : null,
        thread_depth_mm: display === 'helical' ? Number(h.toFixed(6)) : 0,
        pitch_mm: display === 'helical' && spacings.length > 0 ? p : null,
        profile_angle_deg: display === 'helical' ? 60.0 : null,
        crest_width_mm: display === 'helical' ? Number((p / 8).toFixed(6)) : null,
        root_width_mm: display === 'helical' ? Number((2 * rootHalf).toFixed(6)) : null,
        crest_count: up.crests.length,
        crest_z_mm: up.crests,
        crest_spacings_mm: spacings,
        opposite_crest_z_mm: lo.crests,
        opposite_side_offset_mm: opp,
        crest_shift_from_0deg_mm: shift,
      },
    };
  });

  const hTri = (Math.sqrt(3) / 2) * p;
  const d1 = Number((d - 1.25 * hTri).toFixed(6));
  const d2 = Number((d - 0.75 * hTri).toFixed(6));
  const d3 = Number((d - (17 / 12) * hTri).toFixed(6));
  const dMin = Number((2 * rMin).toFixed(6));

  return {
    schema: 'szm.thread-axial-section/1',
    fingerprint,
    representation: display === 'helical' ? 'helical_simplified' : 'simplified_envelope',
    simplified: true,
    source_generator: '_thread_profile + _helix_phase_sign',
    part_label: 'hex_bolt',
    disclaimers: [
      'Simplified flat-trapezoid thread representation derived from _thread_profile.',
      'No root fillet radius, tolerance class limits, fit verification, or load rating is claimed.',
    ],
    coordinates: {
      axial_axis: '+Z from z=0 toward head',
      radial_axis: '+R along phi',
      hand_convention: 'RH advances +Z with +theta',
      window_z_mm: [zMin, zMax],
      threaded_z_mm: [0, 22],
      generator_spt: 16,
      units: { length: 'mm', angle: 'deg' },
    },
    nominal: {
      designation: `M${d} × ${p}`,
      input_size: size,
      major_diameter_mm: d,
      pitch_mm: p,
      lead_mm: p,
      starts: 1,
      profile: 'iso',
      profile_angle_deg: 60,
      hand: leftHand ? 'left' : 'right',
      hand_sign: sign,
      length_mm: 40,
      threaded_length_mm: 22,
      clearance_mm: 0,
      display,
      iso_basic_pitch_diameter_mm: d2,
      iso_basic_minor_diameter_mm: d1,
    },
    measured: {
      ...slices[0].measured,
      crest_shift_0_to_90_mm: slices[2].measured.crest_shift_from_0deg_mm,
    },
    default_angle_deg: 0,
    slices,
    mesh_check:
      display === 'helical'
        ? {
            method: 'trimesh.intersections.mesh_plane',
            angles_deg: [0, 90],
            spt: 16,
            major_diameter_mm: d,
            minor_diameter_mm: dMin,
            pitch_mm: p,
            crest_z_0deg_mm: slices[0].measured.crest_z_mm,
            shift_0_to_90_mm: slices[2].measured.crest_shift_from_0deg_mm ?? null,
            note: 'Measured on triangulated display mesh.',
          }
        : null,
    reference_comparison: {
      project: 'cq_warehouse',
      symbol: 'IsoThread',
      revision: 'a57bb7a24762d367d66369f280a24c38a64e73dd',
      license: 'Apache-2.0',
      basis: 'ISO 68-1 basic external profile',
      reference_only: true,
      cq_h_triangle_mm: Number(hTri.toFixed(6)),
      cq_minor_diameter_d1_mm: d1,
      cq_minor_diameter_with_occt_offset_mm: Number((d1 - 0.002).toFixed(6)),
      cq_apex_width_mm: Number((p / 8).toFixed(6)),
      cq_root_width_mm: Number((0.75 * p).toFixed(6)),
      iso_external_minor_d3_mm: d3,
      delta_measured_minus_cq_d1_mm: display === 'helical' ? Number((dMin - d1).toFixed(6)) : null,
      delta_measured_minus_iso_d3_mm: display === 'helical' ? Number((dMin - d3).toFixed(6)) : null,
      explanation: 'Forge uses h = 0.6134*P flat-root proxy vs cq_warehouse d1.',
    },
  };
}

describe('ThreadSection helpers', () => {
  it('formats metric coarse and fine designations cleanly', () => {
    expect(formatMetricDesignation(8, 1.25)).toBe('M8');
    expect(formatMetricDesignation(8, 1.0)).toBe('M8x1');
    expect(formatMetricDesignation(8, 1.001)).toBe('M8x1.001');
    expect(formatMetricDesignation(10, 1.5)).toBe('M10');
    expect(formatMetricDesignation(10, 1.25)).toBe('M10x1.25');
  });

  it('extracts backend error messages across main and product response shapes', () => {
    expect(extractErrorMessage({ detail: 'unsupported metric pitch 1.001 mm for M8' }, 422)).toBe(
      'unsupported metric pitch 1.001 mm for M8',
    );
    expect(
      extractErrorMessage(
        { detail: { error: 'unsupported_option', message: "'M8x1.001' is not offered" } },
        422,
      ),
    ).toBe("'M8x1.001' is not offered");
    expect(extractErrorMessage({ detail: [{ msg: 'Input should be 1' }] }, 422)).toBe(
      'Input should be 1',
    );
    expect(extractErrorMessage(null, 503)).toBe('Request failed (HTTP 503)');
  });
});

describe('ThreadSection component', () => {
  it('renders M8x1.25 strictly from backend samples, separates nominal vs measured, and omits load ratings', async () => {
    const m8 = buildSectionFixture({ size: 'M8', d: 8, p: 1.25, fingerprint: 'a'.repeat(64) });
    const fetcher = vi.fn(async () =>
      makeJsonResponse({
        computed: {
          size: 'M8',
          proof_load_kN: 23.4,
          min_uts_load_kN: 29.3,
          thread_section: m8,
        },
        part_record: { revision: 'rev-5001-check' },
      }),
    );

    render(<ThreadSection fetcher={fetcher as unknown as typeof fetch} />);

    await waitFor(() => {
      expect(screen.getByTestId('thread-section-svg')).toBeTruthy();
    });

    expect(fetcher).toHaveBeenCalledTimes(1);
    const [url, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('/api/cad/standard-part');
    expect(JSON.parse(String(init.body))).toEqual({
      part: 'hex_bolt',
      params: { size: 'M8', length: 40, left_hand: false, display: 'helical', thread: 'partial' },
    });

    // Vertex count of primary polyline matches backend slice samples verbatim
    const upperPoly = screen.getByTestId('section-primary-upper');
    const renderedPairs = (upperPoly.getAttribute('points') ?? '').trim().split(/\s+/);
    expect(renderedPairs.length).toBe(m8.slices[0].upper_mm.length);

    expect(screen.getByTestId('nominal-table')).toBeTruthy();
    expect(screen.getByTestId('measured-table')).toBeTruthy();
    expect(screen.getByTestId('measured-pitch').textContent).toBe('1.2500 mm');
    expect(screen.getByTestId('measured-major').textContent).toBe('8.0000 mm');
    expect(screen.getByTestId('measured-minor').textContent).toBe('6.4665 mm');
    expect(screen.getByTestId('measured-angle').textContent).toBe('60.00°');
    expect(screen.getByTestId('measured-compare-shift').textContent).toBe('+0.3125 mm');
    expect(screen.getByTestId('simplified-badge').textContent).toMatch(/simplified/i);

    // Must never display unsupported proof/UTS load ratings inside the section view
    expect(screen.queryByText(/23\.4/)).toBeNull();
    expect(screen.queryByText(/29\.3/)).toBeNull();
  });

  it('updates geometry and labels on pitch change and reverses shift sign on hand reversal', async () => {
    const m8Rh = buildSectionFixture({ size: 'M8', d: 8, p: 1.25, leftHand: false, fingerprint: '1'.repeat(64) });
    const m8Lh = buildSectionFixture({ size: 'M8', d: 8, p: 1.25, leftHand: true, fingerprint: '2'.repeat(64) });
    const m8x1 = buildSectionFixture({ size: 'M8x1', d: 8, p: 1.0, leftHand: true, fingerprint: '3'.repeat(64) });

    const fetcher = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const body = JSON.parse(String(init?.body)) as { params: { size: string; left_hand: boolean } };
      if (body.params.size === 'M8x1') return makeJsonResponse({ computed: { thread_section: m8x1 } });
      return makeJsonResponse({ computed: { thread_section: body.params.left_hand ? m8Lh : m8Rh } });
    });

    render(<ThreadSection fetcher={fetcher as unknown as typeof fetch} />);
    await waitFor(() => expect(screen.getByTestId('measured-pitch').textContent).toBe('1.2500 mm'));
    const rhComparePts = screen.getByTestId('section-compare-upper').getAttribute('points');

    // Reverse hand to LH -> pitch magnitude unchanged, 0->90 shift flips to -0.3125 mm
    fireEvent.click(screen.getByRole('button', { name: 'Left-hand (LH)' }));
    await waitFor(() => expect(screen.getByTestId('measured-compare-shift').textContent).toBe('-0.3125 mm'));
    expect(screen.getByTestId('measured-pitch').textContent).toBe('1.2500 mm');
    expect(screen.getByTestId('section-compare-upper').getAttribute('points')).not.toBe(rhComparePts);

    // Inspect second angle (45 deg) -> -0.15625 mm formatted to -0.1563 mm
    fireEvent.change(screen.getByLabelText('Compare overlay'), { target: { value: '45' } });
    expect(screen.getByTestId('measured-compare-shift').textContent).toBe('-0.1563 mm');

    // Change pitch to M8x1 -> both labels and geometry update
    const beforePts = screen.getByTestId('section-primary-upper').getAttribute('points');
    fireEvent.change(screen.getByLabelText('Supported size preset'), { target: { value: 'M8x1' } });
    await waitFor(() => expect(screen.getByTestId('measured-pitch').textContent).toBe('1.0000 mm'));
    expect(screen.getByTestId('measured-minor').textContent).toBe('6.7732 mm');
    expect(screen.getByTestId('section-primary-upper').getAttribute('points')).not.toBe(beforePts);
  });

  it('rejects invalid pitches (422 and <= 0) without keeping stale or substitute SVG', async () => {
    const m8 = buildSectionFixture({ size: 'M8', d: 8, p: 1.25, fingerprint: 'a'.repeat(64) });
    const fetcher = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const body = JSON.parse(String(init?.body)) as { params: { size: string } };
      if (body.params.size === 'M8x1.001') {
        return makeJsonResponse(
          { detail: { error: 'unsupported_option', message: "'M8x1.001' is not an offered thread size" } },
          422,
        );
      }
      return makeJsonResponse({ computed: { thread_section: m8 } });
    });

    render(<ThreadSection fetcher={fetcher as unknown as typeof fetch} />);
    await waitFor(() => expect(screen.getByTestId('thread-section-svg')).toBeTruthy());

    // Unsupported positive pitch -> backend 422
    fireEvent.change(screen.getByLabelText('Pitch (mm)'), { target: { value: '1.001' } });
    fireEvent.click(screen.getByRole('button', { name: 'Update section' }));
    await waitFor(() => {
      expect(screen.getByRole('alert').textContent).toMatch(/M8x1\.001/);
    });
    expect(screen.queryByTestId('thread-section-svg')).toBeNull();

    // Non-positive pitch -> rejected before issuing fetch
    const callsBefore = fetcher.mock.calls.length;
    fireEvent.change(screen.getByLabelText('Pitch (mm)'), { target: { value: '0' } });
    fireEvent.click(screen.getByRole('button', { name: 'Update section' }));
    expect(screen.getByRole('alert').textContent).toMatch(/positive finite/i);
    expect(fetcher.mock.calls.length).toBe(callsBefore);
    expect(screen.queryByTestId('thread-section-svg')).toBeNull();
  });

  it('never draws a substitute illustration on network failure, coverage=none, or simplified envelope', async () => {
    const offlineFetch = vi.fn(async () => {
      throw new Error('ECONNREFUSED');
    });
    render(<ThreadSection fetcher={offlineFetch as unknown as typeof fetch} />);
    await waitFor(() => expect(screen.getByRole('alert').textContent).toMatch(/ECONNREFUSED/));
    expect(screen.queryByTestId('thread-section-svg')).toBeNull();

    cleanup();

    const simp = buildSectionFixture({ size: 'M8', d: 8, p: 1.25, display: 'simplified', fingerprint: 's'.repeat(64) });
    const fetcher = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const body = JSON.parse(String(init?.body)) as { params: { thread?: string; display?: string } };
      if (body.params.thread === 'none') return makeJsonResponse({ computed: { size: 'M8' } });
      return makeJsonResponse({ computed: { thread_section: simp } });
    });

    render(<ThreadSection fetcher={fetcher as unknown as typeof fetch} />);
    await waitFor(() => expect(screen.getByTestId('simplified-badge').textContent).toBe('Simplified envelope'));
    expect(screen.getByText(/SMOOTH ENVELOPE/i)).toBeTruthy();
    expect(screen.getByTestId('measured-pitch').textContent).toBe('—');

    fireEvent.change(screen.getByLabelText('Coverage'), { target: { value: 'none' } });
    await waitFor(() => expect(screen.getByRole('status').textContent).toMatch(/smooth shank/i));
    expect(screen.queryByTestId('thread-section-svg')).toBeNull();
  });
});

describe('ComponentDesignView integration', () => {
  it('opens and closes the thread section inspector from the sidebar without mutating parts', async () => {
    const setParts = vi.fn();
    const m8 = buildSectionFixture({ size: 'M8', d: 8, p: 1.25, fingerprint: 'c'.repeat(64) });
    const fetcher = vi.fn(async () => makeJsonResponse({ computed: { thread_section: m8 } }));
    vi.stubGlobal('fetch', fetcher);

    try {
      render(<ComponentDesignView parts={[]} setParts={setParts} />);

      expect(screen.queryByTestId('thread-section-panel')).toBeNull();
      fireEvent.click(screen.getByRole('button', { name: 'Inspect thread axial section' }));
      await waitFor(() => expect(screen.getByTestId('thread-section-svg')).toBeTruthy());

      fireEvent.click(screen.getByRole('button', { name: 'Close thread section inspector' }));
      expect(screen.queryByTestId('thread-section-panel')).toBeNull();
      expect(setParts).not.toHaveBeenCalled();
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
