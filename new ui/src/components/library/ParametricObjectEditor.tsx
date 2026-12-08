/** In-place specification editor for an inserted parametric scene object. */
import React, { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, Link2Off, RotateCcw } from 'lucide-react';
import type { SceneObject } from '../BodyDesign/InteractivePartEditor';
import {
  defaultParametricConfig,
  getParametricDefinition,
  materialDensity,
  parametricDesignation,
  validateParametricConfig,
  type ParametricConfig,
  type ParametricValue,
} from './parametricComponents';
import { ParameterInput } from './ParametricComponentPanel';
import { geometryVolumeMm3 } from './parametricGeometry';

interface Props {
  object: SceneObject;
  onChange: (config: ParametricConfig) => void;
  onDetach?: () => void;
}

const GROUPS = ['Dimensions', 'Thread', 'Specifications'] as const;

export const ParametricObjectEditor: React.FC<Props> = ({ object, onChange, onDetach }) => {
  const [draft, setDraft] = useState<ParametricConfig>(object.parametric!);
  const [errors, setErrors] = useState<string[]>([]);
  useEffect(() => {
    if (object.parametric) setDraft({ kind: object.parametric.kind, values: { ...object.parametric.values } });
    setErrors([]);
  }, [object.id, object.parametric]);
  const definition = getParametricDefinition(object.parametric!.kind);
  const volumeMm3 = useMemo(
    () => object.customGeometry ? geometryVolumeMm3(object.customGeometry) : 0,
    [object.customGeometry],
  );
  const massKg = volumeMm3 * materialDensity(String(object.parametric!.values.materialGrade)) / 1e9;

  const apply = (config: ParametricConfig) => {
    setDraft(config);
    const validationErrors = validateParametricConfig(config);
    if (validationErrors.length) {
      setErrors(validationErrors);
      return;
    }
    setErrors([]);
    // The parent regenerates synchronously before committing. A failed mesh
    // build therefore cannot replace the last valid scene object.
    try {
      onChange(config);
    } catch (error) {
      setErrors([error instanceof Error ? error.message : String(error)]);
    }
  };

  const setValue = (key: string, value: ParametricValue, group: string) => {
    const values = { ...draft.values, [key]: value };
    if (key !== 'standard' && group !== 'Specifications' && values.standard !== 'Custom') values.standard = 'Custom';
    apply({ kind: draft.kind, values });
  };

  return (
    <div className="mt-3 rounded border border-forge-accent/30 bg-forge-accent/5 p-2" data-testid="parametric-object-editor">
      <div className="mb-1 flex items-center justify-between gap-1">
        <h4 className="font-mono text-[9px] font-bold tracking-wider text-forge-accent">EDITABLE SPECIFICATIONS</h4>
        <button
          onClick={() => apply(defaultParametricConfig(draft.kind))}
          title="Reset to default specification"
          aria-label="Reset component specifications"
          className="text-forge-text-muted hover:text-forge-text"
        >
          <RotateCcw size={11} />
        </button>
      </div>
      <p className="mb-2 truncate font-mono text-[8px] text-forge-text-muted" title={parametricDesignation(draft)}>
        {definition.name} · {parametricDesignation(draft)}
      </p>
      <div className="max-h-[45vh] space-y-2 overflow-y-auto pr-1">
        {GROUPS.map(group => {
          const parameters = definition.parameters.filter(parameter => parameter.group === group);
          if (!parameters.length) return null;
          return (
            <details key={group} open={group === 'Dimensions'} className="rounded border border-forge-border/40 bg-forge-dark/40 p-1.5">
              <summary className="cursor-pointer font-mono text-[8px] font-bold tracking-wider text-forge-text-dim">{group.toUpperCase()}</summary>
              <div className="mt-1.5 space-y-1.5">
                {parameters.map(parameter => (
                  <ParameterInput
                    key={parameter.key}
                    parameter={parameter}
                    value={draft.values[parameter.key]}
                    onChange={value => setValue(parameter.key, value, parameter.group)}
                  />
                ))}
              </div>
            </details>
          );
        })}
      </div>
      {errors.length > 0 && (
        <div role="alert" className="mt-2 rounded border border-forge-red/40 bg-forge-red/10 p-1.5 font-mono text-[8px] text-forge-red">
          <p className="mb-1 flex items-center gap-1 font-bold"><AlertTriangle size={10} /> LAST VALID MESH RETAINED</p>
          {errors.slice(0, 3).map(error => <p key={error}>{error}</p>)}
        </div>
      )}
      <div className="mt-2 flex justify-between font-mono text-[8px] text-forge-text-muted">
        <span>EST. MASS {massKg < 0.001 ? massKg.toExponential(2) : massKg.toFixed(3)} kg</span>
        <span>{object.customGeometry ? (object.customGeometry.index?.count ?? object.customGeometry.getAttribute('position').count) / 3 : 0} TRI</span>
      </div>
      {onDetach && (
        <button
          onClick={onDetach}
          className="mt-2 flex w-full items-center justify-center gap-1 rounded border border-forge-border px-2 py-1 font-mono text-[8px] text-forge-text-muted hover:text-forge-text"
        >
          <Link2Off size={10} /> CONVERT TO STATIC MESH
        </button>
      )}
      <p className="mt-1.5 font-mono text-[7px] leading-relaxed text-forge-text-muted">
        Recipe saved with the project. Visual threads/teeth only; standards and fits are references, not manufacturing certification.
      </p>
    </div>
  );
};
