// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { PartCatalogue } from './PartCatalogue';

// The picker reads the API base from forgeApi; pin it for the test.
vi.mock('../services/forgeApi', () => ({ getApiBaseUrl: () => '' }));

const M8_ROW = {
  variant_id: 'Fasteners.hex_bolt.size=M8',
  part: 'hex_bolt', category: 'Fasteners', spec_kind: 'fastener',
  label: 'Hex bolt (partial/full thread)', param: 'size', value: 'M8',
  designation: 'M8', family: 'metric_thread', unit: 'mm',
  diameter_mm: 8, pitch_mm: 1.25, material: null,
  params: { size: 'M8', length: 40, thread: 'partial', prop_class: '8.8' },
  revision: 'd460619d3b59452c34334a6e7846a3cb313b80fb', coverage: 'approved',
  source: 'ISO 4017 / DIN 933', source_url: 'https://github.com/Enigmaticzain/szm_forge',
  buildable: true,
};

function searchBody(rows: unknown[] = [M8_ROW]) {
  return {
    engine: 'fts5', fts5_available: true, query: 'M8 × 1.25',
    parsed_designation: 'M8 × 1.25', diameter_mm: 8, pitch_mm: 1.25,
    total: rows.length, page: 1, page_size: 25, rows, suggestions: [], note: null,
  };
}

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  fetchMock = vi.fn();
  global.fetch = fetchMock as unknown as typeof fetch;
});

/** Wait for and return the rendered M8 result rows (>=1). */
async function waitForM8Rows() {
  return waitFor(() => expect(screen.getAllByText('M8').length).toBeGreaterThan(0));
}

describe('PartCatalogue picker', () => {
  it('searches the offline catalogue and lists variants via the FTS5 engine', async () => {
    fetchMock.mockResolvedValueOnce({ ok: true, json: async () => searchBody() });
    render(<PartCatalogue />);
    await waitForM8Rows();
    expect(screen.getByText(/fts5/i)).toBeTruthy();
  });

  it('shows the detail panel with revision, coverage and source link', async () => {
    fetchMock.mockResolvedValueOnce({ ok: true, json: async () => searchBody() });
    render(<PartCatalogue />);
    await waitForM8Rows();
    fireEvent.click(screen.getAllByText('M8')[0]);
    expect(screen.getByText('d460619d3b59452c34334a6e7846a3cb313b80fb')).toBeTruthy();
    expect(screen.getByText('approved')).toBeTruthy();
    expect(screen.getByText('ISO 4017 / DIN 933')).toBeTruthy();
    expect(screen.getByRole('link')).toBeTruthy();
    expect(screen.getByText(/RECIPE/)).toBeTruthy();
    // the buildable badge appears for a buildable variant
    expect(screen.getByText('buildable')).toBeTruthy();
  });

  it('inserts the selected variant through /cad/standard-part', async () => {
    fetchMock.mockResolvedValueOnce({ ok: true, json: async () => searchBody() });
    render(<PartCatalogue />);
    await waitForM8Rows();
    fireEvent.click(screen.getAllByText('M8')[0]);
    fetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        status: 'success', part: 'hex_bolt',
        mesh_stats: { triangles: 120, watertight: true },
      }),
    });
    await fireEvent.click(screen.getByRole('button', { name: /Insert via/i }));
    await waitFor(() => expect(screen.getByText(/Inserted hex_bolt/i)).toBeTruthy());
    const [url, init] = fetchMock.mock.calls.find(
      (c) => String(c[0]).includes('/cad/standard-part'),
    )!;
    expect(String(url)).toContain('/api/cad/standard-part');
    expect(JSON.parse(init.body)).toEqual({
      part: 'hex_bolt',
      params: M8_ROW.params,
    });
  });

  it('falls back to the offline seed when the service is unreachable', async () => {
    fetchMock.mockRejectedValueOnce(new Error('network down'));
    render(<PartCatalogue />);
    await waitFor(() => expect(screen.getByText(/offline seed/i)).toBeTruthy());
    // the offline seed still surfaces M8 variants (coarse M8, fine M8x1)
    await waitForM8Rows();
  });
});
