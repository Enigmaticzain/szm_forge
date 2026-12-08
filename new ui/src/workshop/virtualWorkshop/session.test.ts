import { describe, it, expect, beforeEach } from 'vitest';
import {
  canTest,
  createSession,
  findFreeSlot,
  inventorySummary,
  loadSession,
  parseSession,
  saveSession,
  serialiseSession,
  workshopReducer,
} from './session';
import { getCatalogItem } from './catalog';
import { getProfile } from './profiles';
import type { WorkshopSession } from './types';

class MemoryStorage {
  private map = new Map<string, string>();
  getItem(key: string): string | null {
    return this.map.has(key) ? (this.map.get(key) as string) : null;
  }
  setItem(key: string, value: string): void {
    this.map.set(key, String(value));
  }
  removeItem(key: string): void {
    this.map.delete(key);
  }
  clear(): void {
    this.map.clear();
  }
}

describe('workshop session model', () => {
  it('creates an empty session with sane defaults', () => {
    const session = createSession('Bay 1');
    expect(session.name).toBe('Bay 1');
    expect(session.placed).toEqual([]);
    expect(session.runs).toEqual([]);
    expect(session.xrMode).toBe('desktop');
    expect(session.id).toMatch(/^ws-/);
  });

  it('places catalogue items with real names and a free slot', () => {
    let session = createSession();
    session = workshopReducer(session, { type: 'place', catalogId: 'mac-cnc-mill' });
    session = workshopReducer(session, { type: 'place', catalogId: 'mac-cnc-lathe' });
    expect(session.placed).toHaveLength(2);
    expect(session.placed[0].name).toContain('3-Axis CNC');
    expect(session.placed[0].category).toBe('machine');
    // Free-slot search must not stack the two machines on the same footprint.
    const [a, b] = session.placed;
    const gap = Math.hypot(a.position.x - b.position.x, a.position.z - b.position.z);
    expect(gap).toBeGreaterThan(1);
  });

  it('moves, rotates, removes and changes state', () => {
    let session = createSession();
    session = workshopReducer(session, { type: 'place', catalogId: 'mac-cnc-mill' });
    const id = session.placed[0].instanceId;

    session = workshopReducer(session, { type: 'move', instanceId: id, position: { x: 2, y: 0, z: 3 } });
    expect(session.placed[0].position).toEqual({ x: 2, y: 0, z: 3 });

    session = workshopReducer(session, { type: 'rotate', instanceId: id, deltaDeg: 90 });
    expect(session.placed[0].rotationDeg).toBe(90);
    session = workshopReducer(session, { type: 'rotate', instanceId: id, deltaDeg: -180 });
    expect(session.placed[0].rotationDeg).toBe(270);

    session = workshopReducer(session, { type: 'setState', instanceId: id, state: 'running' });
    expect(session.placed[0].state).toBe('running');

    session = workshopReducer(session, { type: 'remove', instanceId: id });
    expect(session.placed).toHaveLength(0);
  });

  it('removing an item also clears its test history', () => {
    let session = createSession();
    session = workshopReducer(session, { type: 'place', catalogId: 'mac-cnc-mill' });
    const id = session.placed[0].instanceId;
    const run = {
      id: 'run-1',
      instanceId: id,
      catalogId: 'mac-cnc-mill',
      profileId: 'prof-runin',
      profileName: 'Run-in',
      startedAt: new Date().toISOString(),
      durationSec: 1,
      status: 'passed' as const,
      samples: [],
      results: [],
      summary: 'ok',
    };
    session = workshopReducer(session, { type: 'recordRun', run });
    expect(session.runs).toHaveLength(1);
    session = workshopReducer(session, { type: 'remove', instanceId: id });
    expect(session.runs).toHaveLength(0);
  });

  it('caps stored runs', () => {
    let session = createSession();
    session = workshopReducer(session, { type: 'place', catalogId: 'mac-cnc-mill' });
    const id = session.placed[0].instanceId;
    for (let i = 0; i < 210; i += 1) {
      session = workshopReducer(session, {
        type: 'recordRun',
        run: {
          id: `run-${i}`,
          instanceId: id,
          catalogId: 'mac-cnc-mill',
          profileId: 'prof-runin',
          profileName: 'Run-in',
          startedAt: new Date().toISOString(),
          durationSec: 1,
          status: 'passed',
          samples: [],
          results: [],
          summary: 'ok',
        },
      });
    }
    expect(session.runs).toHaveLength(200);
  });

  it('assigns test profiles to placed machines', () => {
    let session = createSession();
    session = workshopReducer(session, { type: 'place', catalogId: 'mac-cnc-mill' });
    const id = session.placed[0].instanceId;
    session = workshopReducer(session, { type: 'assignProfile', instanceId: id, profileId: 'prof-thermal' });
    expect(session.placed[0].testProfileId).toBe('prof-thermal');
  });

  it('findFreeSlot avoids overlapping footprints', () => {
    let session = createSession();
    for (const id of ['mac-cnc-mill', 'mac-cnc-lathe', 'mac-robot-arm']) {
      session = workshopReducer(session, { type: 'place', catalogId: id });
    }
    const rack = getCatalogItem('mat-steel-bar')!;
    const slot = findFreeSlot(session.placed, rack.footprint.x / 2, rack.footprint.z / 2);
    const clash = session.placed.some(p => {
      const other = getCatalogItem(p.catalogId)!;
      return Math.abs(p.position.x - slot.x) < (other.footprint.x + rack.footprint.x) / 2 + 0.3
        && Math.abs(p.position.z - slot.z) < (other.footprint.z + rack.footprint.z) / 2 + 0.3;
    });
    expect(clash).toBe(false);
  });

  it('round-trips through JSON and rejects invalid payloads', () => {
    const session = createSession('Round trip');
    const restored = parseSession(serialiseSession(session));
    expect(restored.name).toBe('Round trip');
    expect(() => parseSession('{"foo":1}')).toThrow();
  });

  it('drops unknown catalogue items when loading a session', () => {
    const bogus: WorkshopSession = {
      ...createSession('Bogus'),
      placed: [{ instanceId: 'x', catalogId: 'nope', name: 'x', category: 'machine', position: { x: 0, y: 0, z: 0 }, rotationDeg: 0, state: 'idle' }],
    };
    const restored = parseSession(serialiseSession(bogus));
    expect(restored.placed).toHaveLength(0);
  });

  it('summarises inventory mass, power and test outcomes', () => {
    let session = createSession();
    session = workshopReducer(session, { type: 'place', catalogId: 'mac-cnc-mill' });
    session = workshopReducer(session, { type: 'place', catalogId: 'mat-steel-bar' });
    const summary = inventorySummary(session);
    expect(summary.placedCount).toBe(2);
    expect(summary.byCategory.machine).toBe(1);
    expect(summary.byCategory.material).toBe(1);
    expect(summary.totalMassKg).toBeGreaterThan(0);
    expect(summary.totalPowerKw).toBeCloseTo(getCatalogItem('mac-cnc-mill')!.powerKw!, 1);
  });

  it('canTest only accepts placed machines', () => {
    let session = createSession();
    session = workshopReducer(session, { type: 'place', catalogId: 'mac-cnc-mill' });
    session = workshopReducer(session, { type: 'place', catalogId: 'tl-caliper' });
    expect(canTest(session.placed[0])).toBe(true);
    expect(canTest(session.placed[1])).toBe(false);
    expect(canTest(null)).toBe(false);
  });

  describe('localStorage persistence', () => {
    beforeEach(() => {
      (globalThis as unknown as { window: unknown }).window = { localStorage: new MemoryStorage() };
    });

    it('saves and loads a session', () => {
      const session = workshopReducer(createSession('Persisted'), { type: 'place', catalogId: 'mac-cnc-mill' });
      expect(saveSession(session)).toBe(true);
      const loaded = loadSession();
      expect(loaded?.name).toBe('Persisted');
      expect(loaded?.placed).toHaveLength(1);
    });

    it('returns null when nothing is stored or the payload is corrupt', () => {
      expect(loadSession()).toBeNull();
      window.localStorage.setItem('szm-virtual-workshop/v1', 'not json');
      expect(loadSession()).toBeNull();
    });
  });

  it('keeps profiles and catalogue consistent', () => {
    for (const profile of ['prof-runin', 'prof-acceptance', 'prof-thermal', 'prof-overload']) {
      expect(getProfile(profile)).toBeDefined();
    }
  });
});
