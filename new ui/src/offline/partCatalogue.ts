/**
 * Offline part-catalogue search logic — assignment 21.001.
 *
 * Framework-free on purpose (the same pattern as `standardPartsCatalog.ts`):
 * it holds no React state, so the query parsing, ranking, filtering and
 * pagination can be exercised directly by `vitest` without a service.
 *
 * The live picker calls the CAD service's `/cad/catalogue/search` endpoint,
 * which builds a local SQLite FTS5 index from the same dimension tables the
 * builder reads. This module mirrors that contract on the client so the
 * picker can also search a small bundled seed *offline* when the service is
 * unreachable — no network, no per-query table sweep.
 *
 * No silent substitution: a thread query's pitch becomes an exact filter, so
 * "M8 × 1.25" never returns the same-diameter fine-pitch "M8x1" record. When
 * an exact pitch has no match, same-diameter alternatives are returned as an
 * explicit `suggestions` list.
 */

export interface CatalogueVariant {
  variant_id: string;
  part: string;
  category: string;
  spec_kind: string;
  label: string;
  param: string;
  value: string;
  designation: string;
  family: string;
  unit: string;
  diameter_mm: number | null;
  pitch_mm: number | null;
  material: string | null;
  params: Record<string, unknown>;
  revision: string;
  coverage: string;
  source: string;
  source_url: string;
  buildable: boolean;
}

export interface CatalogueFilters {
  family?: string | null;
  unit?: string | null;
  material?: string | null;
  diameter_mm?: number | null;
  pitch_mm?: number | null;
}

export interface CatalogueSearchResult {
  engine: 'fts5' | 'like' | 'offline-seed';
  fts5_available: boolean;
  query: string;
  parsed_designation: string | null;
  diameter_mm: number | null;
  pitch_mm: number | null;
  total: number;
  page: number;
  page_size: number;
  rows: CatalogueVariant[];
  suggestions: CatalogueVariant[];
  note: string | null;
}

/** Thread designations we parse out of a free-text query for exact filtering. */
const THREAD_QUERY_RE =
  /\b(M\d+(?:\s*[xX×]\s*\d+(?:\.\d+)?)?|\d+\/\d+-\d+)\b/gi;

export interface ParsedThread {
  diameter_mm: number | null;
  pitch_mm: number | null;
  designation: string | null;
}

/**
 * Parse a thread designation out of a free-text query.
 *
 * Mirrors the service's `thread_diameter_pitch` / `_catalogue_parse_query`:
 * "M8 × 1.25" -> diameter 8, pitch 1.25; "M8" -> diameter 8, pitch 1.25
 * (the coarse default, so a bare "M8" never matches the fine "M8x1");
 * "M8x1" -> diameter 8, pitch 1.0; "1/4-20" -> inch thread. Returns nulls
 * when no designation is present or it cannot be resolved.
 */
export function parseThreadDesignation(q: string): ParsedThread {
  if (!q) return { diameter_mm: null, pitch_mm: null, designation: null };
  // ISO 261 metric coarse pitches (mm) — the builder's default for a bare size.
  const METRIC_COARSE: Record<string, number> = {
    'M2': 0.4, 'M2.5': 0.45, 'M3': 0.5, 'M4': 0.7, 'M5': 0.8, 'M6': 1.0,
    'M8': 1.25, 'M10': 1.5, 'M12': 1.75, 'M14': 2.0, 'M16': 2.0, 'M18': 2.5,
    'M20': 2.5, 'M22': 2.5, 'M24': 3.0, 'M27': 3.0, 'M30': 3.5, 'M33': 3.5,
    'M36': 4.0, 'M39': 4.0, 'M42': 4.5, 'M45': 4.5, 'M48': 5.0, 'M52': 5.0,
    'M56': 5.5, 'M60': 5.5, 'M64': 6.0,
  };
  for (const m of q.matchAll(THREAD_QUERY_RE)) {
    const raw = m[1];
    const norm = raw.replace(/\s+/g, '').replace(/×/g, 'x');
    const metric = norm.match(/^M(\d+(?:\.\d+)?)(?:x(\d+(?:\.\d+)?))?$/i);
    if (metric) {
      const d = parseFloat(metric[1]);
      const pitch = metric[2] ? parseFloat(metric[2]) : METRIC_COARSE[`M${metric[1]}`] ?? null;
      return { diameter_mm: d, pitch_mm: pitch, designation: raw };
    }
    const inch = norm.match(/^(\d+)\/(\d+)-(\d+)$/);
    if (inch) {
      const dia = (parseFloat(inch[1]) / parseFloat(inch[2])) * 25.4;
      const pitch = 25.4 / parseFloat(inch[3]);
      return { diameter_mm: dia, pitch_mm: pitch, designation: raw };
    }
  }
  return { diameter_mm: null, pitch_mm: null, designation: null };
}

/** Lowercased alphanumeric tokens from a query, de-duplicated. */
function queryTokens(q: string): string[] {
  const seen = new Set<string>();
  for (const t of (q || '').match(/[A-Za-z0-9]+/g) ?? []) {
    seen.add(t.toLowerCase());
  }
  return [...seen];
}

/**
 * Deterministic client-side ranking by distinct-token overlap, then
 * `variant_id` as the tiebreak. Used for the offline seed and as a stable
 * re-rank of any result set.
 */
export function rankVariants(
  rows: CatalogueVariant[],
  q: string,
): CatalogueVariant[] {
  const tokens = queryTokens(q).filter(t => t.length > 1 || /[0-9]/.test(t));
  const scored = rows.map(r => {
    const text = `${r.part} ${r.label} ${r.designation} ${r.family} ${r.source} ${r.param} ${r.value}`.toLowerCase();
    let hits = 0;
    for (const t of tokens) if (text.includes(t)) hits += 1;
    return { r, hits };
  });
  scored.sort((a, b) => (b.hits - a.hits) || a.r.variant_id.localeCompare(b.r.variant_id));
  return scored.map(s => s.r);
}

/** Apply exact structured filters to a row set (no silent substitution). */
export function applyFilters(
  rows: CatalogueVariant[],
  f: CatalogueFilters,
): CatalogueVariant[] {
  return rows.filter(r => {
    if (f.family && r.family !== f.family) return false;
    if (f.unit && r.unit !== f.unit) return false;
    if (f.material && r.material !== f.material) return false;
    if (f.diameter_mm != null && r.diameter_mm !== f.diameter_mm) return false;
    if (f.pitch_mm != null && r.pitch_mm !== f.pitch_mm) return false;
    return true;
  });
}

/** Slice a result set to a page. Deterministic given a stable input order. */
export function paginate<T>(rows: T[], page: number, page_size: number): T[] {
  const p = Math.max(1, page);
  const size = Math.max(1, Math.min(100, page_size));
  return rows.slice((p - 1) * size, (p - 1) * size + size);
}

/**
 * Run the offline search over a seed dataset. Pure and deterministic — the
 * fallback path the picker uses when the CAD service is unreachable.
 */
export function searchOffline(
  seed: CatalogueVariant[],
  q: string,
  filters: CatalogueFilters = {},
  page = 1,
  page_size = 25,
): CatalogueSearchResult {
  const parsed = parseThreadDesignation(q);
  const dia = filters.diameter_mm ?? parsed.diameter_mm;
  const pitch = filters.pitch_mm ?? parsed.pitch_mm;
  const effective: CatalogueFilters = { ...filters, diameter_mm: dia, pitch_mm: pitch };

  const matched = rankVariants(seed, q);
  const filtered = applyFilters(matched, effective);
  const total = filtered.length;
  const rows = paginate(filtered, page, page_size);

  let suggestions: CatalogueVariant[] = [];
  let note: string | null = null;
  if (pitch != null && total === 0 && dia != null) {
    suggestions = filtered.length === 0
      ? paginate(applyFilters(seed, { diameter_mm: dia }), 1, 5)
      : [];
    if (suggestions.length) {
      note = 'exact pitch filter applied; alternatives are suggestions, not substitutions';
    }
  }
  return {
    engine: 'offline-seed',
    fts5_available: false,
    query: q,
    parsed_designation: parsed.designation,
    diameter_mm: dia,
    pitch_mm: pitch,
    total,
    page,
    page_size,
    rows,
    suggestions,
    note,
  };
}

/**
 * A small bundled fallback seed so the picker can search *offline* when the
 * local CAD service is unreachable. This is a thin fallback, **not** a second
 * size table — the live service index is the source of truth. It carries the
 * M8 / M8x1 / M10 / inch reference fastener variants so the picker stays
 * usable with no service at all.
 */
export const OFFLINE_PART_SEED: CatalogueVariant[] = [
  m8Variant('Fasteners', 'hex_bolt', 'Hex bolt (partial/full thread)', 'M8', 8.0, 1.25, 'metric_thread'),
  m8Variant('Fasteners', 'hex_bolt', 'Hex bolt (partial/full thread)', 'M8x1', 8.0, 1.0, 'metric_thread'),
  m8Variant('Fasteners', 'shcs', 'Socket head cap screw', 'M8', 8.0, 1.25, 'metric_thread'),
  m8Variant('Fasteners', 'hex_nut', 'Hex nut (tapped)', 'M8', 8.0, 1.25, 'metric_thread'),
  m8Variant('Fasteners', 'washer', 'Flat washer', 'M8', 8.0, 1.25, 'metric_thread'),
  m8Variant('Fasteners', 'threaded_rod', 'Threaded rod / stud', 'M8', 8.0, 1.25, 'metric_thread'),
  m8Variant('Fasteners', 'threaded_rod', 'Threaded rod / stud', 'M8x1', 8.0, 1.0, 'metric_thread'),
  m8Variant('Fasteners', 'hex_bolt', 'Hex bolt (partial/full thread)', 'M10', 10.0, 1.5, 'metric_thread'),
  inchVariant('Fasteners', 'hex_bolt', 'Hex bolt (partial/full thread)', '1/4-20', 6.35, 25.4 / 20),
  inchVariant('Fasteners', 'shcs', 'Socket head cap screw', '1/4-20', 6.35, 25.4 / 20),
  {
    variant_id: 'Power transmission.bearing.designation=6204',
    part: 'bearing', category: 'Power transmission', spec_kind: 'bearing',
    label: 'Deep-groove ball bearing', param: 'designation', value: '6204',
    designation: '6204', family: 'bearing', unit: 'mm',
    diameter_mm: null, pitch_mm: null, material: null,
    params: { designation: '6204' }, revision: 'd460619d', coverage: 'approved',
    source: 'ISO 15', source_url: 'https://github.com/Enigmaticzain/szm_forge',
    buildable: true,
  },
  {
    variant_id: 'Power transmission.gear.module=2',
    part: 'gear', category: 'Power transmission', spec_kind: 'gear',
    label: 'Involute spur gear', param: 'module', value: '2',
    designation: '2', family: 'gear_module', unit: 'mm',
    diameter_mm: null, pitch_mm: null, material: null,
    params: { module: '2', teeth: 24, pressure_angle_deg: '20', face_width: 12, bore: 10 },
    revision: 'd460619d', coverage: 'approved',
    source: 'AGMA 2001 / ISO 21771',
    source_url: 'https://github.com/Enigmaticzain/szm_forge',
    buildable: true,
  },
];

function m8Variant(
  category: string, part: string, label: string, value: string,
  dia: number, pitch: number, family: string,
): CatalogueVariant {
  return {
    variant_id: `${category}.${part}.size=${value}`,
    part, category, spec_kind: 'fastener', label, param: 'size', value,
    designation: value, family, unit: 'mm',
    diameter_mm: dia, pitch_mm: pitch, material: null,
    params: { size: value, length: 40, thread: 'partial', prop_class: '8.8' },
    revision: 'd460619d3b59452c34334a6e7846a3cb313b80fb', coverage: 'approved',
    source: 'ISO 4017 / DIN 933', source_url: 'https://github.com/Enigmaticzain/szm_forge',
    buildable: true,
  };
}

function inchVariant(
  category: string, part: string, label: string, value: string,
  dia: number, pitch: number,
): CatalogueVariant {
  return {
    variant_id: `${category}.${part}.size=${value}`,
    part, category, spec_kind: 'fastener', label, param: 'size', value,
    designation: value, family: 'inch_thread', unit: 'mm',
    diameter_mm: dia, pitch_mm: pitch, material: null,
    params: { size: value, length: 40, thread: 'partial', prop_class: '8.8' },
    revision: 'd460619d3b59452c34334a6e7846a3cb313b80fb', coverage: 'approved',
    source: 'ASME B18.2.1', source_url: 'https://github.com/Enigmaticzain/szm_forge',
    buildable: true,
  };
}
