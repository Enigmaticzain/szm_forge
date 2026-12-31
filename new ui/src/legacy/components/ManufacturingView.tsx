import UnavailablePanel from './UnavailablePanel';

export default function ManufacturingView() {
  return (
    <UnavailablePanel
      title="Manufacturing analysis unavailable"
      message="No validated toolpath, process state, inspection result, or manufacturing recommendation is available."
      detail="The legacy animated process demonstration is not a manufacturing solver output."
    />
  );
}
