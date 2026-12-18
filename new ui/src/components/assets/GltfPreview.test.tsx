// @vitest-environment jsdom
/**
 * 10.019 — attributed glTF preview proofs.
 *
 * Browser harness: jsdom + a minimal WebGL2 context shim installed on
 * `HTMLCanvasElement.prototype.getContext`. The shim only supplies the GL
 * context jsdom cannot; every line above it is the real product code —
 * `THREE.WebGLRenderer` runs its actual initialization, capability,
 * shader/program and draw paths against it, `GLTFLoader` parses the real
 * GLB bytes, and `Box3.expandByObject` does the measuring.
 *
 * Proofs:
 *  1. A 0.1 m node under a scale-2 parent measures 200 mm (pure path and
 *     full loader+renderer path agree).
 *  2. A missing required extension is rejected before any geometry work.
 *  3. Repeated open/dispose cycles leave no growing geometry count.
 *  4. Preview alone cannot enable simulation (visual-only default).
 * Plus: unsupported-extension badge, source link, fetch policy, rights,
 * texture budget, and recovery after a rejected input.
 */
import { useState } from 'react';
import { render, screen, fireEvent, cleanup, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { describe, it, expect, beforeAll, afterAll, afterEach, vi } from 'vitest';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { GltfPreview, type GltfLoadReport, type GltfSource } from './GltfPreview';
import {
  AssetRecord,
  GltfPreviewError,
  analyzeGltfExtensions,
  assertApprovedSourceUrl,
  countSceneResources,
  defaultEligibility,
  estimateImageBytes,
  findExternalUris,
  formatSizeMm,
  gateGltfBytes,
  isVisualOnly,
  measureBounds,
  readGltfJson,
  simulationEnabled,
} from './gltfMetrics';

// ---------------------------------------------------------------------------
// WebGL2 context shim (harness only — product code is untouched)
// ---------------------------------------------------------------------------

function createWebGl2Mock(canvas: HTMLCanvasElement): WebGL2RenderingContext {
  const constValues = new Map<string, number>();
  const constNames = new Map<number, string>();
  let nextConst = 0x9e00;
  const constant = (name: string): number => {
    let value = constValues.get(name);
    if (value === undefined) {
      value = nextConst++;
      constValues.set(name, value);
      constNames.set(value, name);
    }
    return value;
  };

  const width = canvas.width || 300;
  const height = canvas.height || 150;
  const params: Record<string, unknown> = {
    VERSION: 'WebGL 2.0',
    SHADING_LANGUAGE_VERSION: 'WebGL GLSL ES 3.00',
    VIEWPORT: [0, 0, width, height],
    SCISSOR_BOX: [0, 0, width, height],
    MAX_TEXTURE_IMAGE_UNITS: 16,
    MAX_VERTEX_TEXTURE_IMAGE_UNITS: 16,
    MAX_COMBINED_TEXTURE_IMAGE_UNITS: 32,
    MAX_TEXTURE_SIZE: 8192,
    MAX_CUBE_MAP_TEXTURE_SIZE: 8192,
    MAX_VERTEX_ATTRIBS: 16,
    MAX_VERTEX_UNIFORM_VECTORS: 1024,
    MAX_VARYING_VECTORS: 30,
    MAX_FRAGMENT_UNIFORM_VECTORS: 1024,
    MAX_VERTEX_UNIFORM_COMPONENTS: 4096,
    MAX_FRAGMENT_UNIFORM_COMPONENTS: 4096,
    MAX_VARYING_COMPONENTS: 60,
    MAX_RENDERBUFFER_SIZE: 8192,
    MAX_UNIFORM_BUFFER_BINDINGS: 24,
    MAX_UNIFORM_BLOCK_SIZE: 65536,
    MAX_SAMPLES: 4,
    SAMPLES: 0,
    ALIASED_LINE_WIDTH_RANGE: [1, 1],
    ALIASED_POINT_SIZE_RANGE: [1, 1024],
  };

  const dispatch = (name: string, args: unknown[]): unknown => {
    switch (name) {
      case 'getParameter': {
        const pname = typeof args[0] === 'number' ? constNames.get(args[0]) : undefined;
        if (pname !== undefined && pname in params) return params[pname];
        return 4096;
      }
      case 'getShaderPrecisionFormat':
        return { rangeMin: 127, rangeMax: 127, precision: 23 };
      case 'getShaderParameter':
        return true;
      case 'getProgramParameter': {
        const pname = typeof args[1] === 'number' ? constNames.get(args[1]) : undefined;
        if (pname === 'ACTIVE_UNIFORMS' || pname === 'ACTIVE_ATTRIBUTES') return 0;
        return true;
      }
      case 'getShaderInfoLog':
      case 'getProgramInfoLog':
        return '';
      case 'getSupportedExtensions':
        return [];
      case 'getExtension':
        return null;
      case 'getError':
        return constant('NO_ERROR');
      case 'checkFramebufferStatus':
        return constant('FRAMEBUFFER_COMPLETE');
      case 'isContextLost':
        return false;
      case 'getContextAttributes':
        return { alpha: true, depth: true, stencil: false, antialias: true, premultipliedAlpha: true, preserveDrawingBuffer: false };
      case 'getUniformLocation':
      case 'getActiveUniform':
      case 'getActiveAttrib':
        return null;
      case 'getAttribLocation':
        return -1;
      default:
        if (name.startsWith('create')) return {};
        if (name.startsWith('delete') || name.startsWith('bind') || name.startsWith('draw')) return undefined;
        return true;
    }
  };

  const target: Record<string, unknown> = {
    canvas,
    drawingBufferWidth: width,
    drawingBufferHeight: height,
  };
  return new Proxy(target, {
    get(t, prop) {
      if (typeof prop !== 'string') return undefined;
      if (prop in t) return t[prop];
      if (/^[A-Z][A-Z0-9_]*$/.test(prop)) return constant(prop);
      return (...args: unknown[]) => dispatch(prop, args);
    },
  }) as unknown as WebGL2RenderingContext;
}

const realGetContext = HTMLCanvasElement.prototype.getContext;
let shimActive = false;

beforeAll(() => {
  HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string) {
    if (shimActive && type === 'webgl2') return createWebGl2Mock(this);
    return null;
  } as typeof HTMLCanvasElement.prototype.getContext;
  shimActive = true;
});

afterAll(() => {
  HTMLCanvasElement.prototype.getContext = realGetContext;
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

// ---------------------------------------------------------------------------
// Owned fixture + glb helpers
// ---------------------------------------------------------------------------

// Resolve the owned fixture: vitest's import.meta.url is http-scheme under
// the jsdom environment, so fall back to the product root ("new ui") where
// the mandated replay command runs.
function resolveFixturePath(): string {
  try {
    return fileURLToPath(new URL('./fixtures/owned_box0p1_scale2.glb', import.meta.url));
  } catch {
    return `${process.cwd()}/src/components/assets/fixtures/owned_box0p1_scale2.glb`;
  }
}
// Copy into an ArrayBuffer of the *test realm*: vitest's jsdom environment
// runs modules inside a VM context, so Node Buffers carry an outer-realm
// ArrayBuffer and would fail GLTFLoader's `data instanceof ArrayBuffer`
// check. Real browsers have a single realm and never hit this.
function toRealmBuffer(source: Uint8Array | Buffer): ArrayBuffer {
  return new Uint8Array(source).buffer as ArrayBuffer;
}
const fixturePath = resolveFixturePath();
const fixtureBytes = toRealmBuffer(readFileSync(fixturePath));

function splitGlb(buffer: ArrayBuffer): { json: Record<string, unknown>; bin: Uint8Array } {
  const view = new DataView(buffer);
  let offset = 12;
  let json: Record<string, unknown> | null = null;
  let bin = new Uint8Array(0);
  while (offset + 8 <= view.getUint32(8, true)) {
    const length = view.getUint32(offset, true);
    const type = view.getUint32(offset + 4, true);
    const body = new Uint8Array(buffer, offset + 8, length);
    if (type === 0x4e4f534a) json = JSON.parse(new TextDecoder().decode(body));
    if (type === 0x004e4942) bin = body.slice();
    offset += 8 + length;
  }
  if (!json) throw new Error('fixture has no JSON chunk');
  return { json, bin };
}

function encodeGlb(json: unknown, bin: Uint8Array = new Uint8Array(0)): ArrayBuffer {
  const jsonBody = Buffer.from(JSON.stringify(json), 'utf8');
  const jsonPad = (4 - (jsonBody.length % 4)) % 4;
  const jsonChunk = Buffer.concat([jsonBody, Buffer.alloc(jsonPad, 0x20)]);
  const binPad = (4 - (bin.length % 4)) % 4;
  const binChunk = Buffer.concat([Buffer.from(bin), Buffer.alloc(binPad, 0)]);
  const total = 12 + 8 + jsonChunk.length + 8 + binChunk.length;
  const out = Buffer.alloc(total);
  out.writeUInt32LE(0x46546c67, 0);
  out.writeUInt32LE(2, 4);
  out.writeUInt32LE(total, 8);
  let o = 12;
  out.writeUInt32LE(jsonChunk.length, o);
  out.writeUInt32LE(0x4e4f534a, o + 4);
  jsonChunk.copy(out, o + 8);
  o += 8 + jsonChunk.length;
  out.writeUInt32LE(binChunk.length, o);
  out.writeUInt32LE(0x004e4942, o + 4);
  binChunk.copy(out, o + 8);
  return toRealmBuffer(out);
}

const { json: fixtureJson, bin: fixtureBin } = splitGlb(fixtureBytes);

function makeRecord(overrides: Partial<AssetRecord> = {}): AssetRecord {
  return {
    provider: 'owned',
    package_id: 'box0p1-scale2',
    revision: 'r1',
    path: 'new ui/src/components/assets/fixtures/owned_box0p1_scale2.glb',
    sha256: '547fa912b6af5acc4d4d73f981270cdb72f653fe774d6a8b1cd0493a26f78812',
    source: { metres_per_unit: 1, up: 'Y', hand: 'right' },
    attribution: {
      label: 'SZM Forge owned fixture · 10.019',
      href: 'docs/reports/10.019/report.md',
    },
    rights: { view: 'allowed', redistribute: 'allowed' },
    eligible: defaultEligibility(),
    ...overrides,
  };
}

// ---------------------------------------------------------------------------
// Pure proofs — physical measurement
// ---------------------------------------------------------------------------

describe('gltfMetrics · physical measurement', () => {
  it('measures a 0.1 m node under a scale-2 parent as 200 mm', () => {
    const root = new THREE.Object3D();
    root.scale.set(2, 2, 2);
    const child = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.1, 0.1));
    root.add(child);
    const bounds = measureBounds(root);
    expect(bounds.empty).toBe(false);
    expect(bounds.size.x).toBeCloseTo(0.2, 6);
    expect(bounds.size.y).toBeCloseTo(0.2, 6);
    expect(bounds.size.z).toBeCloseTo(0.2, 6);
    expect(formatSizeMm(bounds.size)).toBe('200.0 × 200.0 × 200.0 mm');
  });

  it('keeps an unscaled 0.1 m box at 100 mm and a 10 mm box at 10 mm', () => {
    const big = measureBounds(new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.1, 0.1)));
    expect(formatSizeMm(big.size)).toBe('100.0 × 100.0 × 100.0 mm');
    const small = measureBounds(new THREE.Mesh(new THREE.BoxGeometry(0.01, 0.01, 0.01)));
    expect(formatSizeMm(small.size)).toBe('10.0 × 10.0 × 10.0 mm');
  });

  it('reports an empty scene instead of inventing a size', () => {
    const bounds = measureBounds(new THREE.Group());
    expect(bounds.empty).toBe(true);
    expect(Number.isFinite(bounds.size.x)).toBe(true);
  });
});

// ---------------------------------------------------------------------------
// Pure proofs — container, gates, fetch policy, eligibility
// ---------------------------------------------------------------------------

describe('gltfMetrics · container and pre-load gates', () => {
  it('reads the owned GLB json header', () => {
    const json = readGltfJson(fixtureBytes);
    expect(json.asset?.version).toBe('2.0');
    expect(json.nodes).toHaveLength(2);
  });

  it('rejects malformed containers with a typed error', () => {
    expect(() => readGltfJson(new ArrayBuffer(4))).toThrowError(GltfPreviewError);
    try {
      readGltfJson(new Uint8Array([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]).buffer);
      expect.unreachable('malformed bytes must throw');
    } catch (e) {
      expect((e as GltfPreviewError).code).toBe('malformed-glb');
    }
  });

  it('rejects a missing required extension before any geometry work', () => {
    const json = { ...fixtureJson, extensionsUsed: ['VENDOR_MADE_UP'], extensionsRequired: ['VENDOR_MADE_UP'] };
    try {
      gateGltfBytes(encodeGlb(json, fixtureBin));
      expect.unreachable('required missing extension must be rejected');
    } catch (e) {
      expect((e as GltfPreviewError).code).toBe('missing-required-extension');
      expect((e as Error).message).toContain('VENDOR_MADE_UP');
    }
  });

  it('non-vacuity control: a supported required extension passes the gate', () => {
    const json = { ...fixtureJson, extensionsUsed: ['KHR_texture_transform'], extensionsRequired: ['KHR_texture_transform'] };
    const gate = gateGltfBytes(encodeGlb(json, fixtureBin));
    expect(gate.extensions.missingRequired).toEqual([]);
    expect(gate.extensions.required).toEqual(['KHR_texture_transform']);
  });

  it('classifies used-but-unsupported extensions for the badge', () => {
    const json = { ...fixtureJson, extensionsUsed: ['KHR_texture_basisu', 'KHR_materials_unlit'] };
    const analysis = analyzeGltfExtensions(json);
    expect(analysis.unsupportedUsed).toEqual(['KHR_texture_basisu']);
    expect(analysis.missingRequired).toEqual([]);
  });

  it('refuses external resource URIs and accepts data: URIs', () => {
    const external = { ...fixtureJson, buffers: [{ byteLength: 10, uri: 'https://evil.example/part.bin' }] };
    expect(findExternalUris(external)).toEqual(['https://evil.example/part.bin']);
    try {
      gateGltfBytes(encodeGlb(external, fixtureBin));
      expect.unreachable('external uri must be rejected');
    } catch (e) {
      expect((e as GltfPreviewError).code).toBe('external-resource');
    }
    const dataUri = { ...fixtureJson, buffers: [{ byteLength: 10, uri: 'data:application/octet-stream;base64,AAAAAAAAAAA=' }] };
    expect(findExternalUris(dataUri)).toEqual([]);
  });

  it('enforces the texture budget from embedded image bytes', () => {
    const withImage = { ...fixtureJson, images: [{ bufferView: 0 }] };
    expect(estimateImageBytes(withImage)).toBe(288);
    try {
      gateGltfBytes(encodeGlb(withImage, fixtureBin), 100);
      expect.unreachable('over-budget texture payload must be rejected');
    } catch (e) {
      expect((e as GltfPreviewError).code).toBe('texture-budget-exceeded');
    }
    expect(gateGltfBytes(encodeGlb(withImage, fixtureBin), 1024).imageBytes).toBe(288);
  });

  it('allows relative URLs, approves named origins and rejects everything else', () => {
    expect(() => assertApprovedSourceUrl('/assets/owned/box.glb', [])).not.toThrow();
    expect(() => assertApprovedSourceUrl('https://assets.example/box.glb', ['https://assets.example'])).not.toThrow();
    expect(() => assertApprovedSourceUrl('https://evil.example/box.glb', ['https://assets.example'])).toThrowError(
      GltfPreviewError,
    );
    expect(() => assertApprovedSourceUrl('ftp://assets.example/box.glb', ['ftp://assets.example'])).toThrowError(
      GltfPreviewError,
    );
  });

  it('defaults to visual-only and simulation stays gated off', () => {
    const eligible = defaultEligibility();
    expect(isVisualOnly(eligible)).toBe(true);
    expect(simulationEnabled(eligible)).toBe(false);
    expect(eligible).toEqual({ preview: true, collision: false, dynamics: false, manufacture: false });
  });
});

// ---------------------------------------------------------------------------
// Panel proofs — real renderer in the browser harness
// ---------------------------------------------------------------------------

describe('GltfPreview · panel with the real renderer', () => {
  it('renders the owned fixture with a 200 mm readout, source link and visual-only badge', async () => {
    const reports: GltfLoadReport[] = [];
    const record = makeRecord();
    render(
      <GltfPreview
        record={record}
        source={{ kind: 'bytes', bytes: fixtureBytes }}
        onClose={() => {}}
        onLoaded={r => reports.push(r)}
      />,
    );

    const readout = await screen.findByTestId('gltf-size-readout');
    expect(readout).toHaveTextContent('200.0 × 200.0 × 200.0 mm');
    expect(readout).toHaveTextContent('glTF Y-up');

    expect(screen.getByTestId('gltf-source-link')).toHaveAttribute('href', 'docs/reports/10.019/report.md');
    expect(screen.getByTestId('gltf-identity')).toHaveTextContent('owned/box0p1-scale2 @ r1');
    expect(screen.getByTestId('gltf-visual-only-badge')).toBeInTheDocument();
    expect(screen.getByTestId('gltf-canvas')).toBeInTheDocument();
    expect(screen.queryByTestId('gltf-error')).not.toBeInTheDocument();

    // The real WebGLRenderer constructed and executed its render path:
    // the mesh's geometry is registered in renderer.info.memory.geometries.
    expect(reports).toHaveLength(1);
    const report = reports[0];
    expect(report.resources).toEqual({ meshes: 1, geometries: 1, materials: 1, textures: 0 });
    expect(report.renderer).toBeInstanceOf(THREE.WebGLRenderer);
    expect(report.renderer.info.memory.geometries).toBeGreaterThanOrEqual(1);
    expect(report.sizeM.x).toBeCloseTo(0.2, 6);
    expect(countSceneResources(report.scene)).toEqual(report.resources);
  });

  it('rejects a missing required extension without invoking the loader', async () => {
    const parseSpy = vi.spyOn(GLTFLoader.prototype, 'parse');
    const errors: GltfPreviewError[] = [];
    const json = { ...fixtureJson, extensionsUsed: ['VENDOR_MADE_UP'], extensionsRequired: ['VENDOR_MADE_UP'] };
    render(
      <GltfPreview
        record={makeRecord()}
        source={{ kind: 'bytes', bytes: encodeGlb(json, fixtureBin) }}
        onClose={() => {}}
        onError={e => errors.push(e)}
      />,
    );

    const alert = await screen.findByTestId('gltf-error');
    expect(alert).toHaveAttribute('role', 'alert');
    expect(screen.getByTestId('gltf-error-code')).toHaveTextContent('missing-required-extension');
    expect(alert).toHaveTextContent('VENDOR_MADE_UP');
    expect(screen.queryByTestId('gltf-size-readout')).not.toBeInTheDocument();
    expect(parseSpy).not.toHaveBeenCalled();
    expect(errors).toHaveLength(1);
    expect(errors[0].code).toBe('missing-required-extension');
  });

  it('keeps a used-but-unsupported extension visible on a badge while still rendering', async () => {
    const json = { ...fixtureJson, extensionsUsed: ['KHR_texture_basisu'] };
    render(
      <GltfPreview
        record={makeRecord()}
        source={{ kind: 'bytes', bytes: encodeGlb(json, fixtureBin) }}
        onClose={() => {}}
      />,
    );
    const readout = await screen.findByTestId('gltf-size-readout');
    expect(readout).toHaveTextContent('200.0 × 200.0 × 200.0 mm');
    const badge = screen.getByTestId('gltf-extension-badge');
    expect(badge).toHaveTextContent('Unsupported extension: KHR_texture_basisu');
  });

  it('refuses an unapproved remote origin before any fetch is issued', async () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal('fetch', fetchSpy);
    const errors: GltfPreviewError[] = [];
    render(
      <GltfPreview
        record={makeRecord()}
        source={{ kind: 'url', url: 'https://evil.example/box.glb' }}
        onClose={() => {}}
        onError={e => errors.push(e)}
      />,
    );
    await screen.findByTestId('gltf-error');
    expect(screen.getByTestId('gltf-error-code')).toHaveTextContent('unapproved-origin');
    expect(fetchSpy).not.toHaveBeenCalled();
    expect(errors[0].code).toBe('unapproved-origin');
  });

  it('loads through an approved origin fetch (network boundary stubbed)', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({ ok: true, status: 200, arrayBuffer: async () => fixtureBytes });
    vi.stubGlobal('fetch', fetchSpy);
    render(
      <GltfPreview
        record={makeRecord()}
        source={{ kind: 'url', url: 'https://assets.example/box.glb', approvedOrigins: ['https://assets.example'] }}
        onClose={() => {}}
      />,
    );
    const readout = await screen.findByTestId('gltf-size-readout');
    expect(readout).toHaveTextContent('200.0 × 200.0 × 200.0 mm');
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    expect(fetchSpy).toHaveBeenCalledWith('https://assets.example/box.glb');
  });

  it('refuses a denied viewing right before touching the bytes', async () => {
    const parseSpy = vi.spyOn(GLTFLoader.prototype, 'parse');
    render(
      <GltfPreview
        record={makeRecord({ rights: { view: 'denied', redistribute: 'unknown' } })}
        source={{ kind: 'bytes', bytes: fixtureBytes }}
        onClose={() => {}}
      />,
    );
    await screen.findByTestId('gltf-error');
    expect(screen.getByTestId('gltf-error-code')).toHaveTextContent('rights-denied');
    expect(parseSpy).not.toHaveBeenCalled();
  });

  it('enforces the texture budget from the panel', async () => {
    const json = { ...fixtureJson, images: [{ bufferView: 0 }] };
    render(
      <GltfPreview
        record={makeRecord()}
        source={{ kind: 'bytes', bytes: encodeGlb(json, fixtureBin) }}
        onClose={() => {}}
        maxTextureBytes={100}
      />,
    );
    await screen.findByTestId('gltf-error');
    expect(screen.getByTestId('gltf-error-code')).toHaveTextContent('texture-budget-exceeded');
  });

  it('recovers from a rejected input without corrupting a later valid load', async () => {
    const badJson = { ...fixtureJson, extensionsRequired: ['VENDOR_MADE_UP'] };
    const { rerender } = render(
      <GltfPreview
        record={makeRecord()}
        source={{ kind: 'bytes', bytes: encodeGlb(badJson, fixtureBin) }}
        onClose={() => {}}
      />,
    );
    await screen.findByTestId('gltf-error');
    expect(screen.getByTestId('gltf-error-code')).toHaveTextContent('missing-required-extension');

    rerender(
      <GltfPreview record={makeRecord()} source={{ kind: 'bytes', bytes: fixtureBytes }} onClose={() => {}} />,
    );
    const readout = await screen.findByTestId('gltf-size-readout');
    expect(readout).toHaveTextContent('200.0 × 200.0 × 200.0 mm');
    expect(screen.queryByTestId('gltf-error')).not.toBeInTheDocument();
  });

  it('flags a record whose declared units disagree with glTF metres', async () => {
    render(
      <GltfPreview
        record={makeRecord({ source: { metres_per_unit: 0.001, up: 'Z', hand: 'right' } })}
        source={{ kind: 'bytes', bytes: fixtureBytes }}
        onClose={() => {}}
      />,
    );
    const readout = await screen.findByTestId('gltf-size-readout');
    // Size stays in glTF metres (converted to mm); the disagreement is surfaced,
    // never silently re-scaled.
    expect(readout).toHaveTextContent('200.0 × 200.0 × 200.0 mm');
    const diagnostics = screen.getAllByTestId('gltf-diagnostic');
    expect(diagnostics.some(d => d.textContent?.includes('0.001 m per unit'))).toBe(true);
    expect(diagnostics.some(d => d.textContent?.includes('Z-up'))).toBe(true);
  });

  it('cannot enable simulation: eligibility stays visual-only and unmodifiable', async () => {
    const record = makeRecord();
    Object.freeze(record.eligible);
    Object.freeze(record);
    render(
      <GltfPreview record={record} source={{ kind: 'bytes', bytes: fixtureBytes }} onClose={() => {}} />,
    );
    await screen.findByTestId('gltf-size-readout');

    // Contract state untouched by previewing.
    expect(record.eligible).toEqual({ preview: true, collision: false, dynamics: false, manufacture: false });
    expect(simulationEnabled(record.eligible)).toBe(false);
    // No control exists that could flip it.
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0);
    expect(screen.queryAllByRole('switch')).toHaveLength(0);
    expect(screen.queryByText(/enable simulation/i)).not.toBeInTheDocument();
    // And any accidental write would throw (frozen) — the test still passing
    // is the proof that nothing attempted it.
  });
});

// ---------------------------------------------------------------------------
// The hook, exercised in an isolated overlay with open/close cycles
// ---------------------------------------------------------------------------

interface OverlayHarnessProps {
  record: AssetRecord;
  source: GltfSource;
  onLoaded?: (report: GltfLoadReport) => void;
  onError?: (error: GltfPreviewError) => void;
}

/** Isolated overlay host — stands in for the product's future registration. */
function PreviewOverlayHarness({ record, source, onLoaded, onError }: OverlayHarnessProps) {
  const [open, setOpen] = useState(false);
  return (
    <div data-testid="overlay-root">
      <button type="button" onClick={() => setOpen(true)}>
        Open asset preview
      </button>
      {open && (
        <div role="dialog" aria-modal="true" aria-label="Asset preview overlay" className="fixed inset-0 z-50">
          <GltfPreview record={record} source={source} onClose={() => setOpen(false)} onLoaded={onLoaded} onError={onError} />
        </div>
      )}
    </div>
  );
}

describe('GltfPreview · overlay lifecycle and disposal', () => {
  it('repeated open/close cycles leave no growing geometry count', async () => {
    let liveGeometries = 0;
    const perCycle: number[] = [];
    const renderers: THREE.WebGLRenderer[] = [];
    const onLoaded = (report: GltfLoadReport) => {
      report.scene.traverse(obj => {
        const mesh = obj as THREE.Mesh;
        if (!mesh.isMesh) return;
        liveGeometries += 1;
        mesh.geometry.addEventListener('dispose', () => {
          liveGeometries -= 1;
        });
      });
      perCycle.push(report.resources.geometries);
      renderers.push(report.renderer);
    };

    const record = makeRecord();
    const source: GltfSource = { kind: 'bytes', bytes: fixtureBytes };
    render(<PreviewOverlayHarness record={record} source={source} onLoaded={onLoaded} />);

    const openButton = screen.getByRole('button', { name: 'Open asset preview' });

    for (let cycle = 0; cycle < 3; cycle += 1) {
      fireEvent.click(openButton);
      await screen.findByTestId('gltf-size-readout');
      // While open: one live geometry, registered with the real renderer.
      expect(liveGeometries).toBe(1);
      const infoDuringOpen = renderers[cycle].info.memory.geometries;
      expect(infoDuringOpen).toBeGreaterThanOrEqual(1);

      fireEvent.click(screen.getByRole('button', { name: 'Close preview' }));
      await waitFor(() => expect(screen.queryByTestId('gltf-preview')).not.toBeInTheDocument());
      // After close: zero live geometries, renderer info drained, canvas gone.
      expect(liveGeometries).toBe(0);
      expect(renderers[cycle].info.memory.geometries).toBe(0);
      expect(document.querySelector('[data-testid="gltf-canvas"]')).toBeNull();
    }

    // Every cycle loaded the same resources; nothing accumulated.
    expect(perCycle).toEqual([1, 1, 1]);
    expect(record.eligible).toEqual(defaultEligibility());
  });

  it('a denied asset stays rejected after a previous successful close', async () => {
    const record = makeRecord();
    const source: GltfSource = { kind: 'bytes', bytes: fixtureBytes };
    const { rerender } = render(<PreviewOverlayHarness record={record} source={source} />);
    fireEvent.click(screen.getByRole('button', { name: 'Open asset preview' }));
    await screen.findByTestId('gltf-size-readout');
    fireEvent.click(screen.getByRole('button', { name: 'Close preview' }));
    await waitFor(() => expect(screen.queryByTestId('gltf-preview')).not.toBeInTheDocument());

    rerender(
      <PreviewOverlayHarness
        record={makeRecord({ rights: { view: 'denied', redistribute: 'unknown' } })}
        source={source}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Open asset preview' }));
    await screen.findByTestId('gltf-error');
    expect(screen.getByTestId('gltf-error-code')).toHaveTextContent('rights-denied');
    // The prior session's panel state is gone; nothing leaked forward.
    expect(screen.queryByTestId('gltf-size-readout')).not.toBeInTheDocument();
  });
});
