// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { GraphRAGPanel } from './GraphRAGPanel';
import { queryGraphRAG, queryReasoning } from '../services/forgeApi';
import { useBackend } from '../store/BackendContext';

vi.mock('../services/forgeApi', () => ({
  queryGraphRAG: vi.fn(),
  queryReasoning: vi.fn(),
}));

vi.mock('../store/BackendContext', () => ({
  useBackend: vi.fn(),
}));

const backendState = {
  connected: true,
  offline: true,
  engineName: 'SZM Forge Offline Engine',
  apiBase: '',
  simulation: null,
  refresh: async () => {},
  lastError: null,
  localEngineReady: true,
  remoteEnabled: false,
  remoteReachable: null as boolean | null,
  remoteDetail: 'Not checked',
  lastCheckedAt: null,
};

function setRemoteState(remoteEnabled: boolean, remoteReachable: boolean | null) {
  vi.mocked(useBackend).mockReturnValue({
    ...backendState,
    offline: !remoteEnabled,
    remoteEnabled,
    remoteReachable,
  });
}

function submitReasoningQuery() {
  fireEvent.click(screen.getByRole('button', { name: 'Causal Reasoning' }));
  fireEvent.change(screen.getByPlaceholderText('Enter a design problem...'), {
    target: { value: 'Review the current design' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'QUERY' }));
}

beforeEach(() => {
  vi.resetAllMocks();
  setRemoteState(false, null);
});

afterEach(() => cleanup());

describe('GraphRAGPanel reasoning contract', () => {
  it('does not query while remote health is pending', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch');
    setRemoteState(true, null);
    render(<GraphRAGPanel />);

    fireEvent.change(screen.getByPlaceholderText('Ask the engineering knowledge graph...'), {
      target: { value: 'What is the stress?' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'QUERY' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('No AI answer was generated');
    expect(queryGraphRAG).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('shows an unavailable reasoning error and never renders derived facts or confidence', async () => {
    setRemoteState(true, true);
    vi.mocked(queryReasoning).mockResolvedValue({
      status: 'unavailable',
      mode: 'forward_chain',
      error: 'Causal reasoning is unavailable: no validated project facts',
      confidence: null,
      confidence_status: 'unavailable — no calibrated reasoning result',
    });
    render(<GraphRAGPanel />);

    submitReasoningQuery();

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Causal reasoning is unavailable: no validated project facts',
    );
    expect(screen.queryByText(/DERIVED CONCLUSIONS/)).not.toBeInTheDocument();
    expect(screen.queryByText(/88%/)).not.toBeInTheDocument();
  });

  it('rejects a malformed success payload instead of displaying placeholder facts', async () => {
    setRemoteState(true, true);
    vi.mocked(queryReasoning).mockResolvedValue({
      derived_facts: ['invented engineering fact'],
      confidence: 0.88,
    } as never);
    render(<GraphRAGPanel />);

    submitReasoningQuery();

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'The reasoning service returned no validated answer',
    );
    expect(screen.queryByText('invented engineering fact')).not.toBeInTheDocument();
    expect(screen.queryByText(/88%/)).not.toBeInTheDocument();
  });

  it('uses the backend confidence status for GraphRAG without displaying a numeric score', async () => {
    setRemoteState(true, true);
    vi.mocked(queryGraphRAG).mockResolvedValue({
      answer: 'Grounded ontology answer',
      confidence: 0.9,
      confidence_status: 'retrieval context is not a calibrated confidence score',
    });
    render(<GraphRAGPanel />);

    fireEvent.change(screen.getByPlaceholderText('Ask the engineering knowledge graph...'), {
      target: { value: 'What is the stress?' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'QUERY' }));

    expect(await screen.findByText('Grounded ontology answer')).toBeInTheDocument();
    expect(screen.getByText('retrieval context is not a calibrated confidence score')).toBeInTheDocument();
    expect(screen.queryByText(/90%/)).not.toBeInTheDocument();
  });

  it('renders only a validated answer and textual confidence status', async () => {
    setRemoteState(true, true);
    vi.mocked(queryReasoning).mockResolvedValue({
      status: 'available',
      mode: 'forward_chain',
      answer: 'Validated causal answer',
      confidence: 0.88,
      confidence_status: 'calibrated provider evidence',
    });
    render(<GraphRAGPanel />);

    submitReasoningQuery();

    expect(await screen.findByText('Validated causal answer')).toBeInTheDocument();
    expect(screen.getByText('calibrated provider evidence')).toBeInTheDocument();
    expect(screen.queryByText(/88%/)).not.toBeInTheDocument();
  });
});
