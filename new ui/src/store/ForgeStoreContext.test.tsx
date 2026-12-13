// @vitest-environment jsdom
import React from 'react';
import { act, cleanup, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ForgeStoreProvider, useForgeStore } from './ForgeStoreContext';

const wrapper: React.FC<React.PropsWithChildren> = ({ children }) => (
  <ForgeStoreProvider>{children}</ForgeStoreProvider>
);

beforeEach(() => {
  vi.useFakeTimers();
  localStorage.clear();
});

afterEach(() => {
  cleanup();
  vi.clearAllTimers();
  vi.useRealTimers();
  localStorage.clear();
});

describe('ForgeStore toast lifecycle', () => {
  it('does not let an older toast timeout dismiss a newer warning', () => {
    const { result, unmount } = renderHook(() => useForgeStore(), { wrapper });
    act(() => result.current.showToast('Project file opened.'));
    act(() => vi.advanceTimersByTime(2_000));
    act(() => result.current.showToast('"Box 1" has no recorded length unit', 'warning'));

    // The first toast's original deadline has elapsed; the newer warning must remain.
    act(() => vi.advanceTimersByTime(800));
    expect(result.current.toast).toBe('"Box 1" has no recorded length unit');
    expect(result.current.toastLevel).toBe('warning');
    expect(vi.getTimerCount()).toBe(0);
    unmount();
  });

  it('keeps actionable warnings until explicitly dismissed', () => {
    const { result, unmount } = renderHook(() => useForgeStore(), { wrapper });
    act(() => result.current.showToast('Export warning', 'warning'));
    act(() => vi.advanceTimersByTime(60_000));
    expect(result.current.toast).toBe('Export warning');
    act(() => result.current.dismissToast());
    expect(result.current.toast).toBeNull();
    unmount();
  });

  it('clears its pending timeout when the provider unmounts', () => {
    const { result, unmount } = renderHook(() => useForgeStore(), { wrapper });
    act(() => result.current.showToast('Transient status'));
    expect(vi.getTimerCount()).toBe(1);
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });
});
