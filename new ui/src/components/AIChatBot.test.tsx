// @vitest-environment jsdom
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { AIChatBot } from './AIChatBot';

beforeAll(() => {
  Element.prototype.scrollIntoView = function () {};
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('AIChatBot grounded responses', () => {
  it('does not replace a no-evidence response with local heuristics or confidence', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({ detail: 'No grounded engineering ontology evidence was found.' }),
          { status: 404, headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    );
    render(<AIChatBot />);

    const input = screen.getByPlaceholderText(/Ask Forge AI/);
    fireEvent.change(input, { target: { value: 'review stress safety' } });
    fireEvent.keyDown(input, { key: 'Enter' });

    expect(await screen.findByText(/No grounded evidence was found/)).toBeInTheDocument();
    expect(screen.queryByText(/highest-stress regions/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Confidence:/i)).not.toBeInTheDocument();
    expect(screen.getByText('No ontology evidence')).toBeInTheDocument();
  });

  it('reports an unreachable knowledge service without generating an answer', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
    render(<AIChatBot />);

    const input = screen.getByPlaceholderText(/Ask Forge AI/);
    fireEvent.change(input, { target: { value: 'explain steel' } });
    fireEvent.keyDown(input, { key: 'Enter' });

    expect(await screen.findByText(/service is unreachable/)).toBeInTheDocument();
    expect(screen.queryByText(/For a first pass, compare density/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Confidence:/i)).not.toBeInTheDocument();
  });

  it('rejects a successful HTTP response that has no ontology evidence', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({ answer: 'Unsupported claim', grounding: 'seeded-ontology', context: [] }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    );
    render(<AIChatBot />);

    const input = screen.getByPlaceholderText(/Ask Forge AI/);
    fireEvent.change(input, { target: { value: 'explain steel' } });
    fireEvent.keyDown(input, { key: 'Enter' });

    expect(await screen.findByText(/no verifiable ontology evidence/i)).toBeInTheDocument();
    expect(screen.queryByText('Unsupported claim')).not.toBeInTheDocument();
  });
});
