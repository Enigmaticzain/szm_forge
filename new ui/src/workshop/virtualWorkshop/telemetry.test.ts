import { describe, it, expect } from 'vitest';
import { TelemetrySimulator, makePrng, runVirtualTest } from './telemetry';
import { getCatalogItem } from './catalog';
import { getProfile } from './profiles';

const mill = getCatalogItem('mac-cnc-mill')!;
const lathe = getCatalogItem('mac-cnc-lathe')!;

describe('TelemetrySimulator', () => {
  it('is deterministic for a fixed seed', () => {
    const a = new TelemetrySimulator(mill, getProfile('prof-runin')!, { seed: 42 });
    const b = new TelemetrySimulator(mill, getProfile('prof-runin')!, { seed: 42 });
    expect(a.runToEnd()).toEqual(b.runToEnd());
  });

  it('passes a clean run-in on the machining centre', () => {
    const { evaluation } = runVirtualTest(mill, getProfile('prof-runin')!, { seed: 7 });
    expect(evaluation.passed).toBe(true);
    expect(evaluation.results).toHaveLength(4);
  });

  it('passes ISO 10791 acceptance at working speed and load', () => {
    const { evaluation } = runVirtualTest(mill, getProfile('prof-acceptance')!, { seed: 7 });
    expect(evaluation.passed).toBe(true);
  });

  it('passes the thermal soak', () => {
    const { evaluation } = runVirtualTest(mill, getProfile('prof-thermal')!, { seed: 7 });
    expect(evaluation.passed).toBe(true);
  });

  it('trips overload protection during the ride-through test and still passes', () => {
    const sim = new TelemetrySimulator(mill, getProfile('prof-overload')!, { seed: 7 });
    const samples = sim.runToEnd();
    expect(sim.tripped).toBe(true);
    const evaluation = sim.evaluate();
    expect(evaluation.passed).toBe(true);
    expect(evaluation.results.find(r => r.checkId === 'ov-safety')?.passed).toBe(true);
    // After a trip the spindle must be at rest.
    const tripAt = sim.tripTime!;
    const afterTrip = samples.filter(s => s.t >= tripAt);
    expect(Math.max(...afterTrip.map(s => s.rpm))).toBeLessThan(1);
  });

  it('detects bearing wear as an over-temperature failure', () => {
    const { evaluation } = runVirtualTest(mill, getProfile('prof-acceptance')!, {
      seed: 7,
      fault: 'bearing-wear',
    });
    expect(evaluation.passed).toBe(false);
    expect(evaluation.results.find(r => r.checkId === 'acc-temp')?.passed).toBe(false);
  });

  it('detects spindle unbalance as a vibration failure', () => {
    const { evaluation } = runVirtualTest(mill, getProfile('prof-acceptance')!, {
      seed: 7,
      fault: 'spindle-unbalance',
    });
    expect(evaluation.passed).toBe(false);
    expect(evaluation.results.find(r => r.checkId === 'acc-vib')?.passed).toBe(false);
  });

  it('aborting stops the run early and reports it', () => {
    const sim = new TelemetrySimulator(mill, getProfile('prof-thermal')!, { seed: 3 });
    sim.step(2);
    sim.abort();
    expect(sim.finished).toBe(true);
    expect(sim.wasAborted).toBe(true);
    expect(sim.elapsed).toBeLessThan(getProfile('prof-thermal')!.durationSec);
  });

  it('never exceeds a machine\'s rated top speed', () => {
    // The run-in profile is within the lathe's 5000 rpm rating.
    const sim = new TelemetrySimulator(lathe, getProfile('prof-runin')!, { seed: 11 });
    const samples = sim.runToEnd();
    expect(samples.length).toBeGreaterThan(0);
    for (const sample of samples) {
      expect(sample.rpm).toBeGreaterThanOrEqual(0);
      expect(sample.rpm).toBeLessThanOrEqual(lathe.machine!.spindleRpm[1] * 1.05);
      expect(sample.tempC).toBeGreaterThan(0);
      expect(sample.powerKw).toBeGreaterThanOrEqual(0);
      expect(sample.vibrationMms).toBeGreaterThanOrEqual(0);
    }
  });

  it('saturates and fails speed accuracy when a profile exceeds the rating', () => {
    // The lathe is rated to 5000 rpm but the acceptance profile asks for 8000.
    const sim = new TelemetrySimulator(lathe, getProfile('prof-acceptance')!, { seed: 11 });
    sim.runToEnd();
    const evaluation = sim.evaluate();
    expect(evaluation.passed).toBe(false);
    expect(evaluation.results.find(r => r.checkId === 'acc-rpm')?.passed).toBe(false);
  });

  it('produces reproducible pseudo-random streams', () => {
    const a = makePrng(1);
    const b = makePrng(1);
    const seqA = Array.from({ length: 5 }, () => a());
    const seqB = Array.from({ length: 5 }, () => b());
    expect(seqA).toEqual(seqB);
    expect(new Set(seqA).size).toBeGreaterThan(1);
  });
});
