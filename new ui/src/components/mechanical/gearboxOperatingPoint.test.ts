import { describe, expect, it } from 'vitest';
import { calculateGearboxOperatingPoint } from './gearboxOperatingPoint';
import { DEFAULT_GEAR_TRAIN, withOutputGearTeeth, gearPositions } from './gearTrainModel';
import fixture from '../../../tests/fixtures/mec-01-gearbox.v1.json';

describe('MEC-01 compound gearbox operating point', () => {
  it('matches independently calculated speed, torque and power within 1e-9 relative tolerance', () => {
    const result = calculateGearboxOperatingPoint(DEFAULT_GEAR_TRAIN, fixture.input);
    expect(result.ok).toBe(true);
    if (!result.ok) throw Error(result.error);
    const { direction, ...expected } = fixture.expected;
    expect(result.direction).toBe(direction);
    for (const key of Object.keys(expected) as (keyof typeof expected)[]) {
      expect(Math.abs(result[key] - expected[key])).toBeLessThanOrEqual(Math.abs(expected[key]) * fixture.relativeTolerance);
    }
  });

  it('changes reduction, speed, torque and pitch-centre separation when the output gear changes', () => {
    const changed = withOutputGearTeeth(32);
    expect(changed).not.toBeNull();
    if (!changed) throw Error('Expected a valid output gear.');
    const positions = gearPositions(changed);
    expect(positions[3].x - positions[2].x).toBe(32 + 64);
    expect(calculateGearboxOperatingPoint(changed, fixture.input)).toMatchObject({
      ok: true, reduction: 4, outputRpm: 360, outputTorqueNm: 38, direction: 'same',
    });
    expect(DEFAULT_GEAR_TRAIN.gears[3].teeth).toBe(48);
  });

  it('reports reversal for a single external mesh', () => {
    const single = { ...DEFAULT_GEAR_TRAIN, gears: DEFAULT_GEAR_TRAIN.gears.slice(0, 2), meshes: DEFAULT_GEAR_TRAIN.meshes.slice(0, 1) };
    expect(calculateGearboxOperatingPoint(single, fixture.input)).toMatchObject({
      ok: true, reduction: 2, outputRpm: 720, direction: 'opposite',
    });
  });

  it('models zero speed as zero power and 100% efficiency as ideal power balance', () => {
    expect(calculateGearboxOperatingPoint(DEFAULT_GEAR_TRAIN, { ...fixture.input, inputRpm: 0 })).toMatchObject({
      ok: true, inputPowerW: 0, outputPowerW: 0, outputRpm: 0,
    });
    const ideal = calculateGearboxOperatingPoint(DEFAULT_GEAR_TRAIN, { ...fixture.input, efficiency: 1 });
    expect(ideal.ok).toBe(true);
    if (!ideal.ok) throw Error(ideal.error);
    expect(ideal.outputPowerW).toBe(ideal.inputPowerW);
    expect(ideal.outputTorqueNm).toBe(ideal.idealOutputTorqueNm);
  });

  it('rejects invalid input, overflow and out-of-range tooth counts', () => {
    for (const input of [{ inputRpm: NaN }, { inputTorqueNm: -1 }, { efficiency: 1.01 }, { inputTorqueNm: Number.MAX_VALUE }]) {
      expect(calculateGearboxOperatingPoint(DEFAULT_GEAR_TRAIN, { ...fixture.input, ...input })).toMatchObject({ ok: false });
    }
    for (const teeth of [15, 20.5, 65, Infinity]) expect(withOutputGearTeeth(teeth)).toBeNull();
  });
});
