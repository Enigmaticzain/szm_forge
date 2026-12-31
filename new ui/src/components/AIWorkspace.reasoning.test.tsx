// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AIWorkspace } from './AIWorkspace';
import { queryReasoning } from '../services/forgeApi';
import { useBackend } from '../store/BackendContext';
import { useProject } from '../store/ProjectContext';

vi.mock('./AIChatBot', () => ({ AIChatBot: () => null }));
vi.mock('../services/forgeApi', () => ({
  getApiBaseUrl: vi.fn(() => ''),
  queryReasoning: vi.fn(),
}));
vi.mock('../store/BackendContext', () => ({ useBackend: vi.fn() }));
vi.mock('../store/ProjectContext', () => ({ useProject: vi.fn() }));

function setBackend(remoteEnabled: boolean, remoteReachable: boolean | null) {
  vi.mocked(useBackend).mockReturnValue({
    // Local computation remains connected in every case. It is not remote AI.
    connected: true,
    remoteEnabled,
    remoteReachable,
    remoteDetail: remoteEnabled ? 'remote probe' : 'offline',
  } as never);
}

function renderWorkspace() {
  vi.mocked(useProject).mockReturnValue({
    bodyParts: [{ id: 'part-1' }],
    members: [],
    parts: [],
    aiInsights: [],
  } as never);
  return render(<AIWorkspace />);
}

beforeEach(() => {
  vi.resetAllMocks();
  setBackend(false, null);
});

afterEach(() => cleanup());

describe('AIWorkspace reasoning availability', () => {
  it('keeps local connected state separate from unavailable remote reasoning', async () => {
    renderWorkspace();

    fireEvent.click(screen.getByRole('button', { name: 'REVIEW CURRENT MODEL' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'AI reasoning unavailable: connect the optional remote backend.',
    );
    expect(queryReasoning).not.toHaveBeenCalled();
  });

  it('surfaces an HTTP 503 reasoning error without showing an answer', async () => {
    setBackend(true, true);
    vi.mocked(queryReasoning).mockRejectedValue(new Error(
      'API Error (503): Causal reasoning is unavailable: no validated project facts',
    ));
    renderWorkspace();

    fireEvent.click(screen.getByRole('button', { name: 'REVIEW CURRENT MODEL' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'AI reasoning unavailable: API Error (503): Causal reasoning is unavailable',
    );
    expect(screen.queryByText(/validated causal answer/i)).not.toBeInTheDocument();
  });

  it('rejects an unavailable DTO carrying placeholder facts or numeric confidence', async () => {
    setBackend(true, true);
    vi.mocked(queryReasoning).mockResolvedValue({
      status: 'unavailable',
      error: 'Causal reasoning is unavailable',
      derived_facts: ['invented engineering fact'],
      confidence: 0.88,
    } as never);
    renderWorkspace();

    fireEvent.click(screen.getByRole('button', { name: 'REVIEW CURRENT MODEL' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Causal reasoning is unavailable');
    expect(screen.queryByText('invented engineering fact')).not.toBeInTheDocument();
    expect(screen.queryByText(/88%/)).not.toBeInTheDocument();
  });
});
