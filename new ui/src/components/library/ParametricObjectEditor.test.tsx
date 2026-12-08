// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ParametricObjectEditor } from './ParametricObjectEditor';
import { generateParametricPart } from './parametricScene';
import { defaultParametricConfig } from './parametricComponents';

afterEach(cleanup);

describe('ParametricObjectEditor', () => {
  it('edits an inserted component without replacing its scene identity', () => {
    const { object } = generateParametricPart(defaultParametricConfig('socket-head-screw'));
    const onChange = vi.fn();
    render(<ParametricObjectEditor object={object} onChange={onChange} />);
    fireEvent.change(screen.getByRole('spinbutton', { name: 'Length under head' }), { target: { value: '60' } });
    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({
      kind: 'socket-head-screw',
      values: expect.objectContaining({ length: 60 }),
    }));
    expect(screen.getByTestId('parametric-object-editor')).toHaveTextContent('M6 × 60');
    object.customGeometry!.dispose();
  });

  it('retains the last valid recipe when an edit is impossible', () => {
    const { object } = generateParametricPart(defaultParametricConfig('socket-head-screw'));
    const onChange = vi.fn();
    render(<ParametricObjectEditor object={object} onChange={onChange} />);
    fireEvent.change(screen.getByRole('spinbutton', { name: 'Socket depth' }), { target: { value: '99' } });
    expect(screen.getByRole('alert')).toHaveTextContent('LAST VALID MESH RETAINED');
    expect(screen.getByRole('alert')).toHaveTextContent('Socket depth must be at most 30 mm.');
    expect(onChange).not.toHaveBeenCalled();
    object.customGeometry!.dispose();
  });
});
