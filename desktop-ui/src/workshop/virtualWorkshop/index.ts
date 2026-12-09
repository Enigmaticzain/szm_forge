/**
 * Virtual Workshop foundation — public API.
 *
 * The module is offline-first: everything runs in the browser, and an optional
 * FastAPI backend (`/api/workshop/*`) can mirror the catalogue, persist sessions
 * and evaluate test runs when `VITE_ENABLE_BACKEND=true`.
 */
export * from './types';
export * from './catalog';
export * from './profiles';
export * from './telemetry';
export * from './session';
export * from './customMachines';
export * from './xr';
