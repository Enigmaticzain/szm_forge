import React, { useEffect, useMemo, useState } from 'react';
import { FurnitureWorkshopPanel } from './FurnitureWorkshopPanel';
import { useProject } from '../store/ProjectContext';
import { useForgeStore } from '../store/ForgeStoreContext';
import { IsometricGearViewer } from './mechanical/IsometricGearViewer';
import { calculateGearboxOperatingPoint } from './mechanical/gearboxOperatingPoint';
import { OUTPUT_GEAR_TEETH_RANGE, withOutputGearTeeth } from './mechanical/gearTrainModel';

const initialStudy = { rpm: '1440', torque: '10', efficiency: '95', teeth: '48' };
const format = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });
const fields = [
  { key: 'rpm', label: 'Input speed (RPM)', min: 0, step: 'any' },
  { key: 'torque', label: 'Input torque (N·m)', min: 0, step: 'any' },
  { key: 'efficiency', label: 'Assumed efficiency (%)', min: 0, max: 100, step: 'any' },
  { key: 'teeth', label: 'Output gear teeth (G4)', ...OUTPUT_GEAR_TEETH_RANGE, step: 1 },
] as const;

function readNumber(value: string) {
  return value.trim() === '' ? NaN : Number(value);
}

export const MechanicalWorkspace: React.FC = () => {
  const { setImportDialogOpen } = useForgeStore();
  const { gearboxStudy, updateGearboxStudy } = useProject();
  const [study, setStudy] = useState(() => gearboxStudy ? {
    rpm: String(gearboxStudy.inputRpm), torque: String(gearboxStudy.inputTorqueNm),
    efficiency: String(gearboxStudy.efficiency * 100), teeth: String(gearboxStudy.outputTeeth),
  } : initialStudy);
  const hasStudy = gearboxStudy !== undefined;
  useEffect(() => {
    if (!hasStudy) setStudy(initialStudy);
  }, [hasStudy]);

  const editStudy = (next: typeof initialStudy) => {
    setStudy(next);
    updateGearboxStudy({
      inputRpm: readNumber(next.rpm), inputTorqueNm: readNumber(next.torque),
      efficiency: readNumber(next.efficiency) / 100, outputTeeth: readNumber(next.teeth),
    });
  };
  const inputRpm = readNumber(study.rpm);
  const model = useMemo(() => withOutputGearTeeth(readNumber(study.teeth)), [study.teeth]);
  const result = model
    ? calculateGearboxOperatingPoint(model, {
        inputRpm,
        inputTorqueNm: readNumber(study.torque),
        efficiency: readNumber(study.efficiency) / 100,
      })
    : { ok: false as const, error: 'Enter a whole output tooth count from 16 to 64.' };

  return (
    <div className="h-full w-full overflow-auto bg-forge-dark/50 lg:grid lg:grid-cols-[17rem_minmax(0,1fr)]">
      <section aria-labelledby="gearbox-study" className="border-b border-forge-border px-4 py-3 lg:border-b-0 lg:border-r">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="gearbox-study" className="text-sm font-semibold text-forge-text">Gearbox study</h2>
          <button
            type="button"
            onClick={() => editStudy(initialStudy)}
            className="rounded border border-forge-border px-2 py-1 text-xs text-forge-text"
          >Reset</button>
        </div>
        <div className="mt-3 grid grid-cols-2 gap-2">
          {fields.map(({ key, label, ...bounds }) => (
            <label key={key} className="flex flex-col gap-1 text-xs text-forge-text">
              {label}
              <input
                type="number"
                {...bounds}
                value={study[key]}
                onChange={event => editStudy({ ...study, [key]: event.currentTarget.value })}
                className="w-full rounded border border-forge-border bg-forge-black px-2 py-1 font-mono text-forge-text"
              />
            </label>
          ))}
        </div>
        {!gearboxStudy && result.ok && (
          <button type="button" onClick={() => editStudy(study)} className="mt-2 rounded border border-forge-border px-2 py-1 text-xs">
            Add study to project
          </button>
        )}
        {gearboxStudy && <p className="mt-2 text-xs text-forge-text-dim">Study revision {gearboxStudy.revision}</p>}
        <p className="mt-2 text-xs text-forge-text-dim">
          Steady-state estimate. Efficiency is an assumption. Readouts show operating speed. Play the schematic at a separate inspection speed.
        </p>
        {result.ok ? (
          <dl className="mt-3 space-y-2 text-xs text-forge-text">
            {[
              ['Reduction', `${format.format(result.reduction)}:1`],
              ['Output direction', result.direction === 'same' ? 'Same as input' : 'Opposite to input'],
              ['Output speed', `${format.format(result.outputRpm)} RPM`],
              ['Ideal output torque', `${format.format(result.idealOutputTorqueNm)} N·m`],
              ['Output torque at assumed efficiency', `${format.format(result.outputTorqueNm)} N·m`],
              ['Input power', `${format.format(result.inputPowerW)} W`],
              ['Output power at assumed efficiency', `${format.format(result.outputPowerW)} W`],
            ].map(([label, value]) => (
              <div key={label} className="flex justify-between gap-2">
                <dt>{label}</dt>
                <dd className="shrink-0 text-right font-mono text-forge-accent">
                  <output aria-label={label}>{value}</output>
                </dd>
              </div>
            ))}
          </dl>
        ) : <p role="alert" className="mt-3 text-xs text-forge-red">{result.error} The project retains the last valid inputs.</p>}
        <p className="mt-3 text-xs text-forge-text-dim">
          Illustrative gear geometry. Strength, contact, clearance and thermal checks are unavailable for this study.
        </p>
        <button
          type="button"
          onClick={() => setImportDialogOpen(true)}
          className="mt-3 rounded border border-forge-green/40 px-2 py-1 text-xs text-forge-green"
        >Import scene component</button>
      </section>

      <div className="min-h-[24rem] min-w-0 lg:h-full">
        {model && <IsometricGearViewer model={model} inputRpm={result.ok ? inputRpm : null} startPaused />}
      </div>
      <div className="lg:col-span-2"><FurnitureWorkshopPanel /></div>
    </div>
  );
};
