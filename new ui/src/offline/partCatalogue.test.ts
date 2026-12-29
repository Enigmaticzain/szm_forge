import { describe, expect, it } from 'vitest';
import {
  applyFilters, OFFLINE_PART_SEED, paginate, parseThreadDesignation,
  rankVariants, searchOffline,
} from './partCatalogue';

describe('parseThreadDesignation', () => {
  it('parses a spaced M8 x 1.25 query to diameter 8, pitch 1.25', () => {
    expect(parseThreadDesignation('M8 × 1.25')).toEqual({
      diameter_mm: 8, pitch_mm: 1.25, designation: 'M8 × 1.25',
    });
  });

  it('parses an attached M8x1 fine pitch', () => {
    expect(parseThreadDesignation('M8x1')).toEqual({
      diameter_mm: 8, pitch_mm: 1, designation: 'M8x1',
    });
  });

  it('parses a bare M8 as the coarse pitch 1.25 (never the fine pitch)', () => {
    const p = parseThreadDesignation('M8 hex bolt');
    expect(p.diameter_mm).toBe(8);
    expect(p.pitch_mm).toBe(1.25);
  });

  it('parses an inch designation', () => {
    const p = parseThreadDesignation('1/4-20 bolt');
    expect(p.diameter_mm).toBeCloseTo(6.35, 3);
    expect(p.pitch_mm).toBeCloseTo(25.4 / 20, 6);
  });

  it('returns nulls for a non-thread query', () => {
    expect(parseThreadDesignation('socket head cap screw')).toEqual({
      diameter_mm: null, pitch_mm: null, designation: null,
    });
  });
});

describe('rankVariants + applyFilters', () => {
  it('ranks deterministically with variant_id as the tiebreak', () => {
    const a = OFFLINE_PART_SEED.find(v => v.variant_id.endsWith('=M8') && v.part === 'washer')!;
    const b = OFFLINE_PART_SEED.find(v => v.variant_id.endsWith('=M8') && v.part === 'hex_bolt')!;
    const ranked = rankVariants([b, a], 'M8');
    expect(ranked.map(v => v.variant_id)).toEqual(rankVariants([a, b], 'M8').map(v => v.variant_id));
  });

  it('pitch filter excludes the same-diameter fine-pitch record', () => {
    const filtered = applyFilters(OFFLINE_PART_SEED, { diameter_mm: 8, pitch_mm: 1.25 });
    const ids = filtered.map(v => v.variant_id);
    expect(ids).toContain('Fasteners.hex_bolt.size=M8');
    expect(ids).not.toContain('Fasteners.hex_bolt.size=M8x1');
    for (const v of filtered) expect(v.pitch_mm).toBe(1.25);
  });

  it('paginates and caps visible rows', () => {
    const rows = Array.from({ length: 30 }, (_, i) => ({ id: i }));
    expect(paginate(rows, 1, 25)).toHaveLength(25);
    expect(paginate(rows, 2, 25)).toHaveLength(5);
  });
});

describe('searchOffline (offline fallback, no silent substitution)', () => {
  it('M8 x 1.25 filters out the same-diameter fine-pitch record', () => {
    const r = searchOffline(OFFLINE_PART_SEED, 'M8 × 1.25');
    expect(r.diameter_mm).toBe(8);
    expect(r.pitch_mm).toBe(1.25);
    const ids = r.rows.map(v => v.variant_id);
    expect(ids).toContain('Fasteners.hex_bolt.size=M8');
    expect(ids).not.toContain('Fasteners.hex_bolt.size=M8x1');
    for (const v of r.rows) expect(v.pitch_mm).toBe(1.25);
  });

  it('a bare M8 query returns coarse M8, excluding the fine M8x1', () => {
    const r = searchOffline(OFFLINE_PART_SEED, 'M8');
    const values = r.rows.map(v => v.value);
    expect(values).toContain('M8');
    expect(values).not.toContain('M8x1');
  });

  it('a missing pitch returns explicit suggestions, never a substitute', () => {
    const r = searchOffline(OFFLINE_PART_SEED, 'M8', { pitch_mm: 0.8 });
    expect(r.pitch_mm).toBe(0.8);
    expect(r.total).toBe(0);
    expect(r.rows).toHaveLength(0);
    expect(r.suggestions.length).toBeGreaterThan(0);
    for (const s of r.suggestions) expect(s.diameter_mm).toBe(8);
    expect(r.note).toContain('suggestions');
  });

  it('is deterministic across repeated calls', () => {
    const a = searchOffline(OFFLINE_PART_SEED, 'M8', {}, 1, 25);
    const b = searchOffline(OFFLINE_PART_SEED, 'M8', {}, 1, 25);
    expect(a.rows.map(v => v.variant_id)).toEqual(b.rows.map(v => v.variant_id));
  });
});
