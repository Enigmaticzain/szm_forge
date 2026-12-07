import { useState } from 'react';
import { useProject } from '../store/ProjectContext';
import { capabilities, previewEngineeringTask, type GroundedPreview } from '../engineering/groundedTools';

export function GroundedEngineeringPanel() {
  const { readEngineeringSnapshot, applyEngineeringBox, undoEngineeringBox } = useProject();
  const [intent, setIntent] = useState('');
  const [preview, setPreview] = useState<GroundedPreview | null>(null);
  const [message, setMessage] = useState('');
  const [insertionId, setInsertionId] = useState<string | null>(null);
  const [record, setRecord] = useState(false);
  const [counts, setCounts] = useState({ previews: 0, inserts: 0 });
  const [pending, setPending] = useState(false);

  const review = async () => {
    setPreview(null);
    setMessage('');
    setPending(true);
    try {
      setPreview(await previewEngineeringTask(intent, readEngineeringSnapshot()));
      if (record) setCounts(prev => ({ ...prev, previews: prev.previews + 1 }));
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Preview unavailable.');
    } finally {
      setPending(false);
    }
  };

  const confirm = () => {
    if (preview?.task.kind !== 'box') return;
    try {
      const id = applyEngineeringBox(preview.task.box, preview.fingerprint, true);
      setInsertionId(id);
      setMessage(`Added scene part ${id}.`);
      if (record) setCounts(prev => ({ ...prev, inserts: prev.inserts + 1 }));
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Insertion unavailable.');
    }
    setPreview(null);
  };

  return (
    <section className="space-y-2 rounded border border-forge-border p-3 text-xs text-forge-text" aria-label="Grounded engineering">
      <h2 className="font-bold">Grounded engineering</h2>
      <label className="block">Engineering request
        <input className="block w-full rounded border border-forge-border bg-forge-black p-2"
          value={intent} disabled={pending}
          placeholder="Inspect project"
          onChange={event => { setIntent(event.currentTarget.value); setPreview(null); }} />
      </label>
      <button className="rounded border border-forge-border px-2 py-1" onClick={() => void review()} disabled={pending}>Preview request</button>
      {preview && <div className="space-y-1">
        <p className="break-all">Project snapshot SHA-256 {preview.revision}</p>
        <p>{preview.memberCount} structural members</p>
        {preview.evidence.length ? <ul>{preview.evidence.map(part => <li key={part.id}>
          {part.name} · {part.id} · {part.materialId ?? 'Material unavailable'}
        </li>)}</ul> : <p>No scene parts in this snapshot.</p>}
        {preview.task.kind === 'box' && <>
          <p>Rule-based box · {preview.task.box.xMm} × {preview.task.box.yMm} × {preview.task.box.zMm} mm · {preview.task.volumeMm3} mm³ analytical volume</p>
          <p>Insert a scene primitive at the origin. Material and solver results are unavailable.</p>
          <button className="rounded border border-forge-accent px-2 py-1" onClick={confirm}>Confirm box insertion</button>
        </>}
      </div>}
      {insertionId && <button className="rounded border border-forge-border px-2 py-1" onClick={() => {
        try {
          undoEngineeringBox(insertionId);
          setMessage('Box insertion undone.');
        } catch (error) {
          setMessage(error instanceof Error ? error.message : 'Undo unavailable.');
        }
        setInsertionId(null);
        setPreview(null);
      }}>Undo box insertion</button>}
      {message && <p role="status">{message}</p>}
      <details><summary>Capability availability</summary>
        <ul>{capabilities.map(item => <li key={item.id}>{item.name} · {item.status}</li>)}</ul>
      </details>
      <label><input type="checkbox" checked={record} disabled={pending} onChange={event => {
        setRecord(event.currentTarget.checked);
        setCounts({ previews: 0, inserts: 0 });
      }} /> Count these tool actions while this panel is open</label>
      {record && <p>{counts.previews} previews · {counts.inserts} insertions. Counts stay in memory and clear when disabled or closed.</p>}
    </section>
  );
}
