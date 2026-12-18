# 10.008 — Keep thread section and mass inspection in one editor

**Implementation status: feature repaired on the issued base; combined Set 9 acceptance remains blocked.**

- Issued base: `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5`.
- Current branch: `arena/50f9987c-szm-forge`.
- This is not an owner-reviewed combined Set 9 SHA. The owner handoff prerequisite is still missing from `main`; PR #87 is an open 9.001 return, not the combined handoff. The related coordination report is [issue #91](https://github.com/Enigmaticzain/szm_forge/issues/91), still open. I have not claimed that this release blocker is solved or closed it.

## Source investigation and integration choice

The initial local check stopped too early: it reported that commit `2b1027880` could not be found because only the issued branch was fetched. I fetched and inspected the referenced PR #78 head (`2b10278801da44fa25bae7972c7514f70123df57`) directly, then compared its scoped changes against the issued tree. PR #78 is still open and has no independent review; its report is an implementation/reference point, not approval or a replacement for the Set 9 handoff.

Ported the relevant 6.003 behavior into the current tree rather than using a standalone mock:

- **Service source:** `cad_service/standard_parts.py`, existing `thread_solid` / `_thread_profile` / `_helical_sweep` and standard-part builders. Added `thread_axial_section` and measured section extraction, nominal-versus-measured metadata, signed phase for the supported angles, deterministic fingerprint, and a mesh-plane cross-check. The existing `POST /cad/standard-part` route returns the new `computed.thread_section` via builder metadata; no `main.py` registration is needed. Hex bolt and SHCS include their actual section geometry/coverage; `thread="none"` omits it.
- **UI call site:** `new ui/src/components/BodyDesign/ComponentDesignView.tsx` adds a `FASTENER INSPECT` / `THREAD SECTION` sidebar trigger and dismissible inspector overlay. It retains the existing `parts` / `setParts` contract and does not alter mass, material, units or undo history.
- **UI component:** `new ui/src/components/BodyDesign/ThreadSection.tsx` requests `/api/cad/standard-part`, draws only backend-provided axial section samples, displays nominal and measured data separately, renders at 1:1 scale, shows signed crest displacement at two angles, cancels stale requests and clears the SVG on invalid, unavailable or rejected inputs. It labels the representation simplified and makes no tolerance, fit or load-rating claim.
- **Failure correction:** `thread_diameter_pitch` rejects invalid, non-finite, zero/negative and unsupported metric pitches (`M8x0`, `M8x1.001`, `M8xNaN`, etc.) with 422. The same helper `_helix_phase_sign` now drives the actual sweep and section projection; the former left-hand convention advanced in the wrong axial direction and could produce incorrect geometry. The section and mesh tests exercise that control.

The integration includes the 6.003 call-site hunks adapted to this editor; it is not the old isolated inspector from my first attempt. The old simplistic component/tests were replaced. Exact comparison source: [PR #78](https://github.com/Enigmaticzain/szm_forge/pull/78) and its [`6.003` handoff](https://github.com/Enigmaticzain/szm_forge/blob/2b10278801da44fa25bae7972c7514f70123df57/docs/reports/6.003/handoff.md). No external code was copied. `cq_warehouse.IsoThread` (pinned revision `a57bb7a24762d367d66369f280a24c38a64e73dd`, Apache-2.0 per `docs/engineering/REUSE.md`) is used as a documented comparison only; its CADQuery/OCCT API was not imported. No third-party dependency or license obligation was added.

## Evidence

Commands run on this branch:

```sh
.venv/bin/python -B -m pytest -q tests/test_thread_section.py tests/test_cad_service_contract.py tests/test_server.py
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/components/BodyDesign/ComponentDesignView.units.test.tsx src/components/BodyDesign/ThreadSection.test.tsx)
(cd "new ui" && npx tsc --noEmit)
```

Results: **31 Python tests passed** (20 section + 11 surrounding service/server tests), **8 UI tests passed**, TypeScript check passed, no skips. UI dependencies were restored with `npm ci --ignore-scripts --no-audit --no-fund`; the Python venv included the mesh runtime (`manifold3d`, `mapbox-earcut`) and `httpx2` required by the installed FastAPI/Starlette TestClient. No dependencies were added to repository manifests.

The independent expected values are exercised by generated geometry/service tests and UI evidence controls:

| Input / comparison | Expected and verified |
|---|---|
| M8 × 1.25, RH | 1.25 mm crest spacing; major 8.0000 mm; minor 6.4665 mm |
| RH 0° → 90° | +0.3125 mm signed axial crest shift |
| LH 0° → 90° | −0.3125 mm signed axial crest shift |
| M8 × 1, RH | 1.0000 mm pitch; +0.2500 mm quarter-turn shift |
| M8 × 0 / unsupported pitch | 422; previous section graphic clears |

The same generated mesh is checked against the sampled section, and the UI test confirms opening/closing the inspector does not call `setParts`. The tests use the actual in-process FastAPI standard-part route for backend proof. A separately launched local-service/browser session and persistence across process restart were not run.

## Remaining steps / handoff status

1. The code and report are ready for an integrator to compare against the owner’s combined Set 9 SHA. Do not treat open PR #78 or #87 as approval or the required combined base.
2. On receipt of that SHA, replay this diff against the combined tree, resolve any overlap with 3.003 and the current right-hand evidence slot, and run the same commands plus the real local-service/browser action and mass/material/undo checks.
3. Have a different reviewer repeat the combined-SHA evidence. No self-approval is claimed.

The prerequisite remains visible in [issue #91](https://github.com/Enigmaticzain/szm_forge/issues/91); this report distinguishes the now-tested 10.008 implementation from the still-unresolved release coordination blocker.
