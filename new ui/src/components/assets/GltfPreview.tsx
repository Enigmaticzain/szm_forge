/**
 * GltfPreview — attributed glTF preview panel (SZM Forge 10.019).
 *
 * A mountable overlay panel that renders an owned or permission-checked glTF
 * asset with the real Three.js renderer, and shows:
 *  - the physical size of the loaded scene in millimetres (world bounds,
 *    metres normalized once at the scene boundary per the asset contract),
 *  - a source link from the record's attribution,
 *  - an unsupported-extension badge (required-but-unsupported extensions are
 *    rejected outright — nothing is invented to make them load),
 *  - the record's eligibility, defaulting to visual-only: this preview can
 *    never flip `collision` / `dynamics` / `manufacture` on.
 *
 * Disposal is guaranteed on close and on unmount: geometries, materials,
 * textures and the WebGL context are released, so repeated open/close cycles
 * leave no growing geometry count.
 *
 * Remote fetch policy: only same-origin (relative) URLs or origins the
 * caller explicitly approves; embedded assets travel as bytes. Texture
 * payloads are budgeted before load.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { TriangleAlert, X } from 'lucide-react';
import { ViewportGuard, detectWebGLSupport } from '../viewport/ViewportGuard';
import {
  AssetRecord,
  DEFAULT_MAX_TEXTURE_BYTES,
  GltfExtensionAnalysis,
  GltfPreviewError,
  assertApprovedSourceUrl,
  assertViewAllowed,
  countSceneResources,
  disposeObject3D,
  formatSizeMm,
  gateGltfBytes,
  isVisualOnly,
  measureBounds,
  type BoundsMeters,
  type SceneResourceCounts,
} from './gltfMetrics';

export type GltfSource =
  | { kind: 'bytes'; bytes: ArrayBuffer }
  | { kind: 'url'; url: string; approvedOrigins?: readonly string[] };

export interface GltfLoadReport {
  record: AssetRecord;
  /** World bounds in metres (glTF unit). */
  sizeM: { x: number; y: number; z: number };
  /** Display label, e.g. "200.0 × 200.0 × 200.0 mm". */
  sizeLabel: string;
  bounds: BoundsMeters;
  resources: SceneResourceCounts;
  extensions: GltfExtensionAnalysis;
  /** Pre-decode texture payload admitted by the budget, in bytes. */
  imageBytes: number;
  diagnostics: string[];
  /** Loaded scene graph — the caller may inspect it, never mutate eligibility. */
  scene: THREE.Object3D;
  /** The real renderer instance backing this preview. */
  renderer: THREE.WebGLRenderer;
}

export interface UseGltfPreviewOptions {
  record: AssetRecord;
  source: GltfSource;
  maxTextureBytes?: number;
  onLoaded?: (report: GltfLoadReport) => void;
  onError?: (error: GltfPreviewError) => void;
}

export type GltfPreviewStatus = 'loading' | 'ready' | 'error';

export interface UseGltfPreviewResult {
  status: GltfPreviewStatus;
  error: GltfPreviewError | null;
  report: GltfLoadReport | null;
  canvasRef: React.RefObject<HTMLCanvasElement | null>;
  /** Release renderer + scene resources now (also runs automatically on unmount). */
  dispose: () => void;
}

function normalizeError(e: unknown): GltfPreviewError {
  if (e instanceof GltfPreviewError) return e;
  if (e instanceof Error) return new GltfPreviewError('load-failed', e.message);
  if (e && typeof e === 'object' && 'message' in e && typeof (e as { message: unknown }).message === 'string') {
    return new GltfPreviewError('load-failed', (e as { message: string }).message);
  }
  return new GltfPreviewError('load-failed', String(e));
}

/**
 * Owns the load → measure → render → dispose lifecycle for one preview.
 * The panel component is a thin UI over this hook; tests exercise the hook
 * directly inside an isolated overlay.
 */
export function useGltfPreview(options: UseGltfPreviewOptions): UseGltfPreviewResult {
  const { record, source, maxTextureBytes = DEFAULT_MAX_TEXTURE_BYTES } = options;
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const runtimeRef = useRef<{ renderer: THREE.WebGLRenderer; viewScene: THREE.Scene } | null>(null);
  const onLoadedRef = useRef(options.onLoaded);
  const onErrorRef = useRef(options.onError);
  onLoadedRef.current = options.onLoaded;
  onErrorRef.current = options.onError;

  const [status, setStatus] = useState<GltfPreviewStatus>('loading');
  const [error, setError] = useState<GltfPreviewError | null>(null);
  const [report, setReport] = useState<GltfLoadReport | null>(null);

  const dispose = useCallback(() => {
    const runtime = runtimeRef.current;
    if (!runtime) return;
    runtimeRef.current = null;
    disposeObject3D(runtime.viewScene);
    // Release the context first (real browsers drop it here), then the renderer.
    runtime.renderer.forceContextLoss();
    runtime.renderer.dispose();
  }, []);

  useEffect(() => {
    let cancelled = false;
    let renderer: THREE.WebGLRenderer | null = null;
    let viewScene: THREE.Scene | null = null;

    const abandon = () => {
      if (viewScene) disposeObject3D(viewScene);
      if (renderer) {
        renderer.forceContextLoss();
        renderer.dispose();
      }
    };

    setStatus('loading');
    setError(null);
    setReport(null);

    (async () => {
      try {
        // 1. Permission and eligibility gates — no bytes leave the panel otherwise.
        assertViewAllowed(record);
        if (record.eligible.preview === false) {
          throw new GltfPreviewError('preview-not-eligible', `preview is not eligible for ${record.provider}/${record.package_id}`);
        }

        // 2. Obtain bytes: caller-provided, or an approved same-origin fetch.
        let bytes: ArrayBuffer;
        if (source.kind === 'bytes') {
          bytes = source.bytes;
        } else {
          assertApprovedSourceUrl(source.url, source.approvedOrigins);
          const response = await fetch(source.url);
          if (!response.ok) {
            throw new GltfPreviewError('load-failed', `source fetch failed with HTTP ${response.status}`);
          }
          bytes = await response.arrayBuffer();
        }
        if (cancelled) return;

        // 3. Byte-level gate: container, required extensions, fetch policy,
        //    texture budget. Refusals happen before any geometry work.
        const gate = gateGltfBytes(bytes, maxTextureBytes);

        // 4. Honest diagnostics when the record disagrees with glTF's units.
        const diagnostics = [...(record.diagnostics ?? [])];
        if (record.source.metres_per_unit !== 1) {
          diagnostics.push(
            `record declares ${record.source.metres_per_unit} m per unit; glTF is authored in metres — size shown in glTF metres`,
          );
        }
        if (record.source.up !== 'Y') {
          diagnostics.push(`record declares ${record.source.up}-up; glTF is Y-up — orientation shown as authored by glTF`);
        }

        // 5. Real renderer, behind an honest WebGL preflight.
        const support = detectWebGLSupport();
        if (!support.supported) {
          throw new GltfPreviewError('renderer-unavailable', support.reason ?? 'WebGL unavailable');
        }
        const canvas = canvasRef.current;
        if (!canvas) {
          throw new GltfPreviewError('renderer-unavailable', 'preview canvas is not mounted');
        }
        renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
        const width = canvas.parentElement?.clientWidth || 320;
        const height = canvas.parentElement?.clientHeight || 180;
        renderer.setPixelRatio(Math.min(typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1, 2));
        renderer.setSize(width, height, false);

        // 6. Parse with the real loader (bytes only — no resource path fetches).
        const gltf = await new Promise<{ scene: THREE.Group }>((resolve, reject) => {
          new GLTFLoader().parse(bytes, '', resolve, reject);
        });
        if (cancelled) {
          abandon();
          return;
        }

        const loaded = gltf.scene;
        const bounds = measureBounds(loaded);
        if (bounds.empty) {
          abandon();
          throw new GltfPreviewError('load-failed', 'loaded scene contains no measurable geometry');
        }

        // 7. Frame the camera on the measured world bounds (static preview).
        viewScene = new THREE.Scene();
        viewScene.add(loaded);
        const ambient = new THREE.HemisphereLight(0xffffff, 0x3a3a4a, 1.4);
        const key = new THREE.DirectionalLight(0xffffff, 2.0);
        key.position.set(1, 2, 1.5);
        viewScene.add(ambient, key);

        const camera = new THREE.PerspectiveCamera(35, width / height, 0.01, 1000);
        const maxDim = Math.max(bounds.size.x, bounds.size.y, bounds.size.z, 1e-6);
        const distance = (maxDim / 2) / Math.tan((camera.fov * Math.PI) / 360) * 1.6;
        camera.position.set(
          bounds.center.x + distance * 0.6,
          bounds.center.y + distance * 0.5,
          bounds.center.z + distance * 0.6,
        );
        camera.lookAt(bounds.center);
        camera.near = Math.max(distance / 200, 1e-4);
        camera.far = distance * 200;
        camera.updateProjectionMatrix();

        renderer.render(viewScene, camera);

        const resources = countSceneResources(loaded);
        const nextReport: GltfLoadReport = {
          record,
          sizeM: { x: bounds.size.x, y: bounds.size.y, z: bounds.size.z },
          sizeLabel: formatSizeMm(bounds.size),
          bounds,
          resources,
          extensions: gate.extensions,
          imageBytes: gate.imageBytes,
          diagnostics,
          scene: loaded,
          renderer,
        };
        runtimeRef.current = { renderer, viewScene };
        renderer = null;
        viewScene = null;
        if (cancelled) {
          dispose();
          return;
        }
        setReport(nextReport);
        setStatus('ready');
        onLoadedRef.current?.(nextReport);
      } catch (e) {
        abandon();
        if (cancelled) return;
        const err = normalizeError(e);
        setError(err);
        setStatus('error');
        onErrorRef.current?.(err);
      }
    })();

    return () => {
      cancelled = true;
      dispose();
    };
    // onLoaded/onError intentionally excluded: they are refreshed via refs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [record, source, maxTextureBytes, dispose]);

  return { status, error, report, canvasRef, dispose };
}

export interface GltfPreviewProps {
  record: AssetRecord;
  source: GltfSource;
  onClose: () => void;
  onLoaded?: (report: GltfLoadReport) => void;
  onError?: (error: GltfPreviewError) => void;
  maxTextureBytes?: number;
  className?: string;
}

function EligibilityBadge({ record }: { record: AssetRecord }) {
  if (isVisualOnly(record.eligible)) {
    return (
      <span
        data-testid="gltf-visual-only-badge"
        className="px-1.5 py-0.5 rounded border border-forge-yellow/60 text-[10px] font-mono text-forge-yellow"
        title="This preview cannot enable collision, dynamics or manufacture"
      >
        Visual only
      </span>
    );
  }
  const flags = (['collision', 'dynamics', 'manufacture'] as const)
    .map(key => `${key} ${record.eligible[key] ? 'on' : 'off'}`)
    .join(' · ');
  return (
    <span
      data-testid="gltf-eligibility"
      className="px-1.5 py-0.5 rounded border border-forge-border text-[10px] font-mono text-forge-text-muted"
    >
      {flags}
    </span>
  );
}

function ExtensionBadges({ extensions }: { extensions: GltfExtensionAnalysis }) {
  if (extensions.unsupportedUsed.length === 0) return null;
  return (
    <span
      data-testid="gltf-extension-badge"
      className="px-1.5 py-0.5 rounded border border-orange-400/70 text-[10px] font-mono text-orange-300"
      title="Used by the asset but not supported by this preview — rendering may differ"
    >
      Unsupported extension: {extensions.unsupportedUsed.join(', ')}
    </span>
  );
}

/**
 * Mountable preview panel. Wrap hosts in an overlay; closing calls `onClose`
 * and the panel releases every resource it created.
 */
export const GltfPreview: React.FC<GltfPreviewProps> = ({
  record,
  source,
  onClose,
  onLoaded,
  onError,
  maxTextureBytes,
  className,
}) => {
  const { status, error, report, canvasRef, dispose } = useGltfPreview({
    record,
    source,
    maxTextureBytes,
    onLoaded,
    onError,
  });

  const handleClose = useCallback(() => {
    dispose();
    onClose();
  }, [dispose, onClose]);

  return (
    <ViewportGuard featureName="Asset preview" hint="The source link and metadata below stay available.">
      <div
        data-testid="gltf-preview"
        role="region"
        aria-label="Asset preview"
        className={`flex flex-col w-full h-full min-h-0 bg-forge-black/80 border border-forge-border rounded overflow-hidden text-forge-text ${className ?? ''}`}
      >
        <div className="flex items-center justify-between gap-2 px-3 py-2 border-b border-forge-border">
          <div className="min-w-0">
            <div className="text-xs font-semibold truncate" data-testid="gltf-identity">
              {record.provider}/{record.package_id} @ {record.revision}
            </div>
            <a
              data-testid="gltf-source-link"
              href={record.attribution.href}
              target="_blank"
              rel="noreferrer noopener"
              className="text-[10px] font-mono text-forge-accent hover:underline truncate block"
            >
              {record.attribution.label}
            </a>
          </div>
          <button
            type="button"
            aria-label="Close preview"
            onClick={handleClose}
            className="shrink-0 p-1 rounded border border-forge-border text-forge-text-muted hover:text-forge-text"
          >
            <X size={12} />
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 px-3 py-1.5 border-b border-forge-border">
          <EligibilityBadge record={record} />
          {report && <ExtensionBadges extensions={report.extensions} />}
          {report?.diagnostics.map(note => (
            <span
              key={note}
              data-testid="gltf-diagnostic"
              className="px-1.5 py-0.5 rounded border border-forge-border text-[10px] font-mono text-forge-text-dim"
            >
              {note}
            </span>
          ))}
        </div>

        <div className="flex-1 min-h-0 flex flex-col">
          {status === 'error' && error && (
            <div role="alert" data-testid="gltf-error" className="m-3 p-3 rounded border border-red-500/50 bg-red-950/30">
              <div className="flex items-center gap-2 text-xs font-semibold text-red-300">
                <TriangleAlert size={14} />
                <span data-testid="gltf-error-code">{error.code}</span>
              </div>
              <p className="mt-1 text-[11px] text-forge-text-muted break-words">{error.message}</p>
              <p className="mt-2 text-[10px] text-forge-text-dim">
                Nothing was rendered and no simulation state was changed.
              </p>
            </div>
          )}

          {status === 'ready' && report && (
            <div data-testid="gltf-size-readout" className="px-3 py-2 border-b border-forge-border">
              <div className="text-sm font-mono text-forge-text">{report.sizeLabel}</div>
              <div className="text-[10px] font-mono text-forge-text-dim mt-0.5">
                world bounds · glTF Y-up · metres authored · {report.resources.meshes} mesh
                {report.resources.meshes === 1 ? '' : 'es'} · {report.resources.geometries} geometry
              </div>
            </div>
          )}

          {/* The canvas stays mounted for the whole panel lifetime so the
              renderer can bind during load and release on close. */}
          <div className="flex-1 min-h-0 relative bg-black/40">
            <canvas ref={canvasRef} data-testid="gltf-canvas" className="block w-full h-full" />
            {status === 'loading' && (
              <div
                data-testid="gltf-loading"
                className="absolute inset-0 flex items-center justify-center text-[11px] font-mono text-forge-text-muted"
              >
                Loading preview…
              </div>
            )}
          </div>
        </div>
      </div>
    </ViewportGuard>
  );
};

export default GltfPreview;
