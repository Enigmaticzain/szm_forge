import React, { useEffect, useMemo, useRef, useState } from 'react';
import { FurnitureWorkshopPanel } from './FurnitureWorkshopPanel';
import { useProject } from '../store/ProjectContext';
import { useForgeStore } from '../store/ForgeStoreContext';
import { IsometricGearViewer } from './mechanical/IsometricGearViewer';
import {
  calculateGearboxOperatingPoint,
  type GearboxStudyInput,
} from './mechanical/gearboxOperatingPoint';
import {
  KINEMATIC_DISCLAIMER,
  OUTPUT_TEETH_ERROR,
  compareGearRatios,
  formatDeltaWithPercent,
  formatNumber,
  formatSigned,
  parseOutputGearTeeth,
  type ShaftKinematics,
} from './mechanical/gearComparison';
import { OUTPUT_GEAR_TEETH_RANGE, withOutputGearTeeth } from './mechanical/gearTrainModel';

const initialStudy = { rpm: '1440', torque: '10', efficiency: '95', teeth: '48' };
type StudyForm = typeof initialStudy;

const format = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });
const fields = [
  { key: 'rpm', label: 'Input speed (RPM)', min: 0, step: 'any' },
  { key: 'torque', label: 'Input torque (N·m)', min: 0, step: 'any' },
  { key: 'efficiency', label: 'Assumed efficiency (%)', min: 0, max: 100, step: 'any' },
  { key: 'teeth', label: 'Output gear teeth (G4)', ...OUTPUT_GEAR_TEETH_RANGE, step: 1 },
] as const;

interface PinnedBaseline {
  input: GearboxStudyInput;
  id: string | null;
  revision: number | null;
}

function readNumber(value: string) {
  return value.trim() === '' ? NaN : Number(value);
}

function studyToForm(study: GearboxStudyInput): StudyForm {
  return {
    rpm: String(study.inputRpm),
    torque: String(study.inputTorqueNm),
    efficiency: String(Number((study.efficiency * 100).toPrecision(12))),
    teeth: String(study.outputTeeth),
  };
}

function formMatchesStudy(form: StudyForm, study: GearboxStudyInput): boolean {
  return readNumber(form.rpm) === study.inputRpm
    && readNumber(form.torque) === study.inputTorqueNm
    && readNumber(form.efficiency) / 100 === study.efficiency
    && readNumber(form.teeth) === study.outputTeeth;
}

function formatShaftSpeedCell(shaft: ShaftKinematics): string {
  const speed = shaft.signedRpm === 0
    ? '0 RPM'
    : `${formatSigned(shaft.signedRpm, 2)} RPM`;
  return shaft.direction === 'reverse' ? `${speed} (rev)` : speed;
}

export const MechanicalWorkspace: React.FC = () => {
  const { setImportDialogOpen } = useForgeStore();
  const { gearboxStudy, updateGearboxStudy } = useProject();
  const [study, setStudy] = useState<StudyForm>(() => (
    gearboxStudy ? studyToForm(gearboxStudy) : initialStudy
  ));
  const [pinnedBaseline, setPinnedBaseline] = useState<PinnedBaseline | null>(null);
  const [previewTeethInput, setPreviewTeethInput] = useState('');
  const [comparisonNotice, setComparisonNotice] = useState<string | null>(null);
  const [viewerPlaying, setViewerPlaying] = useState(false);
  const [resetSignal, setResetSignal] = useState(0);

  const syncedStudyKeyRef = useRef<string>(
    gearboxStudy ? `${gearboxStudy.id}:${gearboxStudy.revision}` : 'none',
  );
  const syncedStudyIdRef = useRef<string | null>(gearboxStudy?.id ?? null);
  const applyingComparisonRef = useRef(false);

  useEffect(() => {
    const nextKey = gearboxStudy ? `${gearboxStudy.id}:${gearboxStudy.revision}` : 'none';
    if (nextKey === syncedStudyKeyRef.current) return;
    const idChanged = (gearboxStudy?.id ?? null) !== syncedStudyIdRef.current;
    syncedStudyKeyRef.current = nextKey;
    syncedStudyIdRef.current = gearboxStudy?.id ?? null;

    if (!gearboxStudy) {
      setStudy(initialStudy);
    } else {
      setStudy(current => (idChanged || !formMatchesStudy(current, gearboxStudy)
        ? studyToForm(gearboxStudy)
        : current));
    }

    if (applyingComparisonRef.current) {
      applyingComparisonRef.current = false;
    } else {
      setPinnedBaseline(null);
      setPreviewTeethInput('');
    }
  }, [gearboxStudy]);

  const isComparing = pinnedBaseline !== null;

  const editStudy = (next: StudyForm) => {
    setStudy(next);
    setComparisonNotice(null);
    updateGearboxStudy({
      inputRpm: readNumber(next.rpm),
      inputTorqueNm: readNumber(next.torque),
      efficiency: readNumber(next.efficiency) / 100,
      outputTeeth: readNumber(next.teeth),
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
    : { ok: false as const, error: OUTPUT_TEETH_ERROR };

  const baselineModel = useMemo(
    () => (pinnedBaseline ? withOutputGearTeeth(pinnedBaseline.input.outputTeeth) : null),
    [pinnedBaseline],
  );
  const parsedPreviewTeeth = useMemo(
    () => (isComparing ? parseOutputGearTeeth(previewTeethInput) : null),
    [isComparing, previewTeethInput],
  );
  const previewInvalid = isComparing && parsedPreviewTeeth === null;

  const comparison = useMemo(() => {
    if (!pinnedBaseline || parsedPreviewTeeth === null) return null;
    const evaluated = compareGearRatios({
      baselineTeeth: pinnedBaseline.input.outputTeeth,
      candidateTeeth: parsedPreviewTeeth,
      inputRpm: pinnedBaseline.input.inputRpm,
      inputTorqueNm: pinnedBaseline.input.inputTorqueNm,
      efficiency: pinnedBaseline.input.efficiency,
    });
    return evaluated.ok ? evaluated : null;
  }, [pinnedBaseline, parsedPreviewTeeth]);

  const canStartComparison = Boolean(model && result.ok);
  const canApplyComparison = Boolean(isComparing && !previewInvalid && comparison?.changed);

  const startComparison = () => {
    if (!model || !result.ok) return;
    const input: GearboxStudyInput = gearboxStudy
      ? {
          inputRpm: gearboxStudy.inputRpm,
          inputTorqueNm: gearboxStudy.inputTorqueNm,
          efficiency: gearboxStudy.efficiency,
          outputTeeth: gearboxStudy.outputTeeth,
        }
      : {
          inputRpm,
          inputTorqueNm: readNumber(study.torque),
          efficiency: readNumber(study.efficiency) / 100,
          outputTeeth: readNumber(study.teeth),
        };
    setPinnedBaseline({
      input,
      id: gearboxStudy?.id ?? null,
      revision: gearboxStudy?.revision ?? null,
    });
    setPreviewTeethInput(String(input.outputTeeth));
    setComparisonNotice(null);
  };

  const handlePreviewTeethChange = (nextValue: string) => {
    setPreviewTeethInput(nextValue);
    if (parseOutputGearTeeth(nextValue) === null) {
      setViewerPlaying(false);
    }
  };

  const resetPreview = () => {
    if (!pinnedBaseline) return;
    setPreviewTeethInput(String(pinnedBaseline.input.outputTeeth));
    setViewerPlaying(false);
    setResetSignal(n => n + 1);
  };

  const cancelComparison = () => {
    setPinnedBaseline(null);
    setPreviewTeethInput('');
    setViewerPlaying(false);
    setResetSignal(n => n + 1);
    setComparisonNotice('Comparison cancelled. Baseline study unchanged.');
  };

  const applyComparison = () => {
    if (!pinnedBaseline || !comparison || !comparison.changed) return;
    const nextInput: GearboxStudyInput = {
      ...pinnedBaseline.input,
      outputTeeth: comparison.candidate.outputTeeth,
    };
    applyingComparisonRef.current = true;
    const saved = updateGearboxStudy(nextInput);
    if (!saved) {
      applyingComparisonRef.current = false;
      return;
    }
    setStudy(studyToForm(nextInput));
    setPinnedBaseline(null);
    setPreviewTeethInput('');
    setViewerPlaying(false);
    setComparisonNotice(`Applied G4 = ${nextInput.outputTeeth}T to the gearbox study.`);
  };

  const viewerModel = isComparing
    ? (comparison ? comparison.candidate.model : baselineModel)
    : model;
  const viewerInputRpm = isComparing
    ? (previewInvalid ? null : pinnedBaseline.input.inputRpm)
    : (result.ok ? inputRpm : null);

  return (
    <div className="h-full w-full overflow-auto bg-forge-dark/50 lg:grid lg:grid-cols-[19rem_minmax(0,1fr)] lg:grid-rows-[minmax(20rem,1fr)_auto] lg:overflow-hidden">
      <div className="border-b border-forge-border lg:min-h-0 lg:border-b-0 lg:border-r lg:overflow-y-auto">
        <section aria-labelledby="gearbox-study" className="flex flex-col gap-2" style={{ padding: '10px 12px' }}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="gearbox-study" className="text-sm font-semibold text-forge-text">Gearbox study</h2>
            <button
              type="button"
              disabled={isComparing}
              onClick={() => editStudy(initialStudy)}
              className="rounded border border-forge-border text-xs text-forge-text hover:border-forge-border-light disabled:cursor-not-allowed disabled:opacity-40"
              style={{ padding: '3px 8px' }}
            >Reset</button>
          </div>
          {isComparing && (
            <p className="text-[11px] text-amber-300">
              Pinned as baseline while comparing. Apply or cancel below to edit directly.
            </p>
          )}
          <div className="grid grid-cols-2 gap-2">
            {fields.map(({ key, label, ...bounds }) => (
              <label key={key} className="flex flex-col gap-1 text-[11px] text-forge-text">
                {label}
                <input
                  type="number"
                  {...bounds}
                  disabled={isComparing}
                  value={study[key]}
                  onChange={event => editStudy({ ...study, [key]: event.currentTarget.value })}
                  className="w-full rounded border border-forge-border bg-forge-black font-mono text-xs text-forge-text disabled:cursor-not-allowed disabled:opacity-50"
                  style={{ padding: '4px 7px' }}
                />
              </label>
            ))}
          </div>
          {!gearboxStudy && result.ok && (
            <button
              type="button"
              disabled={isComparing}
              onClick={() => editStudy(study)}
              className="self-start rounded border border-forge-border text-xs text-forge-text hover:border-forge-border-light disabled:cursor-not-allowed disabled:opacity-40"
              style={{ padding: '4px 9px' }}
            >
              Add study to project
            </button>
          )}
          {gearboxStudy && <p className="text-[11px] text-forge-text-dim">Study revision {gearboxStudy.revision}</p>}
          <p className="text-[11px] text-forge-text-dim">
            Steady-state estimate. Efficiency is an assumption. Readouts show operating speed. Play the schematic at a separate inspection speed.
          </p>
          {result.ok ? (
            <dl className="flex flex-col gap-1 text-[11px] text-forge-text">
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
                  <dt className="text-forge-text-dim">{label}</dt>
                  <dd className="shrink-0 text-right font-mono text-forge-accent">
                    <output aria-label={label}>{value}</output>
                  </dd>
                </div>
              ))}
            </dl>
          ) : <p role="alert" className="text-xs text-forge-red">{result.error} The project retains the last valid inputs.</p>}
        </section>

        <section
          aria-labelledby="compare-gear-ratios"
          className="flex flex-col gap-2 border-t border-forge-border/70 bg-forge-black/30"
          style={{ padding: '10px 12px' }}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 id="compare-gear-ratios" className="text-xs font-semibold uppercase tracking-wider text-forge-text">
              Compare gear ratios
            </h3>
            {isComparing ? (
              <span
                className="rounded border border-amber-400/50 bg-amber-400/15 font-mono text-[10px] font-semibold text-amber-300"
                style={{ padding: '2px 6px' }}
              >
                {pinnedBaseline.revision !== null
                  ? `Base rev ${pinnedBaseline.revision}`
                  : 'Base unsaved'}
              </span>
            ) : (
              <button
                type="button"
                disabled={!canStartComparison}
                onClick={startComparison}
                className="rounded border border-sky-400/60 bg-sky-400/15 text-xs font-medium text-sky-300 hover:bg-sky-400/25 disabled:cursor-not-allowed disabled:opacity-40"
                style={{ padding: '3px 9px' }}
              >
                Compare ratio
              </button>
            )}
          </div>

          {!isComparing ? (
            <>
              <p className="text-[11px] text-forge-text-dim">
                {canStartComparison
                  ? `Pin G4 = ${study.teeth.trim()}T as baseline and preview another output tooth count (${OUTPUT_GEAR_TEETH_RANGE.min}–${OUTPUT_GEAR_TEETH_RANGE.max}) before applying.`
                  : 'Fix invalid study inputs before starting a ratio comparison.'}
              </p>
              {comparisonNotice && (
                <p role="status" className="text-xs text-sky-300">
                  {comparisonNotice}
                </p>
              )}
            </>
          ) : (
            <div className="flex flex-col gap-2.5">
              <div className="flex items-center justify-between text-[11px] font-mono text-forge-text-dim">
                <span>Pinned baseline</span>
                <span className="font-semibold text-amber-300">
                  {`G4 = ${pinnedBaseline.input.outputTeeth}T · ${formatNumber(baselineModel?.reduction ?? 0, 3)}:1`}
                </span>
              </div>

              <label className="flex flex-col gap-1 text-xs text-forge-text">
                Preview output teeth (G4)
                <input
                  type="number"
                  inputMode="numeric"
                  min={OUTPUT_GEAR_TEETH_RANGE.min}
                  max={OUTPUT_GEAR_TEETH_RANGE.max}
                  step={1}
                  aria-invalid={previewInvalid}
                  value={previewTeethInput}
                  onChange={event => handlePreviewTeethChange(event.currentTarget.value)}
                  className={`w-full rounded border bg-forge-black font-mono text-xs text-forge-text ${
                    previewInvalid ? 'border-forge-red' : 'border-sky-400/60'
                  }`}
                  style={{ padding: '5px 8px' }}
                />
              </label>

              <div className="flex flex-wrap gap-1.5">
                <button
                  type="button"
                  disabled={!canApplyComparison}
                  onClick={applyComparison}
                  className="rounded border border-forge-green/60 bg-forge-green/15 text-xs font-medium text-forge-green hover:bg-forge-green/25 disabled:cursor-not-allowed disabled:opacity-40"
                  style={{ padding: '4px 9px' }}
                >
                  Apply preview
                </button>
                <button
                  type="button"
                  disabled={previewInvalid || pinnedBaseline.input.inputRpm === 0}
                  aria-pressed={viewerPlaying && !previewInvalid}
                  onClick={() => setViewerPlaying(p => !p)}
                  className="rounded border border-forge-border-light text-xs text-forge-text hover:border-sky-400/60 disabled:cursor-not-allowed disabled:opacity-40"
                  style={{ padding: '4px 9px' }}
                >
                  {viewerPlaying && !previewInvalid ? 'Pause preview' : 'Play preview'}
                </button>
                <button
                  type="button"
                  onClick={resetPreview}
                  className="rounded border border-forge-border-light text-xs text-forge-text hover:border-amber-400/60"
                  style={{ padding: '4px 9px' }}
                >
                  Reset preview
                </button>
                <button
                  type="button"
                  onClick={cancelComparison}
                  className="rounded border border-forge-border text-xs text-forge-text-dim hover:text-forge-text"
                  style={{ padding: '4px 9px' }}
                >
                  Cancel
                </button>
              </div>

              {previewInvalid && (
                <p role="alert" className="text-xs text-forge-red">
                  {OUTPUT_TEETH_ERROR} Playback is paused and Apply is disabled. The pinned baseline is unchanged.
                </p>
              )}
              <p className="text-[10.5px] leading-snug text-forge-text-dim">{KINEMATIC_DISCLAIMER}</p>
            </div>
          )}
        </section>

        <div className="flex flex-col gap-2 border-t border-forge-border/50" style={{ padding: '10px 14px' }}>
          <p className="text-[11px] text-forge-text-dim">
            Illustrative gear geometry. Strength, contact, clearance and thermal checks are unavailable for this study.
          </p>
          <button
            type="button"
            onClick={() => setImportDialogOpen(true)}
            className="self-start rounded border border-forge-green/40 text-xs text-forge-green hover:bg-forge-green/10"
            style={{ padding: '4px 9px' }}
          >Import scene component</button>
        </div>
      </div>

      <div className="flex min-h-[26rem] min-w-0 flex-col lg:h-full lg:min-h-0 lg:flex-row lg:overflow-hidden">
        <div className="flex-1 min-h-[22rem] min-w-0 lg:h-full lg:min-h-0">
          {viewerModel && (
            <IsometricGearViewer
              model={viewerModel}
              inputRpm={viewerInputRpm}
              baselineModel={isComparing ? baselineModel : null}
              previewInvalid={previewInvalid}
              previewError={previewInvalid ? OUTPUT_TEETH_ERROR : null}
              playing={viewerPlaying}
              onPlayingChange={setViewerPlaying}
              resetSignal={resetSignal}
              startPaused
            />
          )}
        </div>

        {isComparing && comparison && !previewInvalid && (
          <section
            aria-label="Gear ratio comparison table"
            className="flex shrink-0 flex-col gap-2.5 border-t border-forge-border bg-forge-panel/95 lg:w-[25rem] lg:min-h-0 lg:overflow-y-auto lg:border-t-0 lg:border-l xl:w-[27rem]"
            style={{ padding: '12px 14px' }}
          >
            <div className="flex flex-col gap-1">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-forge-text">
                Baseline vs preview
              </h4>
              <p className="text-xs leading-snug text-forge-text">{comparison.summary}</p>
            </div>
            <div className="shrink-0 overflow-x-auto rounded border border-forge-border/80 bg-forge-black/50">
              <table className="w-full border-collapse text-left font-mono text-[10.5px]">
                <thead>
                  <tr className="border-b border-forge-border text-forge-text-dim">
                    <th className="font-medium" style={{ padding: '4px 6px' }}>Metric</th>
                    <th className="text-right font-medium text-amber-300" style={{ padding: '4px 6px' }}>
                      {`Base ${comparison.baseline.outputTeeth}T`}
                    </th>
                    <th className="text-right font-medium text-sky-300" style={{ padding: '4px 6px' }}>
                      {`Prev ${comparison.candidate.outputTeeth}T`}
                    </th>
                    <th className="text-right font-medium" style={{ padding: '4px 6px' }}>Delta</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-forge-border/40 text-forge-text">
                  <tr>
                    <td style={{ padding: '4px 6px' }}>G4 teeth</td>
                    <td className="text-right text-amber-200 whitespace-nowrap" style={{ padding: '4px 6px' }}>{comparison.baseline.outputTeeth}</td>
                    <td className="text-right text-sky-300 whitespace-nowrap" style={{ padding: '4px 6px' }}>{comparison.candidate.outputTeeth}</td>
                    <td className="text-right whitespace-nowrap" style={{ padding: '4px 6px' }}>
                      <output aria-label="Output teeth delta">{formatDeltaWithPercent(comparison.outputTeeth, '', 0)}</output>
                    </td>
                  </tr>
                  <tr>
                    <td style={{ padding: '4px 6px' }}>Reduction (i)</td>
                    <td className="text-right text-amber-200 whitespace-nowrap" style={{ padding: '4px 6px' }}>
                      <output aria-label="Baseline reduction">{`${formatNumber(comparison.baseline.reduction, 3)}:1`}</output>
                    </td>
                    <td className="text-right text-sky-300 whitespace-nowrap" style={{ padding: '4px 6px' }}>
                      <output aria-label="Preview reduction">{`${formatNumber(comparison.candidate.reduction, 3)}:1`}</output>
                    </td>
                    <td className="text-right whitespace-nowrap" style={{ padding: '4px 6px' }}>
                      <output aria-label="Reduction delta">{formatDeltaWithPercent(comparison.reduction, '', 3)}</output>
                    </td>
                  </tr>
                  <tr>
                    <td style={{ padding: '4px 6px' }}>Chrono ratio (t)</td>
                    <td className="text-right text-amber-200 whitespace-nowrap" style={{ padding: '4px 6px' }}>{formatSigned(comparison.baseline.chronoOverallRatio, 4)}</td>
                    <td className="text-right text-sky-300 whitespace-nowrap" style={{ padding: '4px 6px' }}>{formatSigned(comparison.candidate.chronoOverallRatio, 4)}</td>
                    <td className="text-right whitespace-nowrap" style={{ padding: '4px 6px' }}>{formatSigned(comparison.chronoOverallRatio.delta, 4)}</td>
                  </tr>
                  {comparison.baseline.shafts.map((baseShaft, index) => {
                    const candShaft = comparison.candidate.shafts[index];
                    const delta = comparison.shaftSignedRpm[index];
                    const roleTitle = baseShaft.role.charAt(0).toUpperCase() + baseShaft.role.slice(1);
                    return (
                      <tr key={baseShaft.shaft}>
                        <td style={{ padding: '4px 6px' }}>
                          <div>{baseShaft.label}</div>
                          <div className="text-[9px] text-forge-text-dim">{baseShaft.gearLabels.join('/')}</div>
                        </td>
                        <td className={`text-right ${baseShaft.direction === 'reverse' ? 'text-amber-300' : 'text-amber-200'}`} style={{ padding: '4px 6px' }}>
                          <output aria-label={`Baseline ${baseShaft.role} speed`}>{formatShaftSpeedCell(baseShaft)}</output>
                        </td>
                        <td className={`text-right ${candShaft.direction === 'reverse' ? 'text-amber-300' : 'text-sky-300'}`} style={{ padding: '4px 6px' }}>
                          <output aria-label={`Preview ${baseShaft.role} speed`}>{formatShaftSpeedCell(candShaft)}</output>
                        </td>
                        <td className="text-right" style={{ padding: '4px 6px' }}>
                          <output aria-label={`${roleTitle} speed delta`}>{formatDeltaWithPercent(delta, 'RPM', 2)}</output>
                        </td>
                      </tr>
                    );
                  })}
                  <tr>
                    <td style={{ padding: '4px 6px' }}>S2–S3 center</td>
                    <td className="text-right text-amber-200 whitespace-nowrap" style={{ padding: '4px 6px' }}>{`${formatNumber(comparison.baseline.stage2CenterDistance, 1)} mm`}</td>
                    <td className="text-right text-sky-300 whitespace-nowrap" style={{ padding: '4px 6px' }}>{`${formatNumber(comparison.candidate.stage2CenterDistance, 1)} mm`}</td>
                    <td className="text-right whitespace-nowrap" style={{ padding: '4px 6px' }}>
                      <output aria-label="Center distance delta">{formatDeltaWithPercent(comparison.stage2CenterDistance, 'mm', 1)}</output>
                    </td>
                  </tr>
                  {comparison.idealOutputTorqueNm && (
                    <tr>
                      <td style={{ padding: '4px 6px' }}>Ideal torque</td>
                      <td className="text-right text-amber-200 whitespace-nowrap" style={{ padding: '4px 6px' }}>{`${formatNumber(comparison.idealOutputTorqueNm.baseline, 2)} N·m`}</td>
                      <td className="text-right text-sky-300 whitespace-nowrap" style={{ padding: '4px 6px' }}>{`${formatNumber(comparison.idealOutputTorqueNm.candidate, 2)} N·m`}</td>
                      <td className="text-right whitespace-nowrap" style={{ padding: '4px 6px' }}>
                        <output aria-label="Ideal torque delta">{formatDeltaWithPercent(comparison.idealOutputTorqueNm, 'N·m', 2)}</output>
                      </td>
                    </tr>
                  )}
                  {comparison.outputTorqueNm && (
                    <tr>
                      <td style={{ padding: '4px 6px' }}>Est. torque</td>
                      <td className="text-right text-amber-200 whitespace-nowrap" style={{ padding: '4px 6px' }}>{`${formatNumber(comparison.outputTorqueNm.baseline, 2)} N·m`}</td>
                      <td className="text-right text-sky-300 whitespace-nowrap" style={{ padding: '4px 6px' }}>{`${formatNumber(comparison.outputTorqueNm.candidate, 2)} N·m`}</td>
                      <td className="text-right whitespace-nowrap" style={{ padding: '4px 6px' }}>
                        <output aria-label="Output torque delta">{formatDeltaWithPercent(comparison.outputTorqueNm, 'N·m', 2)}</output>
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
            <p className="text-[10px] leading-snug text-forge-text-dim">
              {'Signs follow Chrono ChShaftsGear (t = ω₂/ω₁ = -N₁/N₂ per external mesh; negative = reversed vs. input). Reduction i = φ_in/φ_out (Modelica IdealGear).'}
            </p>
            <p className="break-all font-mono text-[9.5px] text-forge-text-dim">
              {'Fingerprint: '}
              <output aria-label="Comparison fingerprint">{comparison.fingerprint}</output>
            </p>
          </section>
        )}
      </div>
      <div className="lg:col-span-2 lg:shrink-0"><FurnitureWorkshopPanel /></div>
    </div>
  );
};
