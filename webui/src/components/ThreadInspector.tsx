import { useState } from 'react';

type Quantity = { value: number | string | null; unit: string; provenance: string; source?: string | null };
type Envelope = { kind: string | null; height?: Quantity; acrossFlats?: Quantity; diameter?: Quantity };
export type ThreadRecord = {
  name: string;
  schema: string;
  revision: string;
  partType: string;
  standard: string;
  material: { propertyClass: Quantity; density: Quantity };
  head: Envelope | null;
  drive: Envelope | null;
  shank: { length: Quantity; plainLength: Quantity } | null;
  ports: { thread: {
    designation: string; family: string; pitch: Quantity; lead: Quantity; starts: number; hand: string;
    flankAngle: Quantity; majorDiameter: Quantity; pitchDiameter: Quantity; minorDiameter: Quantity; length: Quantity;
    tolerance: { class: string | null; recognizedClass: boolean };
    display: { mode: string; profileMajorDiameter: Quantity | null; profileMinorDiameter: Quantity | null;
      smoothDiameter: Quantity | null; radialAllowance: Quantity };
  } }[];
};
export type ThreadSelection = { record: ThreadRecord; spec: Record<string, unknown> };
type Comparison = { verdict: string; nominalMatch: boolean | null; maxNominalOverlapM: number | null;
  issues: { code: string; detail: string }[]; notes: string[] };

function format(q: Quantity | null | undefined) {
  if (!q || q.value === null) return 'Unavailable';
  const fmt = (v: number) => Number(v.toFixed(4));
  if (typeof q.value === 'string') return q.value;
  if (q.unit === 'm') return `${fmt(q.value * 1000)} mm`;
  if (q.unit === 'rad') return `${fmt(q.value * 180 / Math.PI)}°`;
  return `${fmt(q.value)} ${q.unit}`;
}

function Row({ label, q }: { label: string; q: Quantity | null | undefined }) {
  return <div><span className="text-slate-400">{label}: </span>{format(q)}
    {q && <span className="text-slate-400"> · {q.provenance}{q.source ? ` · ${q.source}` : ''}</span>}
  </div>;
}

export default function ThreadInspector({ current, reference, setReference, meshSize }: {
  current: ThreadSelection;
  reference: ThreadSelection | null;
  setReference: (value: ThreadSelection | null) => void;
  meshSize?: number[];
}) {
  const [result, setResult] = useState<Comparison | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const { record } = current;
  const t = record.ports[0]?.thread;
  const canPin = t && ['hex_bolt', 'hex_nut', 'shcs'].includes(record.partType);
  const canCompare = reference && canPin && ((record.partType === 'hex_nut') !== (reference.record.partType === 'hex_nut'));
  const button = 'rounded border border-white/20 px-2 py-1 hover:bg-white/10 disabled:opacity-50';

  async function compare() {
    if (!reference) return;
    setBusy(true);
    setError('');
    setResult(null);
    try {
      const response = await fetch('/api/cad/thread-compatibility', {
        method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ a: reference.spec, b: current.spec }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `HTTP ${response.status}`);
      setResult(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return <section aria-label="Thread inspector" className="mt-3 space-y-2 border-t border-white/10 pt-3 text-[11px] text-slate-200">
    <h3 className="font-semibold text-amber-300">Thread inspector</h3>
    {t ? <>
      <div><strong>{t.designation}</strong> · {t.hand}-hand · {t.starts} start · {t.family.replace(/_/g, ' ')}</div>
      <div>Pitch {format(t.pitch)} · Lead {format(t.lead)} · Included flank angle {format(t.flankAngle)}</div>
      <div>Declared thread class: {t.tolerance.class || 'unknown'}{!t.tolerance.recognizedClass && ' (not verified)'}</div>
      <div>Rendered geometry: {t.display.mode} mesh proxy</div>
    </> : <div>No mating port: this part has no threaded coverage.</div>}
    <details>
      <summary className="cursor-pointer text-amber-200">Dimensions, display measurements and sources</summary>
      <div>{record.schema} · {record.standard}</div>
      <div className="break-all text-slate-400">Part revision: {record.revision}</div>
      {t && <>
        <Row label="Nominal lead" q={t.lead} />
        <Row label="Nominal major diameter" q={t.majorDiameter} />
        <Row label="Basic profile pitch diameter" q={t.pitchDiameter} />
        <Row label="Basic profile minor diameter" q={t.minorDiameter} />
        <Row label="Modeled thread length" q={t.length} />
        {t.display.mode === 'helical' ? <>
          <Row label="Display profile major diameter (not measured)" q={t.display.profileMajorDiameter} />
          <Row label="Display profile minor diameter (not measured)" q={t.display.profileMinorDiameter} />
        </> : <Row label="Smooth display diameter" q={t.display.smoothDiameter} />}
        <Row label="Radial display allowance (not a tolerance)" q={t.display.radialAllowance} />
        <div>Manufactured thread measurements and diameter limits: unavailable</div>
      </>}
      {meshSize && <div>Measured overall display mesh bounds: {meshSize.join(' × ')} mm (X × Y × Z)</div>}
      {record.head && <Row label="Head/body width" q={record.head.acrossFlats ?? record.head.diameter} />}
      {record.head && <Row label="Head/body height" q={record.head.height} />}
      {record.shank && <Row label="Shank length" q={record.shank.length} />}
      <div>Drive: {record.drive?.kind?.replace(/_/g, ' ') ?? 'not modeled'}
        {record.drive?.acrossFlats ? ` · ${format(record.drive.acrossFlats)} across flats` : ''}</div>
      <Row label="Fastener property class" q={record.material.propertyClass} />
      <Row label="Catalogue material density" q={record.material.density} />
    </details>
    {canPin && <button className={button} onClick={() => setReference(current)}>Pin as mating reference</button>}
    {reference && <div className="space-y-1">
      <div>Reference: {reference.record.name} · {reference.record.ports[0]?.thread.hand}-hand
        {' '}({reference.record.ports[0]?.thread.tolerance.class || 'unknown class'})</div>
      <button className={button} onClick={() => setReference(null)}>Clear reference</button>
      {canCompare ? <button className={`${button} ml-1`} disabled={busy} onClick={() => void compare()}>
        {busy ? 'Comparing…' : 'Compare threads'}
      </button> : <div>Insert the complementary bolt or nut to compare.</div>}
    </div>}
    {error && <div role="alert">Thread comparison failed: {error}</div>}
    {result && <div role="status">
      <strong>{result.verdict === 'compatible' ? 'Nominally compatible' :
        result.verdict === 'incompatible' ? 'Incompatible' : 'Fit undetermined'}</strong>
      {result.issues.map(issue => <div key={issue.code}>{issue.detail}</div>)}
      {result.maxNominalOverlapM !== null &&
        <div>Maximum nominal overlap (unplaced): {format({ value: result.maxNominalOverlapM, unit: 'm', provenance: 'derived' })}</div>}
      {result.notes.map(note => <div key={note}>{note}</div>)}
    </div>}
  </section>;
}
