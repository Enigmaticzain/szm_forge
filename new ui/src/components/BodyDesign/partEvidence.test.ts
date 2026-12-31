import { describe, expect, it, vi } from 'vitest';
import {
  buildMaterialOptions,
  buildPartEvidenceInput,
  buildPartEvidenceRequest,
  createPartEvidenceResolver,
  parsePartEvidenceResponse,
  resolvePartEvidence,
  type PartEvidenceShape,
  type PartMaterial,
} from './partEvidence';

const steel: PartMaterial = {
  id: 'fixture-steel', name: 'Independent fixture steel', density: 7800,
  source: 'Independent fixture catalogue', provenance: 'authored',
};
const cube = (overrides: Partial<PartEvidenceShape> = {}): PartEvidenceShape => ({
  id: 'A', name: 'Cube A', type: 'box', lengthUnit: 'mm', revision: 4,
  position: { x: 0, y: 0, z: 0 }, size: { x: 10, y: 10, z: 10 }, materialId: steel.id,
  ...overrides,
});

function response(volume = 1000, mass = 0.0078, method = 'OpenCascade_GProp', extra: Record<string, unknown> = {}) {
  return {
    kernel: method === 'OpenCascade_GProp' ? 'opencascade' : 'manifold',
    geometry_representation: method === 'OpenCascade_GProp' ? 'exact_brep' : 'triangulated_solid',
    measurement_method: method,
    units: { length: 'mm', volume: 'mm^3', density: 'kg/m^3', mass: 'kg' },
    volume_mm3: volume,
    mass_kg: mass,
    density_kg_m3: 7800,
    ...extra,
  };
}

function json(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), { status, headers: { 'Content-Type': 'application/json' } });
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}

const success = () => vi.fn<typeof fetch>().mockImplementation(async () => json(response()));

describe('part evidence adapter', () => {
  it('builds a typed box request in millimetres and compares raw kg with displayed grams', async () => {
    const fetcher = success();
    const input = buildPartEvidenceInput(cube(), [steel]);
    expect(input?.issue).toBeNull();
    expect(input?.revision).toBe(4);
    expect(input?.fingerprint).toMatch(/^[a-f0-9]{16}$/);
    expect(buildPartEvidenceRequest(input!)).toEqual({
      spec: { kind: 'box', length: 10, width: 10, height: 10 }, density_kg_m3: 7800,
    });

    const result = await resolvePartEvidence('A', cube(), [steel], { fetcher });
    expect(fetcher).toHaveBeenCalledWith('/api/cad/mass-properties', expect.objectContaining({ method: 'POST' }));
    const init = fetcher.mock.calls[0][1]!;
    expect(JSON.parse(init.body as string)).toEqual({
      spec: { kind: 'box', length: 10, width: 10, height: 10 }, density_kg_m3: 7800,
    });
    expect(result).toMatchObject({
      occurrenceId: 'A', revision: 4, status: 'ready', method: 'OpenCascade_GProp',
      densitySource: steel.source, densityKgM3: 7800, volumeMm3: 1000, massG: 7.8, value: 7.8,
      volume: { value: 1000, unit: 'mm³' }, mass: { value: 7.8, unit: 'g' },
      raw: { volumeMm3: 1000, massKg: 0.0078 }, confidence: { level: 'high' },
    });
    expect(result?.raw?.massKg).toBe(0.0078);
    expect(result?.mass?.value).toBe(7.8);
    expect(buildPartEvidenceInput(cube({ revision: 'rev-A' }), [steel])?.revision).toBe('rev-A');
  });

  it('keeps missing provenance unverified even for a manually constructed known-density input', () => {
    const input = buildPartEvidenceInput(cube(), [steel])!;
    const withoutProvenance = {
      ...input,
      density: { ...input.density, provenance: undefined },
    };
    const parsed = parsePartEvidenceResponse(withoutProvenance, response());
    expect(parsed.confidence.level).toBe('medium');
    expect(parsed.confidence.label).toMatch(/density unverified/);
    expect(parsed.message).toMatch(/missing or unverified density provenance/);
  });

  it('converts an explicitly metre-tagged cube and doubles one dimension independently', async () => {
    const fetcher = vi.fn()
      .mockResolvedValueOnce(json(response()))
      .mockResolvedValueOnce(json(response(2000, 0.0156)));
    const metreCube = cube({ lengthUnit: 'm', size: { x: 0.01, y: 0.01, z: 0.01 } });
    const first = await resolvePartEvidence('A', metreCube, [steel], { fetcher });
    const doubled = await resolvePartEvidence('A', { ...metreCube, size: { x: 0.02, y: 0.01, z: 0.01 }, revision: 5 }, [steel], { fetcher });
    expect(first?.massG).toBe(7.8);
    expect(doubled?.massG).toBe(15.6);
    expect(doubled?.raw?.massKg).toBe(0.0156);
    expect(doubled?.fingerprint).not.toBe(first?.fingerprint);
    expect(JSON.parse(fetcher.mock.calls[1][1].body).spec).toEqual({ kind: 'box', length: 20, width: 10, height: 10 });
  });

  it('uses the same route for mesh solids and does not invent mass when density is missing', async () => {
    const fetcher = vi.fn<typeof fetch>().mockImplementation(async () => json(response(1000, undefined as unknown as number, 'mesh_integration', { mass_kg: null, density_kg_m3: null })));
    const result = await resolvePartEvidence('A', cube({ materialId: undefined }), [steel], { fetcher });
    expect(JSON.parse(fetcher.mock.calls[0][1]!.body as string)).toEqual({ spec: { kind: 'box', length: 10, width: 10, height: 10 } });
    expect(result).toMatchObject({ status: 'missing-material', volumeMm3: 1000, mass: null, method: 'mesh_integration', confidence: { level: 'medium' } });
    expect(result?.message).toMatch(/select a material/i);
  });

  it('does not measure unknown units, sheets, custom geometry or a non-circular cylinder', async () => {
    const fetcher = success();
    for (const [part, code] of [
      [cube({ lengthUnit: undefined }), 'unknown-units'],
      [cube({ lengthUnit: 'furlong' }), 'unknown-units'],
      [cube({ type: 'plate', size: { x: 10, y: 0, z: 10 } }), 'invalid-geometry'],
      [cube({ type: 'custom' }), 'unsupported'],
      [cube({ customGeometry: { uuid: 'sheet', getAttribute: () => null } }), 'unsupported'],
      [cube({ type: 'cylinder', size: { x: 10, y: 10, z: 20 } }), 'unsupported'],
    ] as const) {
      const result = await resolvePartEvidence('A', part, [steel], { fetcher });
      expect(result?.status).toBe(code);
      expect(result?.mass).toBeNull();
    }
    expect(fetcher).not.toHaveBeenCalled();
  });

  it('supports a positive solid plate and a circular cylinder without treating a bounding box as a solid', async () => {
    const fetcher = success();
    await resolvePartEvidence('A', cube({ type: 'plate', size: { x: 10, y: 2, z: 10 } }), [steel], { fetcher });
    await resolvePartEvidence('A', cube({ type: 'cylinder', size: { x: 10, y: 20, z: 10 } }), [steel], { fetcher });
    expect(JSON.parse(fetcher.mock.calls[0][1]!.body as string).spec).toEqual({ kind: 'box', length: 10, width: 2, height: 10 });
    expect(JSON.parse(fetcher.mock.calls[1][1]!.body as string).spec).toEqual({ kind: 'cylinder', radius: 5, height: 20 });
  });

  it('rejects inconsistent units, unproven surfaces and unsolicited mass rather than guessing', async () => {
    const input = buildPartEvidenceInput(cube(), [steel])!;
    for (const raw of [
      response(1000, 0.0078, 'OpenCascade_GProp', { units: { volume: 'm^3', mass: 'kg' } }),
      response(1000, 0.0078, 'mesh_integration', { geometry_representation: 'triangulated_surface' }),
      response(1000, 0.0078, 'mesh_integration', { solid_mass_suitable: false }),
      response(1000, 0.0078, 'OpenCascade_GProp', { density_kg_m3: 9000 }),
      response(1000, 0.008, 'OpenCascade_GProp'),
      response(1000, 0.0078, 'OpenCascade_GProp', { measurement_method: 'bounding_box' }),
      response(1000, 0.0078, 'OpenCascade_GProp', { occurrence_id: 'B' }),
      response(1000, 0.0078, 'OpenCascade_GProp', { input_fingerprint: 'different' }),
      response(1000, 0.0078, 'OpenCascade_GProp', { revision: 5 }),
    ]) {
      const parsed = parsePartEvidenceResponse(input, raw);
      expect(parsed.status).toBe('invalid-response');
      expect(parsed.mass).toBeNull();
    }
    const noMaterial = buildPartEvidenceInput(cube({ materialId: undefined }), [steel])!;
    expect(parsePartEvidenceResponse(noMaterial, response()).mass).toBeNull();
    expect(parsePartEvidenceResponse(input, response(1000, 0.0078, 'OpenCascade_GProp', { occurrence_id: 'A', input_fingerprint: input.fingerprint, revision: 4 })).massG).toBe(7.8);
    expect(parsePartEvidenceResponse(input, response(1000, 0.0078, 'OpenCascade_GProp', { density_kg_m3: undefined }))).toMatchObject({ status: 'invalid-response', mass: null });
  });

  it('allows independent service rounding but rejects mass outside that precision', () => {
    const input = buildPartEvidenceInput(cube(), [steel])!;
    const expected = 1000 * 7800 * 1e-9;
    const meshRounding = 0.5e-6 + 0.5e-4 * 7800 * 1e-9;
    const exactRounding = 0.5e-9 + 0.5e-6 * 7800 * 1e-9;
    for (const [method, rounding] of [['mesh_integration', meshRounding], ['OpenCascade_GProp', exactRounding]] as const) {
      expect(parsePartEvidenceResponse(input, response(1000, expected + rounding * 0.95, method)).status).toBe('ready');
      expect(parsePartEvidenceResponse(input, response(1000, expected - rounding * 0.95, method)).status).toBe('ready');
      expect(parsePartEvidenceResponse(input, response(1000, expected + rounding * 1.05, method)).status).toBe('invalid-response');
      expect(parsePartEvidenceResponse(input, response(1000, expected - rounding * 1.05, method)).mass).toBeNull();
    }
  });

  it('drops A delivered after B and a wrong-fingerprint reply, even when fetch ignores abort', async () => {
    const a = deferred<Response>();
    const b = deferred<Response>();
    const fetcher = vi.fn().mockReturnValueOnce(a.promise).mockReturnValueOnce(b.promise);
    const resolver = createPartEvidenceResolver({ fetcher });
    const aPromise = resolver.resolve('A', cube(), [steel]);
    const bPromise = resolver.resolve('B', cube({ id: 'B', revision: 2 }), [steel]);
    b.resolve(json(response(2000, 0.0156)));
    a.resolve(json(response()));
    expect(await aPromise).toBeNull();
    expect(await bPromise).toMatchObject({ occurrenceId: 'B', volumeMm3: 2000, massG: 15.6 });

    const old = deferred<Response>();
    const fresh = deferred<Response>();
    const editedFetcher = vi.fn().mockReturnValueOnce(old.promise).mockReturnValueOnce(fresh.promise);
    const editedResolver = createPartEvidenceResolver({ fetcher: editedFetcher });
    const oldPromise = editedResolver.resolve('A', cube(), [steel]);
    const freshPromise = editedResolver.resolve('A', cube({ size: { x: 20, y: 10, z: 10 }, revision: 5 }), [steel]);
    fresh.resolve(json(response(2000, 0.0156)));
    old.resolve(json(response()));
    expect(await oldPromise).toBeNull();
    expect(await freshPromise).toMatchObject({ occurrenceId: 'A', revision: 5, massG: 15.6 });
  });

  it('reports offline, HTTP errors and invalid JSON without a mass', async () => {
    const offline = await resolvePartEvidence('A', cube(), [steel], { fetcher: vi.fn().mockRejectedValue(new TypeError('Failed to fetch')) });
    expect(offline).toMatchObject({ status: 'offline', mass: null });
    const rejected = await resolvePartEvidence('A', cube(), [steel], { fetcher: vi.fn(async () => json({ detail: { reason: 'mesh must be watertight' } }, 422)) });
    expect(rejected).toMatchObject({ status: 'rejected', mass: null, httpStatus: 422 });
    expect(rejected?.message).toContain('watertight');
    const invalid = await resolvePartEvidence('A', cube(), [steel], { fetcher: vi.fn(async () => new Response('<html>not the service</html>', { status: 200 })) });
    expect(invalid).toMatchObject({ status: 'invalid-response', mass: null });
  });

  it('exposes the existing project and bundled catalogues without duplicate IDs', () => {
    const options = buildMaterialOptions([steel, { ...steel, name: 'duplicate' }]);
    expect(options.filter(option => option.id === steel.id)).toHaveLength(1);
    expect(options.find(option => option.id === 'MAT-SS-17-4PH')).toMatchObject({ density: 7800, source: 'Machine Creation KB Part 1' });
  });

  it('does not promote a material with unrecorded provenance to authored data', () => {
    const legacy = { ...steel, provenance: undefined };
    const options = buildMaterialOptions([legacy]);
    expect(options.find(option => option.id === legacy.id)?.provenance).toBe('unverified');
    const input = buildPartEvidenceInput(cube({ materialId: legacy.id }), [legacy]);
    expect(input?.density.provenance).toBe('unverified');
  });
});
