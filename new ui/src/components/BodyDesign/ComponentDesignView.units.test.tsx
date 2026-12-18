import { describe, expect, it } from 'vitest';
import { formatMetricDesignation, measureSignedCrestShift } from './ThreadSection';

describe('thread section length-unit evidence', () => {
  it('keeps metric pitch/designation in millimetres and expresses the M8 quarter-turn as signed axial displacement', () => {
    expect(formatMetricDesignation(8, 1.25)).toBe('M8');
    expect(formatMetricDesignation(8, 1)).toBe('M8x1');
    const right = measureSignedCrestShift([0, 1.25, 2.5], [0.3125, 1.5625, 2.8125], 1);
    const left = measureSignedCrestShift([0, 1.25, 2.5], [0.9375, 2.1875, 3.4375], -1);
    expect(right?.deltaZ).toBe(0.3125);
    expect(left?.deltaZ).toBe(-0.3125);
    expect(measureSignedCrestShift([], [1], 1)).toBeNull();
  });
});
