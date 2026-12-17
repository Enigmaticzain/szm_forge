/**
 * Plate feature editor (3.001).
 *
 * Edits the two-feature history of a plate document: a center datum placed on
 * the extrusion's midplanes and a through-all hole referenced to it. The
 * service (not this component) owns the geometry: this editor only produces
 * the next authored definition and never stores derived answers. IDs are
 * scoped to one CAD document; the extrusion's stable feature_id is reused as
 * the history's root so the datum and hole can follow dimension edits.
 */
type CenterDatum = { kind: 'center_datum'; id: string; inputs: [string] };
type Hole = {
  kind: 'hole'; id: string; inputs: [string, string];
  diameter_mm: number; extent: 'through_all'; suppressed: boolean;
};

export type PlateExtrusion = {
  kind: 'extrusion';
  feature_id: string;
  sketch_ref: { document_id: string; revision: number };
  profile: {
    kind: 'sketch';
    points: number[][];
    height: number;
    closed: boolean;
    holes: { center: number[]; radius: number }[];
  };
  thickness: number;
  direction: 'positive' | 'negative' | 'symmetric';
  suppressed: boolean;
};

export type Plate = {
  kind: 'plate';
  extrusion: PlateExtrusion;
  history: { extrusion_id: string; features: (CenterDatum | Hole)[] };
};

export type Bore = {
  feature_id: string; face_ref: string; diameter_mm: number;
  center_mm: [number, number, number]; z_range_mm: [number, number];
};

export function newHole(target: string, datum: string): Hole {
  return {
    kind: 'hole', id: 'hole-1', inputs: [target, datum],
    diameter_mm: 9, extent: 'through_all', suppressed: false,
  };
}

/**
 * Wrap a saved extrusion feature as a plate: a center datum on its midplanes
 * plus one through-all 9 mm hole. The extrusion keeps its own stable
 * feature_id; only the history is new.
 */
export function makePlateFromExtrusion(extrusion: Record<string, unknown>, diameterMm = 9): Plate {
  const target = String(extrusion.feature_id ?? '');
  const datumId = 'center-1';
  const plate = extrusion as unknown as PlateExtrusion;
  const hole = { ...newHole(target, datumId), diameter_mm: diameterMm };
  return {
    kind: 'plate',
    extrusion: plate,
    history: {
      extrusion_id: target,
      features: [
        { kind: 'center_datum', id: datumId, inputs: [target] },
        hole,
      ],
    },
  };
}

export function plateReferences(plate: Plate) {
  const { extrusion_id: target, features } = plate.history;
  const hole = features.find(f => f.kind === 'hole');
  const datum = features.find(f => f.kind === 'center_datum');
  const ids = new Set([target, ...features.map(f => f.id)]);
  const broken = features.find(f => f.inputs.some(ref => !ids.has(ref)));
  return { target, hole, datum, broken, missing: broken?.inputs.find(ref => !ids.has(ref)) };
}

type Props = {
  plate: Plate;
  selected: string;
  onSelect: (id: string) => void;
  onEdit: (plate: Plate) => void;
  disabled: boolean;
};

export default function PlateFeatures({ plate, selected, onSelect, onEdit, disabled }: Props) {
  const { extrusion, history } = plate;
  const profile = extrusion.profile;
  const { target, hole, datum, broken, missing } = plateReferences(plate);
  const xs = profile.points.map(p => p[0]);
  const ys = profile.points.map(p => p[1]);
  const x = Math.min(...xs), y = Math.min(...ys);
  const width = Math.max(...xs) - x, height = Math.max(...ys) - y;

  function resize(w: number, h: number) {
    // Keep the authored lower left corner fixed, including offset sketches.
    const points = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
    onEdit({ ...plate, extrusion: { ...extrusion, profile: { ...profile, points } } });
  }

  function setThickness(thickness: number) {
    onEdit({ ...plate, extrusion: { ...extrusion, thickness } });
  }

  function editFeatures(features: Plate['history']['features']) {
    onEdit({ ...plate, history: { ...history, features } });
  }

  function editHole(patch: Partial<Hole>) {
    editFeatures(history.features.map(f => (f.kind === 'hole' ? { ...f, ...patch } : f)));
  }

  function attach() {
    // Explicit repair: reuse the orphaned reference or rebind to the existing datum.
    const id = datum?.id ?? hole?.inputs[1] ?? 'center-1';
    const cut = hole ?? newHole(target, id);
    editFeatures([
      { kind: 'center_datum', id, inputs: [target] },
      { ...cut, inputs: [target, id] },
    ]);
    onSelect(cut.id);
  }

  const dimension = (name: string, value: number, change: (n: number) => void) => (
    <label className="block min-w-0 text-[10px] text-slate-400">
      {name} (mm)
      <input type="number" min="0" step="any" value={value || ''}
        className="mt-1 w-full rounded bg-slate-800 px-2 py-1 font-mono text-[12px] text-slate-100"
        onChange={e => change(Math.max(0, Number(e.target.value)))} />
    </label>
  );
  const row = (id: string, name: string) => (
    <button type="button" aria-pressed={id === selected} onClick={() => onSelect(id)}
      className={`flex w-full justify-between gap-2 rounded px-2 py-1 text-left ${
        broken?.id === id ? 'bg-rose-900/50 text-rose-100' :
        id === selected ? 'bg-cyan-900/60 text-cyan-100' : 'text-slate-300 hover:bg-white/5'
      }`}>
      <span className="shrink-0">{name}</span>
      <span className="truncate font-mono text-[10px] opacity-80" title={id}>{id}</span>
    </button>
  );
  const action = 'rounded border border-white/15 px-2 py-1 hover:bg-white/10';

  return (
    <fieldset disabled={disabled} className="mt-2 col-span-2 min-w-0 space-y-2 border-t border-white/10 pt-2 text-[11px] text-slate-200">
      <legend className="text-xs">Plate features · datum-referenced bore</legend>
      <div className="grid grid-cols-3 gap-2">
        {dimension('Width X', width, w => resize(w, height))}
        {dimension('Height Y', height, h => resize(width, h))}
        {dimension('Thickness', extrusion.thickness, setThickness)}
      </div>
      <div className="space-y-0.5 rounded border border-white/10 bg-black/20 p-1">
        {row(target, 'Plate extrusion')}
        {datum && row(datum.id, 'Center · X/Y midplanes')}
        {hole && row(hole.id, hole.suppressed ? 'Hole · suppressed' : 'Hole · through all')}
      </div>
      {broken && (
        <div role="alert" className="break-words rounded border border-rose-400/40 bg-rose-950/50 p-2 text-rose-200">
          {broken.id} needs repair: missing reference {missing}. Measurements invalidated.
        </div>
      )}
      {hole && <div className="flex items-end gap-2">
        {dimension('Diameter', hole.diameter_mm, n => editHole({ diameter_mm: n }))}
        <button type="button" className={`${action} shrink-0`} onClick={() => editHole({ suppressed: !hole.suppressed })}>
          {hole.suppressed ? 'Unsuppress hole' : 'Suppress hole'}
        </button>
      </div>}
      {broken || !hole ? (
        <button type="button" className={`${action} text-cyan-200`} onClick={attach}>
          {broken ? 'Repair center datum' : 'Drill center hole'}
        </button>
      ) : (
        <button type="button" className={`${action} text-slate-300`} onClick={() => {
          editFeatures([hole]);
          onSelect(hole.id);
        }}>Delete center datum</button>
      )}
      <p className="text-[10px] text-slate-400">
        The bore follows the center datum at build time. Save to persist; products refuse to build while a reference is missing.
      </p>
    </fieldset>
  );
}
