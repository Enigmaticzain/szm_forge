import { describe, expect, it } from 'vitest';
import {
  DEFAULT_GEAR_TRAIN,
  OUTPUT_GEAR_TEETH_RANGE,
  gearPositions,
  shaftAngles,
  withOutputGearTeeth,
} from './gearTrainModel';
import {
  KINEMATIC_DISCLAIMER,
  OUTPUT_TEETH_ERROR,
  compareGearRatios,
  formatDeltaWithPercent,
  formatSigned,
  parseOutputGearTeeth,
  snapshotGearTrain,
} from './gearComparison';
import { createCamera, depthOf, project } from './isoEngine';
import { getGearTier, getGearZ, meshedGearAngle, sortGearDrawOrder } from './IsometricGearViewer';
import mec01Fixture from '../../../tests/fixtures/mec-01-gearbox.v1.json';

describe('gearComparison — kinematic comparison and independent oracles', () => {
  it('proves the 5.003 benchmark: 1440 RPM, G4 = 48 vs 32 on 20->40 and 16->G4', () => {
    const cmp = compareGearRatios({
      baselineTeeth: 48,
      candidateTeeth: 32,
      inputRpm: 1440,
      inputTorqueNm: 10,
      efficiency: 0.95,
    });
    expect(cmp.ok).toBe(true);
    if (!cmp.ok) throw new Error(cmp.error);

    expect(cmp.changed).toBe(true);
    expect(cmp.baseline.reduction).toBe(6);
    expect(cmp.candidate.reduction).toBe(4);
    expect(cmp.reduction.delta).toBe(-2);
    expect(cmp.reduction.percentChange).toBeCloseTo(-100 / 3, 12);

    // Input, intermediate (reverses!), and output RPMs
    expect(cmp.baseline.shafts.map(s => s.magnitudeRpm)).toEqual([1440, 720, 240]);
    expect(cmp.baseline.shafts.map(s => s.signedRpm)).toEqual([1440, -720, 240]);
    expect(cmp.baseline.shafts.map(s => s.direction)).toEqual(['same', 'reverse', 'same']);

    expect(cmp.candidate.shafts.map(s => s.magnitudeRpm)).toEqual([1440, 720, 360]);
    expect(cmp.candidate.shafts.map(s => s.signedRpm)).toEqual([1440, -720, 360]);
    expect(cmp.candidate.shafts.map(s => s.direction)).toEqual(['same', 'reverse', 'same']);

    expect(cmp.intermediateReverses).toEqual({ baseline: true, candidate: true });
    expect(cmp.outputDirection).toEqual({ baseline: 'same', candidate: 'same' });

    expect(cmp.shaftSignedRpm[0].delta).toBe(0);
    expect(cmp.shaftSignedRpm[1].delta).toBe(0);
    expect(cmp.shaftSignedRpm[2].delta).toBe(120);
    expect(cmp.shaftSignedRpm[2].percentChange).toBeCloseTo(50, 12);

    // Geometry at constant module 4
    expect(cmp.baseline.module).toBe(4);
    expect(cmp.candidate.module).toBe(4);
    expect(cmp.stage2CenterDistance.baseline).toBe(128);
    expect(cmp.stage2CenterDistance.candidate).toBe(96);
    expect(cmp.stage2CenterDistance.delta).toBe(-32);
    expect(cmp.stage2CenterDistance.percentChange).toBe(-25);

    // Operating point torque consistency
    expect(cmp.idealOutputTorqueNm).toMatchObject({ baseline: 60, candidate: 40, delta: -20 });
    expect(cmp.outputTorqueNm).toMatchObject({ baseline: 57, candidate: 38, delta: -19 });

    // Fingerprint is deterministic and canonical
    expect(cmp.fingerprint).toBe('g1=20,g2=40,g3=16,g4_base=48,g4_cmp=32,m=4,rpm=1440,torque=10,eff=0.95');
    expect(cmp.summary).toContain('Faster output');
    expect(cmp.summary).toContain('reverses');
    expect(KINEMATIC_DISCLAIMER.toLowerCase()).toContain('kinematic');
    expect(KINEMATIC_DISCLAIMER.toLowerCase()).toContain('strength');

    // Never mutates DEFAULT_GEAR_TRAIN
    expect(DEFAULT_GEAR_TRAIN.gears[3].teeth).toBe(48);
    expect(DEFAULT_GEAR_TRAIN.reduction).toBe(6);
  });

  it('matches Project Chrono ChShaftsGear signed ratio and zero-violation constraint', () => {
    // Independent oracle from projectchrono/chrono@70b583c6 ChShaftsGear.cpp:60 & .h:37-41:
    //   t = w2 / w1 = -z_driver / z_driven  (external spur mesh)
    //   violation = t * (phi1 - phase1) - 1.0 * (phi2 - phase2) == 0
    const z1 = 20;
    const z2 = 40;
    const z3 = 16;
    const tStage1 = -z1 / z2; // -0.5

    for (const z4 of [16, 24, 32, 33, 48, 64]) {
      const tStage2 = -z3 / z4;
      const tTotal = tStage1 * tStage2;
      const snap = snapshotGearTrain(z4, 1440);
      expect(snap).not.toBeNull();
      if (!snap) continue;

      expect(snap.shafts[0].chronoRatio).toBeCloseTo(1, 14);
      expect(snap.shafts[1].chronoRatio).toBeCloseTo(tStage1, 14);
      expect(snap.shafts[2].chronoRatio).toBeCloseTo(tTotal, 14);
      expect(snap.chronoOverallRatio).toBeCloseTo(tTotal, 14);

      expect(snap.shafts[1].signedRpm).toBeCloseTo(1440 * tStage1, 11);
      expect(snap.shafts[2].signedRpm).toBeCloseTo(1440 * tTotal, 11);

      // Position constraint violation from Chrono ChShaftsGear::Update across phases
      const phase0 = 0.37;
      const initial = shaftAngles(snap.model, phase0);
      for (const deltaPhi of [0, 0.25, Math.PI, 4.712, 19.3]) {
        const current = shaftAngles(snap.model, phase0 + deltaPhi);
        const viol1 = tStage1 * (current[0] - initial[0]) - (current[1] - initial[1]);
        const viol2 = tStage2 * (current[1] - initial[1]) - (current[2] - initial[2]);
        expect(Math.abs(viol1)).toBeLessThan(1e-12);
        expect(Math.abs(viol2)).toBeLessThan(1e-12);
      }
    }
  });

  it('matches ModelicaStandardLibrary IdealGear ratio reciprocity and power balance', () => {
    // Independent oracle from modelica/ModelicaStandardLibrary@7ac7a113 IdealGear.mo:16-17:
    //   phi_a = ratio * phi_b,  0 = ratio * flange_a.tau + flange_b.tau
    const iStage1 = -40 / 20; // -2
    for (const z4 of [16, 32, 48, 64]) {
      const iStage2 = -z4 / 16;
      const iTotal = iStage1 * iStage2;
      const tauIn = 10;
      const snap = snapshotGearTrain(z4, 1440, { inputTorqueNm: tauIn, efficiency: 1 });
      expect(snap).not.toBeNull();
      if (!snap || !snap.operatingPoint) throw new Error('Expected valid snapshot.');

      expect(snap.modelicaOverallRatio).toBeCloseTo(iTotal, 14);
      expect(snap.reduction).toBeCloseTo(Math.abs(iTotal), 14);
      expect(snap.chronoOverallRatio * snap.modelicaOverallRatio).toBeCloseTo(1, 14);

      // Torque balance: tau_b = -ratio * tau_a; delivered output torque = -tau_b = ratio * tau_a
      const tauFlangeB = -iTotal * tauIn;
      expect(iTotal * tauIn + tauFlangeB).toBeCloseTo(0, 12);
      expect(snap.operatingPoint.idealOutputTorqueNm).toBeCloseTo(Math.abs(tauFlangeB), 12);

      // Power conservation: tau_a * w_a + tau_b * w_b == 0
      const wIn = (1440 * 2 * Math.PI) / 60;
      const wOut = wIn / iTotal;
      expect(tauIn * wIn + tauFlangeB * wOut).toBeCloseTo(0, 10);
      expect(snap.operatingPoint.outputPowerW).toBeCloseTo(snap.operatingPoint.inputPowerW, 10);
    }

    // Cross-check baseline against existing MEC-01 fixture
    const mecSnap = snapshotGearTrain(48, mec01Fixture.input.inputRpm, {
      inputTorqueNm: mec01Fixture.input.inputTorqueNm,
      efficiency: mec01Fixture.input.efficiency,
    });
    expect(mecSnap?.operatingPoint?.outputRpm).toBeCloseTo(mec01Fixture.expected.outputRpm, 9);
    expect(mecSnap?.operatingPoint?.outputTorqueNm).toBeCloseTo(mec01Fixture.expected.outputTorqueNm, 9);
    expect(mecSnap?.operatingPoint?.outputPowerW).toBeCloseTo(mec01Fixture.expected.outputPowerW, 9);
  });

  it('handles slower output (48 -> 64), unchanged (48 -> 48), and zero input RPM without NaN or -0', () => {
    const slower = compareGearRatios({
      baselineTeeth: 48,
      candidateTeeth: 64,
      inputRpm: 1440,
      inputTorqueNm: 10,
      efficiency: 1,
    });
    expect(slower.ok).toBe(true);
    if (!slower.ok) throw new Error(slower.error);
    expect(slower.candidate.reduction).toBe(8);
    expect(slower.candidate.shafts[2].signedRpm).toBe(180);
    expect(slower.shaftSignedRpm[2]).toEqual({ baseline: 240, candidate: 180, delta: -60, percentChange: -25 });
    expect(slower.stage2CenterDistance.delta).toBe(32);
    expect(slower.idealOutputTorqueNm?.delta).toBe(20);
    expect(slower.summary).toContain('Slower output');

    const same = compareGearRatios({ baselineTeeth: 48, candidateTeeth: 48, inputRpm: 1440 });
    expect(same.ok).toBe(true);
    if (!same.ok) throw new Error(same.error);
    expect(same.changed).toBe(false);
    expect(same.reduction.delta).toBe(0);
    expect(same.shaftSignedRpm[2].delta).toBe(0);
    expect(same.summary).toContain('no change');

    const zero = compareGearRatios({ baselineTeeth: 48, candidateTeeth: 32, inputRpm: 0 });
    expect(zero.ok).toBe(true);
    if (!zero.ok) throw new Error(zero.error);
    for (const shaft of [...zero.baseline.shafts, ...zero.candidate.shafts]) {
      expect(Object.is(shaft.signedRpm, -0)).toBe(false);
      expect(shaft.signedRpm).toBe(0);
    }
    expect(zero.intermediateReverses).toEqual({ baseline: true, candidate: true });
    expect(zero.shaftSignedRpm[2].percentChange).toBeNull();
    expect(zero.reduction.delta).toBe(-2);
    expect(zero.summary).toContain('0 RPM');
  });

  it('strictly validates output gear tooth counts and rejects invalid inputs', () => {
    expect(parseOutputGearTeeth(String(OUTPUT_GEAR_TEETH_RANGE.min))).toBe(16);
    expect(parseOutputGearTeeth('32')).toBe(32);
    expect(parseOutputGearTeeth(' 48 ')).toBe(48);
    expect(parseOutputGearTeeth(String(OUTPUT_GEAR_TEETH_RANGE.max))).toBe(64);

    for (const bad of ['', '   ', '15', '65', '0', '-16', '+32', '20.5', '32.0', '1e2', 'abc', '32T', 'NaN', 'Infinity']) {
      expect(parseOutputGearTeeth(bad), `expected ${JSON.stringify(bad)} to be rejected`).toBeNull();
    }

    expect(compareGearRatios({ baselineTeeth: 48, candidateTeeth: 15, inputRpm: 1440 })).toEqual({
      ok: false, field: 'candidate', error: OUTPUT_TEETH_ERROR,
    });
    expect(compareGearRatios({ baselineTeeth: 48, candidateTeeth: 20.5, inputRpm: 1440 })).toEqual({
      ok: false, field: 'candidate', error: OUTPUT_TEETH_ERROR,
    });
    expect(compareGearRatios({ baselineTeeth: 65, candidateTeeth: 32, inputRpm: 1440 })).toEqual({
      ok: false, field: 'baseline', error: OUTPUT_TEETH_ERROR,
    });
    expect(compareGearRatios({ baselineTeeth: 48, candidateTeeth: 32, inputRpm: -10 })).toMatchObject({
      ok: false, field: 'inputRpm',
    });
    expect(compareGearRatios({ baselineTeeth: 48, candidateTeeth: 32, inputRpm: Number.NaN })).toMatchObject({
      ok: false, field: 'inputRpm',
    });
    expect(snapshotGearTrain(48, Number.POSITIVE_INFINITY)).toBeNull();
  });

  it('formats signed numbers and deltas cleanly without negative zero', () => {
    expect(formatSigned(0)).toBe('0');
    expect(formatSigned(-0)).toBe('0');
    expect(formatSigned(120)).toBe('+120');
    expect(formatSigned(-720)).toBe('-720');
    expect(formatDeltaWithPercent({ baseline: 240, candidate: 360, delta: 120, percentChange: 50 }, 'RPM'))
      .toBe('+120 RPM (+50%)');
    expect(formatDeltaWithPercent({ baseline: 0, candidate: 0, delta: 0, percentChange: null }, 'RPM'))
      .toBe('0 RPM');
  });
});

describe('IsometricGearViewer — Anatomy skill geometry, tier ordering, and phase audit', () => {
  it('paints lower tiers before higher tiers even when lower tier center depth is nearer', () => {
    const cam = createCamera({ width: 800, height: 500, scale: 1.4, azimuth: 45, elevation: 30 });

    for (const z4 of [16, 32, 48, 64]) {
      const model = withOutputGearTeeth(z4)!;
      const positions = gearPositions(model);
      const xs = positions.map(p => p.x);
      const centerOffsetX = -(Math.min(...xs) + Math.max(...xs)) / 2;

      // Confirm the exact regression condition: G2 (tier 0) has smaller center depth
      // than G4 (tier 1) while overlapping G4 in XY by 48 model units.
      const g2Depth = depthOf(positions[1].x + centerOffsetX, 0, getGearZ(model.gears[1], false) + 5.5, cam);
      const g4Depth = depthOf(positions[3].x + centerOffsetX, 0, getGearZ(model.gears[3], false) + 5.5, cam);
      expect(g2Depth).toBeLessThan(g4Depth);
      expect(model.gears[1].radius + model.gears[3].radius - (positions[3].x - positions[1].x)).toBe(48);

      const order = sortGearDrawOrder(model, positions, centerOffsetX, cam, false);
      const labels = order.map(i => model.gears[i].label);

      // Tiers are strictly non-decreasing in paint order: G2, G1 (T0) -> G4, G3 (T1) -> G5 (T2)
      const tiers = order.map(i => getGearTier(model.gears[i]));
      expect(tiers).toEqual([0, 0, 1, 1, 2]);
      expect(labels).toEqual(['G2', 'G1', 'G4', 'G3', 'G5']);
      expect(order.indexOf(1)).toBeLessThan(order.indexOf(3)); // G2 painted before overhanging G4
    }
  });

  it('keeps shared-shaft gears phase-locked and meshes tooth-into-gap for even and odd G4 counts', () => {
    // gearPath places tooth roots at integer multiples of 2*pi/N and tooth tips at (k + 0.5)*2*pi/N.
    // Along +X contact (driver angle 0, driven angle pi), fractional tooth phase sum must be 0.5 (mod 1).
    for (const z4 of [16, 17, 32, 33, 48, 63, 64]) {
      const model = withOutputGearTeeth(z4)!;
      const refAngles = shaftAngles(model, 0);
      const refG2 = meshedGearAngle(model, 1, refAngles);
      const refG3 = meshedGearAngle(model, 2, refAngles);
      const refG4 = meshedGearAngle(model, 3, refAngles);
      const refG5 = meshedGearAngle(model, 4, refAngles);

      for (const theta of [0, 0.42, 1.9, Math.PI, 8.2]) {
        const angles = shaftAngles(model, theta);
        const aG1 = meshedGearAngle(model, 0, angles);
        const aG2 = meshedGearAngle(model, 1, angles);
        const aG3 = meshedGearAngle(model, 2, angles);
        const aG4 = meshedGearAngle(model, 3, angles);
        const aG5 = meshedGearAngle(model, 4, angles);

        // Shared shaft rigidity (zero differential drift)
        expect(aG2 - aG3).toBeCloseTo(refG2 - refG3, 12);
        expect(aG4 - aG5).toBeCloseTo(refG4 - refG5, 12);

        // Contact-point phase sum mod 1 equals 0.5 (root meets tooth tip)
        const mod1 = (x: number) => ((x % 1) + 1) % 1;
        const stage1Sum = mod1(((0 - aG1) * 20) / (2 * Math.PI) + ((Math.PI - aG2) * 40) / (2 * Math.PI));
        const stage2Sum = mod1(((0 - aG3) * 16) / (2 * Math.PI) + ((Math.PI - aG4) * z4) / (2 * Math.PI));
        expect(stage1Sum).toBeCloseTo(0.5, 12);
        expect(stage2Sum).toBeCloseTo(0.5, 12);
      }
    }
  });

  it('keeps projected gear rims within the 800x500 viewBox when anchored to baseline G4 = 48', () => {
    const cam = createCamera({ width: 800, height: 500, scale: 1.4, azimuth: 45, elevation: 30 });
    const basePos = gearPositions(DEFAULT_GEAR_TRAIN);
    const baseXs = basePos.map(p => p.x);
    const centerOffsetX = -(Math.min(...baseXs) + Math.max(...baseXs)) / 2;

    for (const z4 of [16, 32, 48, 64]) {
      const model = withOutputGearTeeth(z4)!;
      const positions = gearPositions(model);
      model.gears.forEach((gear, idx) => {
        const gx = positions[idx].x + centerOffsetX;
        const z0 = getGearZ(gear, false);
        for (let k = 0; k < 16; k++) {
          const a = (k * 2 * Math.PI) / 16;
          for (const z of [z0, z0 + 11]) {
            const [sx, sy] = project(gx + gear.radius * Math.cos(a), gear.radius * Math.sin(a), z, cam);
            expect(sx).toBeGreaterThanOrEqual(0);
            expect(sx).toBeLessThanOrEqual(800);
            expect(sy).toBeGreaterThanOrEqual(0);
            expect(sy).toBeLessThanOrEqual(500);
          }
        }
      });
    }
  });
});
