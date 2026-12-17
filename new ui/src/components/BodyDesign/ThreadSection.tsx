import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import { AlertTriangle, RefreshCw, Ruler, X } from 'lucide-react';

export type FastenerPartKind = 'hex_bolt' | 'shcs' | 'threaded_rod';
export type ThreadProfileKind = 'iso' | 'trapezoidal' | 'acme';
export type ThreadDisplayKind = 'helical' | 'simplified';
export type ThreadCoverageKind = 'partial' | 'full' | 'none';

export interface ThreadSliceMeasured {
  major_diameter_mm: number | null;
  minor_diameter_mm: number | null;
  thread_depth_mm: number | null;
  pitch_mm: number | null;
  profile_angle_deg: number | null;
  crest_width_mm: number | null;
  root_width_mm: number | null;
  crest_count: number;
  crest_z_mm: number[];
  crest_spacings_mm: number[];
  opposite_crest_z_mm: number[];
  opposite_side_offset_mm: number | null;
  crest_shift_from_0deg_mm?: number | null;
  crest_shift_0_to_90_mm?: number | null;
}

export interface ThreadSectionSlice {
  angle_deg: number;
  upper_azimuth_deg: number;
  lower_azimuth_deg: number;
  upper_mm: [number, number][];
  lower_mm: [number, number][];
  measured: ThreadSliceMeasured;
}

export interface ThreadSectionNominal {
  designation: string;
  input_size: string;
  major_diameter_mm: number;
  pitch_mm: number;
  lead_mm: number;
  starts: number;
  profile: ThreadProfileKind;
  profile_angle_deg: number;
  hand: 'right' | 'left';
  hand_sign: number;
  length_mm: number;
  threaded_length_mm: number;
  clearance_mm: number;
  display: ThreadDisplayKind;
  iso_basic_pitch_diameter_mm: number | null;
  iso_basic_minor_diameter_mm: number | null;
}

export interface ThreadSectionMeshCheck {
  method: string;
  angles_deg: number[];
  spt: number;
  major_diameter_mm: number | null;
  minor_diameter_mm: number | null;
  pitch_mm: number | null;
  crest_z_0deg_mm: number[];
  shift_0_to_90_mm: number | null;
  note: string;
}

export interface ThreadSectionReferenceComparison {
  project: string;
  symbol: string;
  revision: string;
  license: string;
  basis: string;
  reference_only: boolean;
  cq_h_triangle_mm: number;
  cq_minor_diameter_d1_mm: number;
  cq_minor_diameter_with_occt_offset_mm: number;
  cq_apex_width_mm: number;
  cq_root_width_mm: number;
  iso_external_minor_d3_mm: number;
  delta_measured_minus_cq_d1_mm: number | null;
  delta_measured_minus_iso_d3_mm: number | null;
  explanation: string;
}

export interface ThreadAxialSection {
  schema: string;
  fingerprint: string;
  representation: 'helical_simplified' | 'simplified_envelope';
  simplified: boolean;
  source_generator: string;
  part_label: string | null;
  disclaimers: string[];
  coordinates: {
    axial_axis: string;
    radial_axis: string;
    hand_convention: string;
    window_z_mm: [number, number];
    threaded_z_mm: [number, number];
    generator_spt: number;
    units: { length: string; angle: string };
  };
  nominal: ThreadSectionNominal;
  measured: ThreadSliceMeasured;
  default_angle_deg: number;
  slices: ThreadSectionSlice[];
  mesh_check: ThreadSectionMeshCheck | null;
  reference_comparison: ThreadSectionReferenceComparison | null;
}

export interface ThreadSectionProps {
  onClose?: () => void;
  fetcher?: typeof fetch;
  endpoint?: string;
}

interface SizePreset {
  value: string;
  label: string;
  d: number;
  p: number;
  coarse: boolean;
}

const SIZE_PRESETS: SizePreset[] = [
  { value: 'M6', label: 'M6 (Ø6 × 1.00 mm coarse)', d: 6, p: 1.0, coarse: true },
  { value: 'M8', label: 'M8 (Ø8 × 1.25 mm coarse)', d: 8, p: 1.25, coarse: true },
  { value: 'M8x1', label: 'M8×1 (Ø8 × 1.00 mm fine)', d: 8, p: 1.0, coarse: false },
  { value: 'M10', label: 'M10 (Ø10 × 1.50 mm coarse)', d: 10, p: 1.5, coarse: true },
  { value: 'M10x1.25', label: 'M10×1.25 (Ø10 × 1.25 mm fine)', d: 10, p: 1.25, coarse: false },
  { value: 'M12', label: 'M12 (Ø12 × 1.75 mm coarse)', d: 12, p: 1.75, coarse: true },
  { value: 'M12x1.5', label: 'M12×1.5 (Ø12 × 1.50 mm fine)', d: 12, p: 1.5, coarse: false },
  { value: 'M12x1.25', label: 'M12×1.25 (Ø12 × 1.25 mm fine)', d: 12, p: 1.25, coarse: false },
  { value: 'M16', label: 'M16 (Ø16 × 2.00 mm coarse)', d: 16, p: 2.0, coarse: true },
  { value: 'M16x1.5', label: 'M16×1.5 (Ø16 × 1.50 mm fine)', d: 16, p: 1.5, coarse: false },
  { value: 'M20', label: 'M20 (Ø20 × 2.50 mm coarse)', d: 20, p: 2.5, coarse: true },
  { value: 'M20x1.5', label: 'M20×1.5 (Ø20 × 1.50 mm fine)', d: 20, p: 1.5, coarse: false },
  { value: 'M24', label: 'M24 (Ø24 × 3.00 mm coarse)', d: 24, p: 3.0, coarse: true },
];

const METRIC_COARSE_MAP: Record<string, number> = {
  '3': 0.5,
  '4': 0.7,
  '5': 0.8,
  '6': 1.0,
  '8': 1.25,
  '10': 1.5,
  '12': 1.75,
  '14': 2.0,
  '16': 2.0,
  '18': 2.5,
  '20': 2.5,
  '22': 2.5,
  '24': 3.0,
  '27': 3.0,
  '30': 3.5,
  '33': 3.5,
  '36': 4.0,
};

function trimNumber(n: number): string {
  return Number.isInteger(n) ? String(n) : String(Number(n.toFixed(6)));
}

export function formatMetricDesignation(majorMm: number, pitchMm: number): string {
  const dStr = trimNumber(majorMm);
  const coarse = METRIC_COARSE_MAP[dStr];
  if (coarse !== undefined && Math.abs(coarse - pitchMm) < 1e-9) {
    return `M${dStr}`;
  }
  return `M${dStr}x${trimNumber(pitchMm)}`;
}

export function measureSignedCrestShift(
  fromCrests: readonly number[],
  toCrests: readonly number[],
  handSign: number,
): { fromZ: number; toZ: number; deltaZ: number } | null {
  if (fromCrests.length === 0 || toCrests.length === 0) return null;
  const fromZ = fromCrests[Math.floor(fromCrests.length / 2)];
  let bestTo = toCrests[0];
  let bestAbs = Math.abs(bestTo - fromZ);
  let bestDelta = bestTo - fromZ;
  for (const cand of toCrests.slice(1)) {
    const delta = cand - fromZ;
    const abs = Math.abs(delta);
    const sameMag = Math.abs(abs - bestAbs) < 1e-9;
    if (abs < bestAbs - 1e-9 || (sameMag && delta * handSign > bestDelta * handSign)) {
      bestTo = cand;
      bestAbs = abs;
      bestDelta = delta;
    }
  }
  return { fromZ, toZ: bestTo, deltaZ: Number(bestDelta.toFixed(6)) };
}

export function extractErrorMessage(body: unknown, status: number): string {
  if (typeof body === 'string' && body.trim()) return body.trim();
  if (body && typeof body === 'object') {
    const rec = body as Record<string, unknown>;
    const detail = rec.detail;
    if (typeof detail === 'string' && detail.trim()) return detail.trim();
    if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
      const msg = (detail as Record<string, unknown>).message;
      if (typeof msg === 'string' && msg.trim()) return msg.trim();
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const parts = detail
        .map((item) => {
          if (item && typeof item === 'object') {
            const msg = (item as Record<string, unknown>).msg;
            if (typeof msg === 'string') return msg;
          }
          return null;
        })
        .filter((v): v is string => v !== null);
      if (parts.length > 0) return parts.join('; ');
    }
    if (typeof rec.message === 'string' && rec.message.trim()) return rec.message.trim();
    if (typeof rec.error === 'string' && rec.error.trim()) return rec.error.trim();
  }
  return `Request failed (HTTP ${status})`;
}

function fmtMm(v: number | null | undefined, digits = 3): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—';
  return `${v.toFixed(digits)} mm`;
}

function fmtSignedMm(v: number | null | undefined, digits = 4): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—';
  const sign = v > 1e-9 ? '+' : '';
  return `${sign}${v.toFixed(digits)} mm`;
}

function fmtDeg(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—';
  return `${v.toFixed(digits)}°`;
}

function fmtAngleShiftDeg(fromDeg: number, toDeg: number): string {
  const diff = ((toDeg - fromDeg + 540) % 360) - 180;
  const sign = diff > 0 ? '+' : '';
  return `${sign}${diff}°`;
}

interface QueryParams {
  part: FastenerPartKind;
  size: string;
  majorMm: number;
  pitchMm: number;
  lengthMm: number;
  profile: ThreadProfileKind;
  leftHand: boolean;
  display: ThreadDisplayKind;
  coverage: ThreadCoverageKind;
}

const DEFAULT_QUERY: QueryParams = {
  part: 'hex_bolt',
  size: 'M8',
  majorMm: 8,
  pitchMm: 1.25,
  lengthMm: 40,
  profile: 'iso',
  leftHand: false,
  display: 'helical',
  coverage: 'partial',
};

const SVG_W = 540;
const SVG_H = 316;
const PAD_L = 78;
const PAD_R = 78;
const PAD_T = 58;
const PAD_B = 40;

export const ThreadSection: React.FC<ThreadSectionProps> = ({
  onClose,
  fetcher,
  endpoint = '/api/cad/standard-part',
}) => {
  const uid = useId().replace(/:/g, '');
  const hatchId = `thread-hatch-${uid}`;
  const arrowId = `thread-arrow-${uid}`;
  const arrowStartId = `thread-arrow-start-${uid}`;

  const [part, setPart] = useState<FastenerPartKind>(DEFAULT_QUERY.part);
  const [majorInput, setMajorInput] = useState<string>(String(DEFAULT_QUERY.majorMm));
  const [pitchInput, setPitchInput] = useState<string>(String(DEFAULT_QUERY.pitchMm));
  const [lengthInput, setLengthInput] = useState<string>(String(DEFAULT_QUERY.lengthMm));
  const [profile, setProfile] = useState<ThreadProfileKind>(DEFAULT_QUERY.profile);
  const [leftHand, setLeftHand] = useState<boolean>(DEFAULT_QUERY.leftHand);
  const [display, setDisplay] = useState<ThreadDisplayKind>(DEFAULT_QUERY.display);
  const [coverage, setCoverage] = useState<ThreadCoverageKind>(DEFAULT_QUERY.coverage);

  const [activeQuery, setActiveQuery] = useState<QueryParams>(DEFAULT_QUERY);
  const [angleDeg, setAngleDeg] = useState<number>(0);
  const [compareAngleDeg, setCompareAngleDeg] = useState<number | null>(90);
  const [showRefD1, setShowRefD1] = useState<boolean>(false);

  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [section, setSection] = useState<ThreadAxialSection | null>(null);
  const [partRevision, setPartRevision] = useState<string | null>(null);

  const requestSeqRef = useRef<number>(0);
  const abortRef = useRef<AbortController | null>(null);

  const runFetch = useCallback(
    async (q: QueryParams) => {
      const seq = ++requestSeqRef.current;
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      setLoading(true);
      setError(null);
      setInfoMessage(null);

      const payloadParams: Record<string, unknown> = {
        size: q.size,
        length: q.lengthMm,
        left_hand: q.leftHand,
        display: q.display,
      };
      if (q.part === 'threaded_rod') {
        payloadParams.profile = q.profile;
      } else {
        payloadParams.thread = q.coverage;
      }

      const fetchFn = fetcher ?? globalThis.fetch;
      if (typeof fetchFn !== 'function') {
        if (seq === requestSeqRef.current) {
          setSection(null);
          setPartRevision(null);
          setError('Fetch API unavailable in this environment.');
          setLoading(false);
        }
        return;
      }

      try {
        const res = await fetchFn(endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ part: q.part, params: payloadParams }),
          signal: controller.signal,
        });

        let body: unknown = null;
        const text = await res.text();
        if (text) {
          try {
            body = JSON.parse(text);
          } catch {
            body = text;
          }
        }

        if (seq !== requestSeqRef.current) return;

        if (!res.ok) {
          setSection(null);
          setPartRevision(null);
          setError(extractErrorMessage(body, res.status));
          return;
        }

        const data = (body && typeof body === 'object' ? body : {}) as Record<string, unknown>;
        const computed = (
          data.computed && typeof data.computed === 'object' ? data.computed : {}
        ) as Record<string, unknown>;
        const revObj =
          data.part_record && typeof data.part_record === 'object'
            ? (data.part_record as Record<string, unknown>)
            : null;
        setPartRevision(typeof revObj?.revision === 'string' ? revObj.revision : null);

        const ts = computed.thread_section;
        if (!ts || typeof ts !== 'object') {
          setSection(null);
          if (q.part !== 'threaded_rod' && q.coverage === 'none') {
            setInfoMessage(
              'Thread coverage is set to "none" (smooth shank). No axial thread section is generated.',
            );
          } else {
            setError(
              'Backend returned a part without thread_section metadata. No substitute illustration is drawn.',
            );
          }
          return;
        }

        const parsed = ts as ThreadAxialSection;
        if (!Array.isArray(parsed.slices) || parsed.slices.length === 0) {
          setSection(null);
          setError('Backend returned an empty thread_section slice list.');
          return;
        }
        setSection(parsed);
      } catch (err) {
        if (seq !== requestSeqRef.current) return;
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setSection(null);
        setPartRevision(null);
        setError(
          err instanceof Error
            ? `CAD service request failed: ${err.message}`
            : 'CAD service request failed.',
        );
      } finally {
        if (seq === requestSeqRef.current) {
          setLoading(false);
        }
      }
    },
    [endpoint, fetcher],
  );

  useEffect(() => {
    void runFetch(activeQuery);
    return () => {
      abortRef.current?.abort();
    };
  }, [activeQuery, runFetch]);

  const submitDraft = useCallback(
    (overrides?: Partial<{
      part: FastenerPartKind;
      majorInput: string;
      pitchInput: string;
      lengthInput: string;
      profile: ThreadProfileKind;
      leftHand: boolean;
      display: ThreadDisplayKind;
      coverage: ThreadCoverageKind;
      explicitSize: string;
    }>) => {
      const nextPart = overrides?.part ?? part;
      const nextMajorStr = overrides?.majorInput ?? majorInput;
      const nextPitchStr = overrides?.pitchInput ?? pitchInput;
      const nextLenStr = overrides?.lengthInput ?? lengthInput;
      const nextProfile: ThreadProfileKind =
        nextPart === 'threaded_rod' ? (overrides?.profile ?? profile) : 'iso';
      const nextLeftHand = overrides?.leftHand ?? leftHand;
      const nextDisplay = overrides?.display ?? display;
      const nextCoverage = overrides?.coverage ?? coverage;

      const majorMm = Number(nextMajorStr);
      const pitchMm = Number(nextPitchStr);
      const lengthMm = Number(nextLenStr);

      if (!Number.isFinite(majorMm) || majorMm <= 0) {
        abortRef.current?.abort();
        requestSeqRef.current += 1;
        setLoading(false);
        setSection(null);
        setPartRevision(null);
        setError('Major diameter must be a positive finite number (mm).');
        return;
      }
      if (!Number.isFinite(pitchMm) || pitchMm <= 0) {
        abortRef.current?.abort();
        requestSeqRef.current += 1;
        setLoading(false);
        setSection(null);
        setPartRevision(null);
        setError('Pitch must be a positive finite number (mm).');
        return;
      }
      if (!Number.isFinite(lengthMm) || lengthMm <= 0) {
        abortRef.current?.abort();
        requestSeqRef.current += 1;
        setLoading(false);
        setSection(null);
        setPartRevision(null);
        setError('Length must be a positive finite number (mm).');
        return;
      }

      const size = overrides?.explicitSize ?? formatMetricDesignation(majorMm, pitchMm);
      setActiveQuery({
        part: nextPart,
        size,
        majorMm,
        pitchMm,
        lengthMm,
        profile: nextProfile,
        leftHand: nextLeftHand,
        display: nextDisplay,
        coverage: nextCoverage,
      });
    },
    [coverage, display, leftHand, lengthInput, majorInput, part, pitchInput, profile],
  );

  const handlePresetChange = (value: string) => {
    const preset = SIZE_PRESETS.find((p) => p.value === value);
    if (!preset) return;
    setMajorInput(String(preset.d));
    setPitchInput(String(preset.p));
    submitDraft({
      majorInput: String(preset.d),
      pitchInput: String(preset.p),
      explicitSize: preset.value,
    });
  };

  const matchedPreset = useMemo(() => {
    const d = Number(majorInput);
    const p = Number(pitchInput);
    if (!Number.isFinite(d) || !Number.isFinite(p)) return '';
    return SIZE_PRESETS.find((item) => Math.abs(item.d - d) < 1e-9 && Math.abs(item.p - p) < 1e-9)?.value ?? '';
  }, [majorInput, pitchInput]);

  const primarySlice = useMemo(() => {
    if (!section) return null;
    return (
      section.slices.find((s) => Math.abs(s.angle_deg - angleDeg) < 1e-6) ??
      section.slices[0] ??
      null
    );
  }, [angleDeg, section]);

  const compareSlice = useMemo(() => {
    if (!section || compareAngleDeg === null) return null;
    if (primarySlice && Math.abs(compareAngleDeg - primarySlice.angle_deg) < 1e-6) return null;
    return section.slices.find((s) => Math.abs(s.angle_deg - compareAngleDeg) < 1e-6) ?? null;
  }, [compareAngleDeg, primarySlice, section]);

  const compareShift = useMemo(() => {
    if (!section || !primarySlice || !compareSlice) return null;
    return measureSignedCrestShift(
      primarySlice.measured.crest_z_mm,
      compareSlice.measured.crest_z_mm,
      section.nominal.hand_sign,
    );
  }, [compareSlice, primarySlice, section]);

  // Strictly isotropic 1:1 SVG projection from backend (z, r) coordinates
  const projection = useMemo(() => {
    if (!section || !primarySlice) return null;
    const [zMin, zMax] = section.coordinates.window_z_mm;
    const rMax = Math.max(
      section.nominal.major_diameter_mm / 2,
      ...primarySlice.upper_mm.map((pt) => Math.abs(pt[1])),
      ...primarySlice.lower_mm.map((pt) => Math.abs(pt[1])),
    );
    const spanZ = Math.max(zMax - zMin, 0.5);
    const spanR = Math.max(2 * rMax, 0.5);
    const plotW = SVG_W - PAD_L - PAD_R;
    const plotH = SVG_H - PAD_T - PAD_B;
    const scale = Math.min(plotW / spanZ, plotH / spanR);
    const usedW = spanZ * scale;
    const usedH = spanR * scale;
    const ox = PAD_L + (plotW - usedW) / 2;
    const oy = PAD_T + (plotH - usedH) / 2;
    const zMid = (zMin + zMax) / 2;
    const toX = (z: number) => ox + usedW / 2 + (z - zMid) * scale;
    const toY = (r: number) => oy + usedH / 2 - r * scale;
    const toPolyline = (pts: [number, number][]) =>
      pts.map(([z, r]) => `${toX(z).toFixed(2)},${toY(r).toFixed(2)}`).join(' ');
    const polygonPts = [
      ...primarySlice.upper_mm,
      ...[...primarySlice.lower_mm].reverse(),
    ]
      .map(([z, r]) => `${toX(z).toFixed(2)},${toY(r).toFixed(2)}`)
      .join(' ');
    return { zMin, zMax, rMax, scale, ox, oy, usedW, usedH, toX, toY, toPolyline, polygonPts };
  }, [primarySlice, section]);

  const activeMeasured = primarySlice?.measured ?? null;
  const availableAngles = useMemo(
    () => (section ? section.slices.map((s) => s.angle_deg) : [0, 45, 90, 135, 180, 225, 270, 315]),
    [section],
  );

  // Pair of adjacent measured crests for the SVG pitch dimension callout
  const pitchDimPair = useMemo(() => {
    if (!activeMeasured || activeMeasured.crest_z_mm.length < 2) return null;
    const mid = Math.max(0, Math.floor(activeMeasured.crest_z_mm.length / 2) - 1);
    const z1 = activeMeasured.crest_z_mm[mid];
    const z2 = activeMeasured.crest_z_mm[mid + 1];
    return { z1, z2, spacing: z2 - z1 };
  }, [activeMeasured]);

  const refD1 = section?.reference_comparison?.cq_minor_diameter_d1_mm ?? null;
  const isSimplifiedEnvelope = section?.representation === 'simplified_envelope';

  return (
    <section
      aria-label="Bolt axial thread section inspector"
      data-testid="thread-section-panel"
      className="fixed inset-4 z-50 flex flex-col bg-forge-panel border border-forge-border-light rounded-md shadow-2xl overflow-hidden text-forge-text font-sans"
    >
      {/* Header */}
      <header className="flex items-center justify-between px-4 py-2.5 bg-forge-dark border-b border-forge-border">
        <div className="flex items-center gap-2.5 min-w-0">
          <Ruler size={15} className="text-forge-accent shrink-0" />
          <h2 className="text-xs font-mono font-bold tracking-wider uppercase truncate">
            Fastener Axial Thread Section
          </h2>
          <span
            data-testid="simplified-badge"
            className="px-1.5 py-0.5 text-[9px] font-mono font-bold uppercase rounded bg-forge-yellow/15 text-forge-yellow border border-forge-yellow/40 shrink-0"
          >
            {isSimplifiedEnvelope ? 'Simplified envelope' : 'Simplified — not qualified'}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void runFetch(activeQuery)}
            disabled={loading}
            className="flex items-center gap-1 px-2 py-1 text-[10px] font-mono rounded bg-forge-surface border border-forge-border hover:border-forge-accent/50 text-forge-text-dim hover:text-forge-text disabled:opacity-50"
          >
            <RefreshCw size={11} className={loading ? 'animate-spin' : ''} />
            Refresh
          </button>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Close thread section inspector"
              className="p-1 rounded bg-forge-surface border border-forge-border hover:border-forge-red/50 text-forge-text-dim hover:text-forge-text"
            >
              <X size={14} />
            </button>
          )}
        </div>
      </header>

      {/* Body */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-[270px_1fr] min-h-0 overflow-hidden">
        {/* Controls sidebar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitDraft();
          }}
          className="p-3 bg-forge-dark/60 border-b lg:border-b-0 lg:border-r border-forge-border overflow-y-auto space-y-3"
        >
          <div>
            <label htmlFor="ts-part" className="block text-[9px] font-mono uppercase text-forge-text-dim mb-1">
              Fastener
            </label>
            <select
              id="ts-part"
              value={part}
              onChange={(e) => {
                const next = e.target.value as FastenerPartKind;
                setPart(next);
                if (next !== 'threaded_rod' && profile !== 'iso') setProfile('iso');
                submitDraft({ part: next, profile: next === 'threaded_rod' ? profile : 'iso' });
              }}
              className="w-full px-2 py-1 text-[11px] font-mono bg-forge-surface border border-forge-border rounded text-forge-text focus:outline-none focus:border-forge-accent"
            >
              <option value="hex_bolt">Hex bolt (ISO 4017/4014)</option>
              <option value="shcs">Socket head cap screw (ISO 4762)</option>
              <option value="threaded_rod">Threaded rod / stud</option>
            </select>
          </div>

          <div>
            <label htmlFor="ts-preset" className="block text-[9px] font-mono uppercase text-forge-text-dim mb-1">
              Supported size preset
            </label>
            <select
              id="ts-preset"
              value={matchedPreset}
              onChange={(e) => handlePresetChange(e.target.value)}
              className="w-full px-2 py-1 text-[11px] font-mono bg-forge-surface border border-forge-border rounded text-forge-text focus:outline-none focus:border-forge-accent"
            >
              <option value="" disabled>
                Custom designation…
              </option>
              {SIZE_PRESETS.map((preset) => (
                <option key={preset.value} value={preset.value}>
                  {preset.label}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label htmlFor="ts-major" className="block text-[9px] font-mono uppercase text-forge-text-dim mb-1">
                Major Ø (mm)
              </label>
              <input
                id="ts-major"
                type="number"
                step="any"
                value={majorInput}
                onChange={(e) => setMajorInput(e.target.value)}
                className="w-full px-2 py-1 text-[11px] font-mono bg-forge-surface border border-forge-border rounded text-forge-text focus:outline-none focus:border-forge-accent"
              />
            </div>
            <div>
              <label htmlFor="ts-pitch" className="block text-[9px] font-mono uppercase text-forge-text-dim mb-1">
                Pitch (mm)
              </label>
              <input
                id="ts-pitch"
                type="number"
                step="any"
                value={pitchInput}
                onChange={(e) => setPitchInput(e.target.value)}
                className="w-full px-2 py-1 text-[11px] font-mono bg-forge-surface border border-forge-border rounded text-forge-text focus:outline-none focus:border-forge-accent"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label htmlFor="ts-length" className="block text-[9px] font-mono uppercase text-forge-text-dim mb-1">
                Length (mm)
              </label>
              <input
                id="ts-length"
                type="number"
                step="1"
                value={lengthInput}
                onChange={(e) => setLengthInput(e.target.value)}
                className="w-full px-2 py-1 text-[11px] font-mono bg-forge-surface border border-forge-border rounded text-forge-text focus:outline-none focus:border-forge-accent"
              />
            </div>
            <div>
              <label htmlFor="ts-profile" className="block text-[9px] font-mono uppercase text-forge-text-dim mb-1">
                Profile
              </label>
              <select
                id="ts-profile"
                value={profile}
                onChange={(e) => {
                  const next = e.target.value as ThreadProfileKind;
                  setProfile(next);
                  submitDraft({ profile: next });
                }}
                className="w-full px-2 py-1 text-[11px] font-mono bg-forge-surface border border-forge-border rounded text-forge-text focus:outline-none focus:border-forge-accent"
              >
                <option value="iso">ISO 60°</option>
                <option value="trapezoidal" disabled={part !== 'threaded_rod'}>
                  Trapezoidal 30°
                </option>
                <option value="acme" disabled={part !== 'threaded_rod'}>
                  Acme 29°
                </option>
              </select>
            </div>
          </div>
          {part !== 'threaded_rod' && (
            <p className="text-[9px] text-forge-text-muted leading-snug -mt-1.5">
              Trapezoidal and Acme forms are available when Fastener is set to Threaded rod / stud.
            </p>
          )}

          <div>
            <span className="block text-[9px] font-mono uppercase text-forge-text-dim mb-1">
              Handedness
            </span>
            <div className="grid grid-cols-2 gap-1.5" role="group" aria-label="Thread handedness">
              <button
                type="button"
                aria-pressed={!leftHand}
                onClick={() => {
                  setLeftHand(false);
                  submitDraft({ leftHand: false });
                }}
                className={`py-1 text-[10px] font-mono font-bold rounded border transition-colors ${
                  !leftHand
                    ? 'bg-forge-accent/20 text-forge-accent border-forge-accent/60'
                    : 'bg-forge-surface text-forge-text-dim border-forge-border hover:text-forge-text'
                }`}
              >
                Right-hand (RH)
              </button>
              <button
                type="button"
                aria-pressed={leftHand}
                onClick={() => {
                  setLeftHand(true);
                  submitDraft({ leftHand: true });
                }}
                className={`py-1 text-[10px] font-mono font-bold rounded border transition-colors ${
                  leftHand
                    ? 'bg-forge-accent/20 text-forge-accent border-forge-accent/60'
                    : 'bg-forge-surface text-forge-text-dim border-forge-border hover:text-forge-text'
                }`}
              >
                Left-hand (LH)
              </button>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label htmlFor="ts-display" className="block text-[9px] font-mono uppercase text-forge-text-dim mb-1">
                Geometry
              </label>
              <select
                id="ts-display"
                value={display}
                onChange={(e) => {
                  const next = e.target.value as ThreadDisplayKind;
                  setDisplay(next);
                  submitDraft({ display: next });
                }}
                className="w-full px-2 py-1 text-[11px] font-mono bg-forge-surface border border-forge-border rounded text-forge-text focus:outline-none focus:border-forge-accent"
              >
                <option value="helical">Helical mesh</option>
                <option value="simplified">Envelope only</option>
              </select>
            </div>
            {part !== 'threaded_rod' && (
              <div>
                <label htmlFor="ts-coverage" className="block text-[9px] font-mono uppercase text-forge-text-dim mb-1">
                  Coverage
                </label>
                <select
                  id="ts-coverage"
                  value={coverage}
                  onChange={(e) => {
                    const next = e.target.value as ThreadCoverageKind;
                    setCoverage(next);
                    submitDraft({ coverage: next });
                  }}
                  className="w-full px-2 py-1 text-[11px] font-mono bg-forge-surface border border-forge-border rounded text-forge-text focus:outline-none focus:border-forge-accent"
                >
                  <option value="partial">Partial</option>
                  <option value="full">Full</option>
                  <option value="none">None</option>
                </select>
              </div>
            )}
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-1.5 text-[10px] font-mono font-bold uppercase tracking-wider rounded bg-forge-accent/20 text-forge-accent border border-forge-accent/60 hover:bg-forge-accent/30 disabled:opacity-50"
          >
            {loading ? 'Generating section…' : 'Update section'}
          </button>

          <hr className="border-forge-border" />

          <div className="space-y-2">
            <span className="block text-[9px] font-mono uppercase text-forge-text-dim">
              Section cutting planes (φ)
            </span>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="ts-angle" className="block text-[9px] font-mono text-forge-text-muted mb-1">
                  Primary plane
                </label>
                <select
                  id="ts-angle"
                  value={angleDeg}
                  onChange={(e) => setAngleDeg(Number(e.target.value))}
                  className="w-full px-2 py-1 text-[11px] font-mono bg-forge-surface border border-forge-border rounded text-forge-text"
                >
                  {availableAngles.map((a) => (
                    <option key={a} value={a}>
                      {a}°
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="ts-compare-angle" className="block text-[9px] font-mono text-forge-text-muted mb-1">
                  Compare overlay
                </label>
                <select
                  id="ts-compare-angle"
                  value={compareAngleDeg === null ? 'none' : String(compareAngleDeg)}
                  onChange={(e) =>
                    setCompareAngleDeg(e.target.value === 'none' ? null : Number(e.target.value))
                  }
                  className="w-full px-2 py-1 text-[11px] font-mono bg-forge-surface border border-forge-border rounded text-forge-text"
                >
                  <option value="none">Off</option>
                  {availableAngles.map((a) => (
                    <option key={a} value={String(a)}>
                      {a}°
                    </option>
                  ))}
                </select>
              </div>
            </div>
            {refD1 !== null && (
              <label className="flex items-center gap-2 text-[10px] font-mono text-forge-text-dim cursor-pointer pt-1">
                <input
                  type="checkbox"
                  checked={showRefD1}
                  onChange={(e) => setShowRefD1(e.target.checked)}
                  className="accent-forge-teal"
                />
                Show ISO 68-1 d₁ ({refD1.toFixed(3)} mm)
              </label>
            )}
          </div>
        </form>

        {/* Main SVG viewport + readouts */}
        <div className="p-4 overflow-y-auto space-y-3 bg-forge-black/50">
          {/* Disclaimer strip */}
          <div className="flex items-start gap-2 px-3 py-2 rounded bg-forge-yellow/10 border border-forge-yellow/30 text-[10px] text-forge-text-dim leading-snug">
            <AlertTriangle size={13} className="text-forge-yellow shrink-0 mt-0.5" />
            <div>
              {section?.disclaimers && section.disclaimers.length > 0 ? (
                section.disclaimers.map((line, idx) => <p key={idx}>{line}</p>)
              ) : (
                <p>
                  Simplified flat-trapezoid thread preview from backend generator samples only.
                  No root fillet, tolerance class, fit verification, or load rating is claimed.
                </p>
              )}
            </div>
          </div>

          {/* Error / info / SVG drawing */}
          {error && (
            <div
              role="alert"
              className="px-3 py-3 rounded bg-forge-red/10 border border-forge-red/50 text-xs font-mono text-forge-red"
            >
              {error}
            </div>
          )}

          {infoMessage && !error && (
            <div
              role="status"
              className="px-3 py-3 rounded bg-forge-surface border border-forge-border-light text-xs font-mono text-forge-text-dim"
            >
              {infoMessage}
            </div>
          )}

          {!error && !infoMessage && !section && (
            <div
              role="status"
              className="h-[310px] flex items-center justify-center rounded bg-forge-dark border border-forge-border text-xs font-mono text-forge-text-muted"
            >
              {loading ? 'Waiting for backend generator section…' : 'No section data loaded.'}
            </div>
          )}

          {section && primarySlice && projection && (
            <div className="rounded bg-[#0b0c12] border border-forge-border-light p-2">
              <div className="flex flex-wrap items-center justify-between gap-2 px-2 pb-1 text-[9px] font-mono text-forge-text-dim">
                <span>
                  AXIAL SECTION · {section.nominal.designation} · {section.nominal.profile.toUpperCase()} ·{' '}
                  {section.nominal.hand === 'left' ? 'LH' : 'RH'} · φ = {primarySlice.angle_deg}°
                  {compareSlice ? ` (compare φ = ${compareSlice.angle_deg}°)` : ''}
                </span>
                <span>
                  1:1 ISOTROPIC · Z ∈ [{projection.zMin.toFixed(2)}, {projection.zMax.toFixed(2)}] mm ·{' '}
                  {section.source_generator}
                </span>
              </div>

              <svg
                role="img"
                data-testid="thread-section-svg"
                aria-label={`Axial thread section for ${section.nominal.designation} at ${primarySlice.angle_deg} degrees`}
                viewBox={`0 0 ${SVG_W} ${SVG_H}`}
                className="w-full h-auto max-h-[340px] block select-none"
              >
                <defs>
                  <pattern
                    id={hatchId}
                    width="8"
                    height="8"
                    patternUnits="userSpaceOnUse"
                    patternTransform="rotate(45)"
                  >
                    <line x1="0" y1="0" x2="0" y2="8" stroke="#33455e" strokeWidth="1" />
                  </pattern>
                  <marker
                    id={arrowId}
                    markerWidth="6"
                    markerHeight="6"
                    refX="5"
                    refY="3"
                    orient="auto"
                  >
                    <path d="M0,0 L6,3 L0,6 Z" fill="#00d4ff" />
                  </marker>
                  <marker
                    id={arrowStartId}
                    markerWidth="6"
                    markerHeight="6"
                    refX="1"
                    refY="3"
                    orient="auto"
                  >
                    <path d="M6,0 L0,3 L6,6 Z" fill="#00d4ff" />
                  </marker>
                </defs>

                {/* Subtle plot frame */}
                <rect
                  x={projection.ox}
                  y={projection.oy}
                  width={projection.usedW}
                  height={projection.usedH}
                  fill="#0e1118"
                  stroke="#1c2330"
                  strokeWidth="1"
                />

                {/* Solid cut polygon strictly from backend upper_mm + reversed lower_mm */}
                <polygon
                  data-testid="section-solid-polygon"
                  points={projection.polygonPts}
                  fill="#18212e"
                />
                <polygon points={projection.polygonPts} fill={`url(#${hatchId})`} />

                {/* Optional ISO 68-1 d1 reference guide (cq_warehouse) */}
                {showRefD1 && refD1 !== null && (
                  <g data-testid="ref-d1-lines" stroke="#00ccaa" strokeWidth="1" strokeDasharray="3 3">
                    <line
                      x1={projection.ox}
                      y1={projection.toY(refD1 / 2)}
                      x2={projection.ox + projection.usedW}
                      y2={projection.toY(refD1 / 2)}
                    />
                    <line
                      x1={projection.ox}
                      y1={projection.toY(-refD1 / 2)}
                      x2={projection.ox + projection.usedW}
                      y2={projection.toY(-refD1 / 2)}
                    />
                  </g>
                )}

                {/* Root diameter guides (measured) */}
                {activeMeasured?.minor_diameter_mm !== null &&
                  activeMeasured?.minor_diameter_mm !== undefined && (
                    <g stroke="#4b5e78" strokeWidth="0.8" strokeDasharray="2 3">
                      <line
                        x1={projection.ox}
                        y1={projection.toY(activeMeasured.minor_diameter_mm / 2)}
                        x2={projection.ox + projection.usedW}
                        y2={projection.toY(activeMeasured.minor_diameter_mm / 2)}
                      />
                      <line
                        x1={projection.ox}
                        y1={projection.toY(-activeMeasured.minor_diameter_mm / 2)}
                        x2={projection.ox + projection.usedW}
                        y2={projection.toY(-activeMeasured.minor_diameter_mm / 2)}
                      />
                    </g>
                  )}

                {/* Comparison plane overlay (dashed amber) */}
                {compareSlice && (
                  <g
                    data-testid="section-compare-overlay"
                    fill="none"
                    stroke="#ffcc00"
                    strokeWidth="1.2"
                    strokeDasharray="4 3"
                    opacity="0.9"
                  >
                    <polyline
                      data-testid="section-compare-upper"
                      points={projection.toPolyline(compareSlice.upper_mm)}
                    />
                    <polyline points={projection.toPolyline(compareSlice.lower_mm)} />
                  </g>
                )}

                {/* Primary contour polylines */}
                <polyline
                  data-testid="section-primary-upper"
                  points={projection.toPolyline(primarySlice.upper_mm)}
                  fill="none"
                  stroke="#e2ebf6"
                  strokeWidth="1.7"
                />
                <polyline
                  data-testid="section-primary-lower"
                  points={projection.toPolyline(primarySlice.lower_mm)}
                  fill="none"
                  stroke="#e2ebf6"
                  strokeWidth="1.7"
                />
                {/* Window cut end lines */}
                {primarySlice.upper_mm.length > 0 && primarySlice.lower_mm.length > 0 && (
                  <>
                    <line
                      x1={projection.toX(primarySlice.upper_mm[0][0])}
                      y1={projection.toY(primarySlice.upper_mm[0][1])}
                      x2={projection.toX(primarySlice.lower_mm[0][0])}
                      y2={projection.toY(primarySlice.lower_mm[0][1])}
                      stroke="#7b8fa8"
                      strokeWidth="1"
                      strokeDasharray="3 2"
                    />
                    <line
                      x1={projection.toX(primarySlice.upper_mm[primarySlice.upper_mm.length - 1][0])}
                      y1={projection.toY(primarySlice.upper_mm[primarySlice.upper_mm.length - 1][1])}
                      x2={projection.toX(primarySlice.lower_mm[primarySlice.lower_mm.length - 1][0])}
                      y2={projection.toY(primarySlice.lower_mm[primarySlice.lower_mm.length - 1][1])}
                      stroke="#7b8fa8"
                      strokeWidth="1"
                      strokeDasharray="3 2"
                    />
                  </>
                )}

                {/* Axial centerline (r = 0) */}
                <line
                  x1={projection.ox - 10}
                  y1={projection.toY(0)}
                  x2={projection.ox + projection.usedW + 10}
                  y2={projection.toY(0)}
                  stroke="#6b7f99"
                  strokeWidth="0.9"
                  strokeDasharray="10 3 2 3"
                />

                {/* Measured axial pitch dimension callout */}
                {pitchDimPair && activeMeasured?.major_diameter_mm !== null && activeMeasured?.major_diameter_mm !== undefined && (
                  <g fontFamily="JetBrains Mono, monospace" fontSize="9.5" fill="#00d4ff">
                    <line
                      x1={projection.toX(pitchDimPair.z1)}
                      y1={projection.toY(activeMeasured.major_diameter_mm / 2) - 2}
                      x2={projection.toX(pitchDimPair.z1)}
                      y2={projection.oy - 24}
                      stroke="#00d4ff"
                      strokeWidth="0.7"
                      opacity="0.7"
                    />
                    <line
                      x1={projection.toX(pitchDimPair.z2)}
                      y1={projection.toY(activeMeasured.major_diameter_mm / 2) - 2}
                      x2={projection.toX(pitchDimPair.z2)}
                      y2={projection.oy - 24}
                      stroke="#00d4ff"
                      strokeWidth="0.7"
                      opacity="0.7"
                    />
                    <line
                      x1={projection.toX(pitchDimPair.z1)}
                      y1={projection.oy - 19}
                      x2={projection.toX(pitchDimPair.z2)}
                      y2={projection.oy - 19}
                      stroke="#00d4ff"
                      strokeWidth="1"
                      markerStart={`url(#${arrowStartId})`}
                      markerEnd={`url(#${arrowId})`}
                    />
                    <text
                      x={(projection.toX(pitchDimPair.z1) + projection.toX(pitchDimPair.z2)) / 2}
                      y={projection.oy - 27}
                      textAnchor="middle"
                    >
                      P = {pitchDimPair.spacing.toFixed(3)} mm
                    </text>
                  </g>
                )}

                {/* Signed helix shift indicator between primary and comparison plane */}
                {compareShift &&
                  compareSlice &&
                  activeMeasured?.major_diameter_mm !== null &&
                  activeMeasured?.major_diameter_mm !== undefined && (
                    <g fontFamily="JetBrains Mono, monospace" fontSize="8.5" fill="#ffcc00">
                      <line
                        x1={projection.toX(compareShift.fromZ)}
                        y1={projection.oy - 8}
                        x2={projection.toX(compareShift.toZ)}
                        y2={projection.oy - 8}
                        stroke="#ffcc00"
                        strokeWidth="1.4"
                      />
                      <circle cx={projection.toX(compareShift.fromZ)} cy={projection.oy - 8} r="2" fill="#e2ebf6" />
                      <circle cx={projection.toX(compareShift.toZ)} cy={projection.oy - 8} r="2" fill="#ffcc00" />
                      <text
                        x={projection.ox + projection.usedW}
                        y={projection.oy - 40}
                        textAnchor="end"
                      >
                        Δz({primarySlice.angle_deg}°→{compareSlice.angle_deg}°) ={' '}
                        {fmtSignedMm(compareShift.deltaZ, 4)}
                      </text>
                    </g>
                  )}

                {/* Measured major diameter callout (right) */}
                {activeMeasured?.major_diameter_mm !== null &&
                  activeMeasured?.major_diameter_mm !== undefined && (
                    <g fontFamily="JetBrains Mono, monospace" fontSize="9" fill="#00d4ff">
                      <line
                        x1={projection.ox + projection.usedW + 4}
                        y1={projection.toY(activeMeasured.major_diameter_mm / 2)}
                        x2={projection.ox + projection.usedW + 24}
                        y2={projection.toY(activeMeasured.major_diameter_mm / 2)}
                        stroke="#00d4ff"
                        strokeWidth="0.7"
                        opacity="0.7"
                      />
                      <line
                        x1={projection.ox + projection.usedW + 4}
                        y1={projection.toY(-activeMeasured.major_diameter_mm / 2)}
                        x2={projection.ox + projection.usedW + 24}
                        y2={projection.toY(-activeMeasured.major_diameter_mm / 2)}
                        stroke="#00d4ff"
                        strokeWidth="0.7"
                        opacity="0.7"
                      />
                      <line
                        x1={projection.ox + projection.usedW + 18}
                        y1={projection.toY(activeMeasured.major_diameter_mm / 2)}
                        x2={projection.ox + projection.usedW + 18}
                        y2={projection.toY(-activeMeasured.major_diameter_mm / 2)}
                        stroke="#00d4ff"
                        strokeWidth="1"
                        markerStart={`url(#${arrowStartId})`}
                        markerEnd={`url(#${arrowId})`}
                      />
                      <text
                        x={projection.ox + projection.usedW + 26}
                        y={projection.toY(0) + 3}
                        textAnchor="start"
                      >
                        Ø{activeMeasured.major_diameter_mm.toFixed(3)}
                      </text>
                    </g>
                  )}

                {/* Measured minor diameter callout (left) */}
                {activeMeasured?.minor_diameter_mm !== null &&
                  activeMeasured?.minor_diameter_mm !== undefined && (
                    <g fontFamily="JetBrains Mono, monospace" fontSize="9" fill="#9fb3cc">
                      <line
                        x1={projection.ox - 24}
                        y1={projection.toY(activeMeasured.minor_diameter_mm / 2)}
                        x2={projection.ox - 4}
                        y2={projection.toY(activeMeasured.minor_diameter_mm / 2)}
                        stroke="#9fb3cc"
                        strokeWidth="0.7"
                        opacity="0.7"
                      />
                      <line
                        x1={projection.ox - 24}
                        y1={projection.toY(-activeMeasured.minor_diameter_mm / 2)}
                        x2={projection.ox - 4}
                        y2={projection.toY(-activeMeasured.minor_diameter_mm / 2)}
                        stroke="#9fb3cc"
                        strokeWidth="0.7"
                        opacity="0.7"
                      />
                      <line
                        x1={projection.ox - 18}
                        y1={projection.toY(activeMeasured.minor_diameter_mm / 2)}
                        x2={projection.ox - 18}
                        y2={projection.toY(-activeMeasured.minor_diameter_mm / 2)}
                        stroke="#9fb3cc"
                        strokeWidth="1"
                      />
                      <text x={projection.ox - 24} y={projection.toY(0) + 3} textAnchor="end">
                        Ø{activeMeasured.minor_diameter_mm.toFixed(3)}
                      </text>
                    </g>
                  )}

                {/* Flank angle badge + coordinate legend */}
                <text
                  x={projection.ox}
                  y={SVG_H - 14}
                  fontFamily="JetBrains Mono, monospace"
                  fontSize="8.5"
                  fill="#8888a0"
                >
                  +Z (mm) → · +R (φ={primarySlice.angle_deg}°) ↑ · −R (φ={primarySlice.lower_azimuth_deg}°) ↓
                </text>
                {activeMeasured?.profile_angle_deg !== null &&
                  activeMeasured?.profile_angle_deg !== undefined && (
                    <text
                      x={projection.ox + projection.usedW}
                      y={SVG_H - 14}
                      textAnchor="end"
                      fontFamily="JetBrains Mono, monospace"
                      fontSize="9"
                      fill="#e2ebf6"
                    >
                      α = {activeMeasured.profile_angle_deg.toFixed(2)}°
                    </text>
                  )}
                {isSimplifiedEnvelope && (
                  <text
                    x={projection.ox + projection.usedW / 2}
                    y={projection.toY(0) - 6}
                    textAnchor="middle"
                    fontFamily="JetBrains Mono, monospace"
                    fontSize="9.5"
                    fill="#ffcc00"
                  >
                    SMOOTH ENVELOPE — NO HELICAL TEETH
                  </text>
                )}

                {/* Compact end-view plane indicator (bottom-right outside plot) */}
                {(() => {
                  const cx = SVG_W - 34;
                  const cy = 28;
                  const r = 18;
                  const pRad = (primarySlice.angle_deg * Math.PI) / 180;
                  const px = Math.cos(pRad) * r;
                  const py = -Math.sin(pRad) * r;
                  const cRad = compareSlice ? (compareSlice.angle_deg * Math.PI) / 180 : null;
                  return (
                    <g aria-label="Section plane end view">
                      <circle cx={cx} cy={cy} r={r} fill="#0e1118" stroke="#3a4a63" strokeWidth="1" />
                      <circle cx={cx} cy={cy} r={r * 0.78} fill="none" stroke="#283548" strokeWidth="0.8" strokeDasharray="2 2" />
                      {cRad !== null && (
                        <line
                          x1={cx - Math.cos(cRad) * r}
                          y1={cy + Math.sin(cRad) * r}
                          x2={cx + Math.cos(cRad) * r}
                          y2={cy - Math.sin(cRad) * r}
                          stroke="#ffcc00"
                          strokeWidth="1"
                          strokeDasharray="2 2"
                        />
                      )}
                      <line
                        x1={cx - px}
                        y1={cy - py}
                        x2={cx + px}
                        y2={cy + py}
                        stroke="#00d4ff"
                        strokeWidth="1.2"
                      />
                      <circle cx={cx + px} cy={cy + py} r="2.2" fill="#00d4ff" />
                      <text
                        x={cx}
                        y={cy + r + 10}
                        textAnchor="middle"
                        fontFamily="JetBrains Mono, monospace"
                        fontSize="7"
                        fill="#8888a0"
                      >
                        {section.nominal.hand === 'left' ? 'LH CW→+Z' : 'RH CCW→+Z'}
                      </text>
                    </g>
                  );
                })()}
              </svg>
            </div>
          )}

          {/* Nominal vs Measured tables */}
          {section && primarySlice && activeMeasured && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div
                data-testid="nominal-table"
                className="rounded bg-forge-dark border border-forge-border p-3"
              >
                <h3 className="text-[10px] font-mono font-bold uppercase tracking-wider text-forge-text-dim mb-2 border-b border-forge-border pb-1">
                  Nominal inputs
                </h3>
                <dl className="grid grid-cols-[1fr_auto] gap-y-1 gap-x-3 text-[11px] font-mono">
                  <dt className="text-forge-text-muted">Designation</dt>
                  <dd>{section.nominal.designation}</dd>
                  <dt className="text-forge-text-muted">Axial pitch</dt>
                  <dd>{fmtMm(section.nominal.pitch_mm, 3)}</dd>
                  <dt className="text-forge-text-muted">Lead (starts = {section.nominal.starts})</dt>
                  <dd>{fmtMm(section.nominal.lead_mm, 3)}</dd>
                  <dt className="text-forge-text-muted">Major diameter</dt>
                  <dd>{fmtMm(section.nominal.major_diameter_mm, 3)}</dd>
                  <dt className="text-forge-text-muted">Profile / nominal angle</dt>
                  <dd>
                    {section.nominal.profile} · {fmtDeg(section.nominal.profile_angle_deg, 1)}
                  </dd>
                  <dt className="text-forge-text-muted">Hand</dt>
                  <dd>{section.nominal.hand === 'left' ? 'Left-hand' : 'Right-hand'}</dd>
                  <dt className="text-forge-text-muted">Threaded length</dt>
                  <dd>
                    {fmtMm(section.nominal.threaded_length_mm, 1)} / {fmtMm(section.nominal.length_mm, 1)}
                  </dd>
                  {section.nominal.iso_basic_pitch_diameter_mm !== null && (
                    <>
                      <dt className="text-forge-text-muted">ISO 68-1 basic d₂</dt>
                      <dd>{fmtMm(section.nominal.iso_basic_pitch_diameter_mm, 4)}</dd>
                    </>
                  )}
                  {section.nominal.iso_basic_minor_diameter_mm !== null && (
                    <>
                      <dt className="text-forge-text-muted">ISO 68-1 basic d₁</dt>
                      <dd>{fmtMm(section.nominal.iso_basic_minor_diameter_mm, 4)}</dd>
                    </>
                  )}
                </dl>
              </div>

              <div
                data-testid="measured-table"
                className="rounded bg-forge-dark border border-forge-border p-3"
              >
                <h3 className="text-[10px] font-mono font-bold uppercase tracking-wider text-forge-accent mb-2 border-b border-forge-border pb-1">
                  Measured (section samples · φ = {primarySlice.angle_deg}°)
                </h3>
                <dl className="grid grid-cols-[1fr_auto] gap-y-1 gap-x-3 text-[11px] font-mono">
                  <dt className="text-forge-text-muted">Axial pitch (mean)</dt>
                  <dd data-testid="measured-pitch">{fmtMm(activeMeasured.pitch_mm, 4)}</dd>
                  <dt className="text-forge-text-muted">Successive crests ({activeMeasured.crest_count})</dt>
                  <dd className="text-right">
                    {activeMeasured.crest_spacings_mm.length > 0
                      ? activeMeasured.crest_spacings_mm.map((s) => s.toFixed(3)).join(', ') + ' mm'
                      : '—'}
                  </dd>
                  <dt className="text-forge-text-muted">Major diameter</dt>
                  <dd data-testid="measured-major">{fmtMm(activeMeasured.major_diameter_mm, 4)}</dd>
                  <dt className="text-forge-text-muted">Minor diameter</dt>
                  <dd data-testid="measured-minor">{fmtMm(activeMeasured.minor_diameter_mm, 4)}</dd>
                  <dt className="text-forge-text-muted">Included flank angle</dt>
                  <dd data-testid="measured-angle">{fmtDeg(activeMeasured.profile_angle_deg, 2)}</dd>
                  <dt className="text-forge-text-muted">Crest flat width</dt>
                  <dd>{fmtMm(activeMeasured.crest_width_mm, 4)}</dd>
                  <dt className="text-forge-text-muted">Opposite-side offset</dt>
                  <dd>{fmtSignedMm(activeMeasured.opposite_side_offset_mm, 4)}</dd>
                  <dt className="text-forge-text-muted">Shift vs φ = 0°</dt>
                  <dd data-testid="measured-shift-0">{fmtSignedMm(activeMeasured.crest_shift_from_0deg_mm, 4)}</dd>
                  {compareSlice && (
                    <>
                      <dt className="text-forge-yellow">
                        Shift {primarySlice.angle_deg}°→{compareSlice.angle_deg}° (Δφ{' '}
                        {fmtAngleShiftDeg(primarySlice.angle_deg, compareSlice.angle_deg)})
                      </dt>
                      <dd data-testid="measured-compare-shift" className="text-forge-yellow">
                        {fmtSignedMm(compareShift?.deltaZ, 4)}
                      </dd>
                    </>
                  )}
                </dl>
              </div>
            </div>
          )}

          {/* Independent cross-checks & fingerprint */}
          {section && (
            <details className="rounded bg-forge-dark/70 border border-forge-border px-3 py-2 text-[10px] font-mono text-forge-text-dim">
              <summary className="cursor-pointer text-forge-text hover:text-forge-accent">
                Verification trace &amp; independent comparison ({section.fingerprint.slice(0, 12)})
              </summary>
              <div className="mt-2 space-y-2 leading-relaxed">
                <p>
                  <span className="text-forge-text-muted">Schema:</span> {section.schema} ·{' '}
                  <span className="text-forge-text-muted">Fingerprint:</span>{' '}
                  <span data-testid="section-fingerprint">{section.fingerprint}</span>
                  {partRevision ? ` · Part revision: ${partRevision}` : ''}
                </p>
                {section.mesh_check && (
                  <p>
                    <span className="text-forge-text-muted">Mesh-plane check ({section.mesh_check.method}, spt={section.mesh_check.spt}):</span>{' '}
                    pitch {fmtMm(section.mesh_check.pitch_mm, 4)}, major{' '}
                    {fmtMm(section.mesh_check.major_diameter_mm, 4)}, minor{' '}
                    {fmtMm(section.mesh_check.minor_diameter_mm, 4)}, shift 0°→90°{' '}
                    {fmtSignedMm(section.mesh_check.shift_0_to_90_mm, 4)}.{' '}
                    {section.mesh_check.note}
                  </p>
                )}
                {section.reference_comparison && (
                  <p>
                    <span className="text-forge-text-muted">
                      Reference ({section.reference_comparison.project}.{section.reference_comparison.symbol} @{' '}
                      {section.reference_comparison.revision.slice(0, 12)}, {section.reference_comparison.license}):
                    </span>{' '}
                    d₁ = {fmtMm(section.reference_comparison.cq_minor_diameter_d1_mm, 4)} (Forge − d₁ ={' '}
                    {fmtSignedMm(section.reference_comparison.delta_measured_minus_cq_d1_mm, 4)}), ISO d₃ ={' '}
                    {fmtMm(section.reference_comparison.iso_external_minor_d3_mm, 4)} (Forge − d₃ ={' '}
                    {fmtSignedMm(section.reference_comparison.delta_measured_minus_iso_d3_mm, 4)}).{' '}
                    {section.reference_comparison.explanation}
                  </p>
                )}
              </div>
            </details>
          )}
        </div>
      </div>
    </section>
  );
};
