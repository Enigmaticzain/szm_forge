import { computeReduction, shaftAngles, withOutputGearTeeth, type GearTrainModel } from './gearTrainModel';

export interface GearboxInputs {
  inputRpm: number;
  inputTorqueNm: number;
  efficiency: number;
}

export type GearboxResult =
  | { ok: false; error: string }
  | {
      ok: true;
      reduction: number;
      outputRpm: number;
      direction: 'same' | 'opposite';
      inputPowerW: number;
      outputPowerW: number;
      idealOutputTorqueNm: number;
      outputTorqueNm: number;
    };

/** Steady-state external gear relation, with a supplied overall efficiency. */
export function calculateGearboxOperatingPoint(model: GearTrainModel, input: GearboxInputs): GearboxResult {
  const { inputRpm, inputTorqueNm, efficiency } = input;
  if (!Number.isFinite(inputRpm) || inputRpm < 0) {
    return { ok: false, error: 'Enter a finite, nonnegative input speed in RPM.' };
  }
  if (!Number.isFinite(inputTorqueNm) || inputTorqueNm < 0) {
    return { ok: false, error: 'Enter a finite, nonnegative input torque in N·m.' };
  }
  if (!Number.isFinite(efficiency) || efficiency < 0 || efficiency > 1) {
    return { ok: false, error: 'Enter an assumed efficiency between 0 and 100%.' };
  }

  const reduction = computeReduction(model);
  const rotations = shaftAngles(model, 1);
  const outputRotation = rotations[rotations.length - 1];
  if (!Number.isFinite(reduction) || reduction <= 0 || !Number.isFinite(outputRotation) || outputRotation === 0) {
    return { ok: false, error: 'The gear train needs a valid reduction from input to output.' };
  }

  const outputRpm = inputRpm / reduction;
  const inputPowerW = inputTorqueNm * (inputRpm * (2 * Math.PI / 60));
  const idealOutputTorqueNm = inputTorqueNm * reduction;
  const outputTorqueNm = idealOutputTorqueNm * efficiency;
  const outputPowerW = inputPowerW * efficiency;
  if (![outputRpm, inputPowerW, idealOutputTorqueNm, outputTorqueNm, outputPowerW].every(Number.isFinite)) {
    return { ok: false, error: 'These inputs are too large to calculate a finite operating point.' };
  }

  return {
    ok: true,
    reduction,
    outputRpm,
    direction: outputRotation > 0 ? 'same' : 'opposite',
    inputPowerW,
    outputPowerW,
    idealOutputTorqueNm,
    outputTorqueNm,
  };
}


export interface GearboxStudyInput extends GearboxInputs {
  outputTeeth: number;
}

export interface GearboxStudy extends GearboxStudyInput {
  id: string;
  revision: number;
}

export function isGearboxStudy(value: unknown): value is GearboxStudy {
  if (typeof value !== 'object' || value === null) return false;
  const study = value as GearboxStudy;
  const model = withOutputGearTeeth(study.outputTeeth);
  return typeof study.id === 'string' && Boolean(study.id)
    && Number.isSafeInteger(study.revision) && study.revision > 0
    && model !== null && calculateGearboxOperatingPoint(model, study).ok;
}
