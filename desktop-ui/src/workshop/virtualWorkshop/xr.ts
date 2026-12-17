/**
 * WebXR capability detection and session management for the virtual workshop.
 *
 * The workspace is usable without XR (desktop orbit controls), but when the
 * browser exposes the WebXR Device API the engineer can step *inside* the
 * workshop in VR, or place the workshop into the room in AR.
 *
 * A "Simulated HMD" mode is provided so a session can be rehearsed, recorded
 * and reviewed on hardware that has no headset at all.
 */
import type * as THREE from 'three';
import type { XRSupport } from './types';

const hasWebXR = (): boolean =>
  typeof navigator !== 'undefined' && 'xr' in navigator && Boolean(navigator.xr);

/** Probe the device for immersive-vr / immersive-ar support. */
export async function detectXRSupport(): Promise<XRSupport> {
  if (!hasWebXR()) {
    return {
      webxr: false,
      vr: false,
      ar: false,
      reason: 'WebXR Device API not exposed by this browser',
    };
  }
  try {
    const [vr, ar] = await Promise.all([
      navigator.xr!.isSessionSupported('immersive-vr').catch(() => false),
      navigator.xr!.isSessionSupported('immersive-ar').catch(() => false),
    ]);
    if (!vr && !ar) {
      return { webxr: true, vr: false, ar: false, reason: 'No immersive-vr/immersive-ar session available' };
    }
    return { webxr: true, vr, ar };
  } catch (error) {
    return {
      webxr: true,
      vr: false,
      ar: false,
      reason: error instanceof Error ? error.message : 'XR capability probe failed',
    };
  }
}

export type XRSessionMode = 'vr' | 'ar';

export interface XRSessionCallbacks {
  onSessionStart?: (session: XRSession) => void;
  onSessionEnd?: () => void;
  onError?: (message: string) => void;
}

/** Wraps `renderer.xr` with a small, typed lifecycle. */
export class XRSessionManager {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly callbacks: XRSessionCallbacks;
  private mode: XRSessionMode = 'vr';
  private session: XRSession | null = null;

  constructor(renderer: THREE.WebGLRenderer, callbacks: XRSessionCallbacks = {}) {
    this.renderer = renderer;
    this.callbacks = callbacks;
    renderer.xr.enabled = true;
    renderer.xr.addEventListener('sessionstart', this.handleStart);
    renderer.xr.addEventListener('sessionend', this.handleEnd);
  }

  get isPresenting(): boolean {
    return this.renderer.xr.isPresenting;
  }

  get activeMode(): XRSessionMode {
    return this.mode;
  }

  get currentSession(): XRSession | null {
    return this.session;
  }

  /** Request and attach an immersive session. Returns true when presenting. */
  async start(mode: XRSessionMode): Promise<boolean> {
    if (!hasWebXR()) {
      this.callbacks.onError?.('WebXR is not available in this browser');
      return false;
    }
    if (this.renderer.xr.isPresenting) {
      return true;
    }
    this.mode = mode;
    try {
      const session = await navigator.xr!.requestSession(
        mode === 'vr' ? 'immersive-vr' : 'immersive-ar',
        {
          requiredFeatures: [],
          optionalFeatures: ['local-floor', 'bounded-floor', 'hand-tracking', 'plane-detection'],
        },
      );
      this.session = session;
      this.renderer.xr.setReferenceSpaceType('local-floor');
      await this.renderer.xr.setSession(session);
      return true;
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Failed to start XR session';
      this.callbacks.onError?.(message);
      this.session = null;
      return false;
    }
  }

  async end(): Promise<void> {
    const session = this.session ?? this.renderer.xr.getSession();
    if (session) {
      try {
        await session.end();
      } catch {
        /* the runtime may already have ended it */
      }
    }
    this.session = null;
  }

  dispose(): void {
    this.renderer.xr.removeEventListener('sessionstart', this.handleStart);
    this.renderer.xr.removeEventListener('sessionend', this.handleEnd);
  }

  private handleStart = (): void => {
    this.callbacks.onSessionStart?.(this.renderer.xr.getSession() as XRSession);
  };

  private handleEnd = (): void => {
    this.session = null;
    this.callbacks.onSessionEnd?.();
  };
}

/** Human-readable guidance for a device that cannot go immersive. */
export function xrFallbackAdvice(support: XRSupport): string {
  if (support.vr || support.ar) {
    return 'Immersive hardware detected — use ENTER VR / ENTER AR inside the viewport.';
  }
  if (support.webxr) {
    return 'WebXR is present but no immersive session is available. Use Simulated HMD to rehearse the session.';
  }
  return 'No WebXR device detected. The workshop runs in desktop mode; Simulated HMD rehearses the flow.';
}

/** Build the session-init object used by VRButton-style helpers. */
export function buildSessionInit(mode: XRSessionMode): XRSessionInit {
  return {
    requiredFeatures: [],
    optionalFeatures:
      mode === 'vr'
        ? ['local-floor', 'bounded-floor', 'hand-tracking']
        : ['hit-test', 'dom-overlay', 'plane-detection'],
  };
}
