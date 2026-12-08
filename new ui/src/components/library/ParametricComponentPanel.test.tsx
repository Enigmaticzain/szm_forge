// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ParametricComponentPanel } from './ParametricComponentPanel';

vi.mock('../viewport/ViewportGuard', () => ({ ViewportGuard: () => null }));
afterEach(cleanup);

describe('ParametricComponentPanel', () => {
  it('applies a metric preset and adds the editable recipe', () => {
    const onAdd = vi.fn();
    render(<ParametricComponentPanel onAdd={onAdd} />);
    fireEvent.change(screen.getByRole('combobox', { name: /METRIC \/ STANDARD PRESET/ }), { target: { value: 'M8' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add Hex Bolt to scene' }));
    expect(onAdd).toHaveBeenCalledWith(expect.objectContaining({
      kind: 'hex-bolt',
      values: expect.objectContaining({ diameter: 8, pitch: 1.25, acrossFlats: 13, headHeight: 5.3 }),
    }));
  });

  it('blocks invalid specifications and explains what to correct', () => {
    const onAdd = vi.fn();
    render(<ParametricComponentPanel onAdd={onAdd} />);
    fireEvent.click(screen.getByRole('button', { name: 'Flat Washer' }));
    fireEvent.change(screen.getByRole('spinbutton', { name: 'Inside diameter' }), { target: { value: '20' } });
    expect(screen.getByRole('alert')).toHaveTextContent('Inside diameter must be smaller than outside diameter.');
    expect(screen.getByRole('button', { name: 'Add Flat Washer to scene' })).toBeDisabled();
    expect(onAdd).not.toHaveBeenCalled();
  });

  it('searches across both mechanical categories', () => {
    render(<ParametricComponentPanel onAdd={vi.fn()} />);
    fireEvent.change(screen.getByRole('textbox', { name: 'Search editable components' }), { target: { value: 'bearing' } });
    expect(screen.getByRole('button', { name: 'Deep Groove Ball Bearing' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Hex Bolt' })).not.toBeInTheDocument();
  });
});
