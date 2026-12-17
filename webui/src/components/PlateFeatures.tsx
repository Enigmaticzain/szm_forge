type CenterDatum = { kind: 'center_datum'; id: string; inputs: [string] };
type Hole = {
  kind: 'hole'; id: string; inputs: [string, string];
  diameter_mm: number; extent: 'through_all'; suppressed: boolean;
};

export type Plate = {
  kind: 'plate';
  extrusion: { kind: 'sketch'; points: number[][]; height: number; holes: [] };
  history: { extrusion_id: string; features: (CenterDatum | Hole)[] };
};

export type Bore = {
  feature_id: string; face_ref: string; diameter_mm: number;
  center_mm: [number, number, number]; z_range_mm: [number, number];
};

function newHole(target: string, datum: string): Hole {
  return {
    kind: 'hole', id: 'hole-1', inputs: [target, datum],
    diameter_mm: 9, extent: 'through_all', suppressed: false,
  };
}

// IDs are scoped to a CAD document. Only the service resolves the center and cuts the solid.
export function newPlate(points = [[0, 0], [100, 0], [100, 60], [0, 60]], thickness = 6): Plate {
  return {
    kind: 'plate',
    extrusion: { kind: 'sketch', points, height: thickness, holes: [] },
    history: {
      extrusion_id: 'extrude-1',
      features: [
        { kind: 'center_datum', id: 'center-1', inputs: ['extrude-1'] },
        newHole('extrude-1', 'center-1'),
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
  const { target, hole, datum, broken, missing } = plateReferences(plate);
  const xs = extrusion.points.map(p => p[0]);
  const ys = extrusion.points.map(p => p[1]);
  const x = Math.min(...xs), y = Math.min(...ys);
  const width = Math.max(...xs) - x, height = Math.max(...ys) - y;

  function resize(w: number, h: number) {
    // Keep the authored lower left corner fixed, including offset sketches.
    const points = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
    onEdit({ ...plate, extrusion: { ...extrusion, points } });
  }

  function editFeatures(features: Plate['history']['features']) {
    onEdit({ ...plate, history: { ...history, features } });
  }

  function editHole(patch: Partial<Hole>) {
    editFeatures(history.features.map(f => f.kind === 'hole' ? { ...f, ...patch } : f));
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
    <fieldset disabled={disabled} className="col-span-2 min-w-0 space-y-2 text-[11px] text-slate-200">
      <div className="grid grid-cols-3 gap-2">
        {dimension('Width X', width, w => resize(w, height))}
        {dimension('Height Y', height, h => resize(width, h))}
        {dimension('Thickness', extrusion.height, n => onEdit({ ...plate, extrusion: { ...extrusion, height: n } }))}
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
    </fieldset>
  );
}
