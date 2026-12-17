/**
 * Deterministic telemetry + acceptance-test evaluator for the virtual workshop.
 *
 * The model is intentionally physical rather than cosmetic:
 *  - spindle speed ramps up with a first-order response
 *  - power scales with speed × load plus a fixed parasitic loss
 *  - bearing temperature chases a steady-state with a thermal time constant
 *  - vibration grows with speed² and load, and degrades under injected faults
 *
 * A seeded PRNG keeps every run reproducible, which is what lets a test report
 * be re-generated and diffed the way a real acceptance report would be.
 */
import type {
  CatalogItem,
  CheckResult,
  TelemetrySample,
  TestEvaluation,
  TestProfile,
} from './types';

export type InjectedFault = 'none' | 'bearing-wear' | 'coolant-loss' | 'spindle-unbalance';

export interface TestOptions {
  seed?: number;
  fault?: InjectedFault;
  sampleHz?: number;
  ambientC?: number;
}

export interface SimulationConfig {
  sampleHz: number;
  ambientC: number;
  seed: number;
  fault: InjectedFault;
}

/** mulberry32 — small, fast, deterministic PRNG. */
export function makePrng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function clamp(value: number, min: number, max: number): number {
  return value < min ? min : value > max ? max : value;
}

function noise(prng: () => number, magnitude: number): number {
  return (prng() * 2 - 1) * magnitude;
}

/**
 * Drives a single machine test forward in real time. The UI calls `step(dt)`
 * from its animation loop; the backend can run the whole thing synchronously
 * with `runToEnd()`.
 */
export class TelemetrySimulator {
  readonly item: CatalogItem;
  readonly profile: TestProfile;
  readonly config: SimulationConfig;
  readonly samples: TelemetrySample[] = [];

  private readonly prng: () => number;
  private readonly maxRpm: number;
  private readonly ratedPowerKw: number;
  private readonly capacityFactor: number;
  private t = 0;
  private tempC: number;
  private tripAt: number | null = null;
  private aborted = false;

  constructor(item: CatalogItem, profile: TestProfile, options: TestOptions = {}) {
    this.item = item;
    this.profile = profile;
    this.config = {
      seed: options.seed ?? 1337,
      fault: options.fault ?? 'none',
      sampleHz: options.sampleHz ?? 1,
      ambientC: options.ambientC ?? 22,
    };
    this.prng = makePrng(this.config.seed);
    const caps = item.machine;
    // A machine can never exceed its own rated top speed — if a profile asks for
    // more, the spindle saturates and the speed-accuracy check honestly fails.
    this.maxRpm = Math.max(caps?.spindleRpm[1] ?? profile.targetRpm, 1);
    this.ratedPowerKw = Math.max(item.powerKw ?? 1, 0.5);
    // Big machines tolerate overloads longer than small ones.
    this.capacityFactor = clamp(this.ratedPowerKw / 18, 0.35, 1.4);
    this.tempC = this.config.ambientC;
  }

  get elapsed(): number {
    return this.t;
  }

  get finished(): boolean {
    return this.t >= this.profile.durationSec || this.tripAt !== null || this.aborted;
  }

  get tripped(): boolean {
    return this.tripAt !== null;
  }

  /** Simulation time at which overload protection tripped, if it did. */
  get tripTime(): number | null {
    return this.tripAt;
  }

  get wasAborted(): boolean {
    return this.aborted;
  }

  /** Advance the simulation by dt seconds, emitting one sample per 1/sampleHz. */
  step(dtSec: number): TelemetrySample[] {
    if (this.finished) return [];
    const emitted: TelemetrySample[] = [];
    const frameDt = clamp(dtSec, 0, 1);
    const steps = Math.max(1, Math.round(frameDt * this.config.sampleHz));
    const subDt = frameDt / steps;
    for (let i = 0; i < steps; i += 1) {
      if (this.finished) break;
      this.t += subDt;
      const sample = this.sampleAt(this.t, subDt);
      this.samples.push(sample);
      emitted.push(sample);
    }
    return emitted;
  }

  runToEnd(): TelemetrySample[] {
    while (!this.finished) this.step(0.5);
    return this.samples;
  }

  abort(): void {
    this.aborted = true;
  }

  private sampleAt(time: number, dt: number): TelemetrySample {
    const { profile, config } = this;
    const ramp = clamp(time / 8, 0, 1);
    const speedRatio = clamp(profile.targetRpm / this.maxRpm, 0, 1);

    // Overload protection: sustained >100 % load trips after a machine-dependent delay.
    if (profile.loadPercent > 100 && config.fault !== 'coolant-loss') {
      const tripDelay = 18 / this.capacityFactor;
      if (this.tripAt === null && time >= tripDelay) this.tripAt = time;
    }

    const fault = config.fault;
    const wear = fault === 'bearing-wear' ? 1.8 : 1;
    const unbalance = fault === 'spindle-unbalance' ? 4.0 : 1;
    const cooling = fault === 'coolant-loss' ? 0.25 : 1;

    const rpmTarget = this.tripAt !== null ? 0 : profile.targetRpm * ramp;
    const rpm = clamp(
      Math.max(0, rpmTarget + noise(this.prng, this.maxRpm * 0.004 * ramp)),
      0,
      this.maxRpm * 1.02,
    );

    const parasitic = this.ratedPowerKw * 0.12;
    const loadFactor = (profile.loadPercent / 100) * speedRatio;
    const powerKw = clamp(
      parasitic + this.ratedPowerKw * (0.25 + 0.9 * loadFactor) * ramp + noise(this.prng, this.ratedPowerKw * 0.03),
      0,
      this.ratedPowerKw * 1.6,
    );

    const steadyTemp =
      config.ambientC +
      78 * (profile.loadPercent / 100) * speedRatio * wear * cooling +
      (fault === 'coolant-loss' ? 22 : 0);
    const tau = 45;
    this.tempC += ((steadyTemp - this.tempC) * dt) / tau;
    const tempNoise = noise(this.prng, 0.4);
    const tempC = Math.max(config.ambientC, this.tempC + tempNoise);

    const vibrationMms = Math.max(
      0.05,
      (0.25 + 2.6 * speedRatio * speedRatio * (0.6 + 0.4 * (profile.loadPercent / 100))) *
        unbalance *
        wear +
        noise(this.prng, 0.18),
    );

    return {
      t: Number(time.toFixed(3)),
      rpm: Number(rpm.toFixed(1)),
      tempC: Number(tempC.toFixed(2)),
      powerKw: Number(powerKw.toFixed(2)),
      vibrationMms: Number(vibrationMms.toFixed(3)),
      loadPercent: Number(profile.loadPercent.toFixed(1)),
    };
  }

  /** Evaluate all acceptance checks against the samples collected so far. */
  evaluate(): TestEvaluation {
    const results = this.profile.checks.map(check => this.evaluateCheck(check));
    const passed = results.every(r => r.passed);
    const failed = results.filter(r => !r.passed);
    const summary =
      this.tripAt !== null
        ? `Protection tripped at ${this.tripAt.toFixed(1)} s — ${failed.length} limit(s) exceeded.`
        : failed.length === 0
          ? `All ${results.length} acceptance checks passed over ${this.t.toFixed(0)} s.`
          : `${failed.length} of ${results.length} checks exceeded limits: ${failed
              .map(f => f.label)
              .join(', ')}.`;
    return { passed, results, summary };
  }

  private evaluateCheck(check: TestProfile['checks'][number]): CheckResult {
    const samples = this.samples;
    let observed: number;
    let detail: string;
    let pass: boolean;

    switch (check.kind) {
      case 'temperature': {
        observed = samples.length ? Math.max(...samples.map(s => s.tempC)) : this.tempC;
        pass = observed <= check.limit;
        detail = `Peak ${observed.toFixed(1)} °C vs ${check.limit} °C`;
        break;
      }
      case 'vibration': {
        observed = samples.length ? Math.max(...samples.map(s => s.vibrationMms)) : 0;
        pass = observed <= check.limit;
        detail = `Peak ${observed.toFixed(2)} mm/s vs ${check.limit} mm/s`;
        break;
      }
      case 'power': {
        observed = samples.length ? Math.max(...samples.map(s => s.powerKw)) : 0;
        pass = observed <= check.limit;
        detail = `Peak ${observed.toFixed(2)} kW vs ${check.limit} kW`;
        break;
      }
      case 'rpm': {
        const steady = samples.filter(s => s.t > 8);
        observed = steady.length
          ? Math.max(
              ...steady.map(s => (this.profile.targetRpm > 0 ? (Math.abs(s.rpm - this.profile.targetRpm) / this.profile.targetRpm) * 100 : 0)),
            )
          : 0;
        pass = observed <= check.limit;
        detail = `Max deviation ${observed.toFixed(2)} % vs ±${check.limit} %`;
        break;
      }
      case 'safety': {
        const fault = this.config.fault;
        const tripsAsExpected = this.profile.loadPercent > 100 ? this.tripAt !== null : fault === 'none';
        observed = tripsAsExpected ? 0 : 1;
        pass = tripsAsExpected;
        detail = tripsAsExpected
          ? this.tripAt !== null
            ? `Protection tripped at ${this.tripAt.toFixed(1)} s`
            : 'No fault present — protection armed'
          : 'Safety function did not respond as required';
        break;
      }
      default: {
        observed = 0;
        pass = false;
        detail = 'Unknown check kind';
      }
    }

    return {
      checkId: check.id,
      label: check.label,
      passed: pass,
      observed: Number(observed.toFixed(3)),
      limit: check.limit,
      unit: check.unit,
      detail,
    };
  }
}

/** Convenience: run a full test synchronously and return the evaluation + samples. */
export function runVirtualTest(
  item: CatalogItem,
  profile: TestProfile,
  options: TestOptions = {},
): { samples: TelemetrySample[]; evaluation: TestEvaluation } {
  const sim = new TelemetrySimulator(item, profile, options);
  const samples = sim.runToEnd();
  return { samples, evaluation: sim.evaluate() };
}

/** One-line verdict used by history rows and the status bar. */
export function verdictLabel(passed: boolean, tripped: boolean): string {
  if (tripped) return 'TRIPPED';
  return passed ? 'PASS' : 'FAIL';
}
