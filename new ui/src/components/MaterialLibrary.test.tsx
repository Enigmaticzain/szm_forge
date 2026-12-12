// @vitest-environment jsdom
import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { MaterialLibrary } from './MaterialLibrary';

vi.mock('../services/forgeApi', () => ({
  fetchMaterials: async () => [{ id: 'missing-density', name: 'Unknown alloy', density_kg_m3: null,
    youngsModulus_GPa: 100, yieldStrength_MPa: 200 }],
}));

describe('material provenance display', () => {
  it('shows missing density and source as unknown instead of substituting steel', async () => {
    render(<MaterialLibrary />);
    await screen.findByRole('heading', { name: 'Unknown alloy' });
    expect(screen.getAllByText(/Unknown/).length).toBeGreaterThan(1);
    expect(screen.queryByText(/7850/)).toBeNull();
    expect(screen.getByText(/Density provenance:/).textContent).toContain('Unknown');
  });
});
