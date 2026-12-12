// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { GraphRAGPanel } from './GraphRAGPanel';
import { queryGraphRAG } from '../services/forgeApi';

vi.mock('../services/forgeApi', () => ({
  queryGraphRAG: vi.fn(),
  queryReasoning: vi.fn(),
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('GraphRAGPanel errors', () => {
  it('renders service errors instead of only logging them', async () => {
    vi.mocked(queryGraphRAG).mockRejectedValue(new Error('API Error (503): knowledge graph unavailable'));
    render(<GraphRAGPanel />);

    fireEvent.change(screen.getByPlaceholderText(/Ask the engineering knowledge graph/), {
      target: { value: 'steel' },
    });
    fireEvent.click(screen.getByRole('button', { name: /QUERY/i }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Query unavailable: API Error (503): knowledge graph unavailable',
    );
  });
});
