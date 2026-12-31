// @vitest-environment jsdom
import { fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { GraphRAGPanel } from './GraphRAGPanel';

afterEach(() => {
  vi.restoreAllMocks();
});

describe('GraphRAGPanel service state', () => {
  it('shows an explicit offline error without issuing a request', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch');
    render(<GraphRAGPanel />);

    fireEvent.change(screen.getByPlaceholderText('Ask the engineering knowledge graph...'), {
      target: { value: 'What is the stress?' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'QUERY' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Remote knowledge and reasoning services are unavailable. No AI answer was generated.',
    );
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
