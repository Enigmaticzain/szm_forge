# 3.003 — live dimensions and measured mass

**Status:** implemented and replayed by the author; **independent reviewer replay and acceptance are pending**. No acceptance record was edited and no PR was opened.

## Scope and revisions

- Owner: CAD inspector engineer. Inputs: `2.001` and `2.002`.
- Active Arena branch: `arena/3569a0eb-szm-forge`, branched from `142f8d83b02aeb0771fe35414c6c0992f0991a23`; it was not reset. The branch checkout is older than the issued product and is not descended from it. A commit on this branch transports the reserved source and handoff artifacts; it is not a commit on the issued candidate and does not establish integration or acceptance.
- Issued working product: `999b7a9db195b078de492828cf5419fbb72f895f` (combined Set 2 candidate, PR #49). The recorded approved product is `86967f4b900bfefca1635a841a4810d6dd13e23f`; `2.001` and `2.002` are **not independently accepted**. The dispatcher explicitly allowed manual dispatch with the supplied combined handoff and granted no approval.
- Control revision: `2bb0fecd9decb22cb71b92cb85730fd5831b569f`. The isolated product checkout was verified at the exact issued SHA. The product change is uncommitted; `candidate.patch` is the portable product diff, and the active checkout also contains the corresponding reserved source changes for this branch.
- Reserved product paths (the only paths in `candidate.patch`):
  - `new ui/src/components/BodyDesign/ComponentDesignView.tsx`
  - `new ui/src/components/BodyDesign/partEvidence.ts`
  - `new ui/src/components/BodyDesign/partEvidence.test.ts`
  - `new ui/src/components/BodyDesign/partEvidenceView.test.tsx`
- No shared source edits were needed. Vite's generic `/api` proxy reaches the existing Node `/api/cad/*` proxy, which strips `/api` and forwards to CAD `:8010`. The inspector therefore uses the same-origin `/api/cad/mass-properties` path; no browser-facing localhost URL is used.

## Reuse and engineering decisions

- Applied `szm-feature-reconstruction` and `explore-codebase`: traced `ModernApp → UnifiedGeometryWorkspace (MESH) → BodyDesignLayout → ComponentDesignView → selectedObject`; `ProjectContext.bodyParts` is the model authority, `materialId` already exists, and the existing `MaterialSelectionView` assigns that same field. The component's existing history and viewport unit conversion were preserved on the issued candidate.
- Baseline comparison: the issued component already rendered inspector dimensions and persisted material IDs through a separate materials view, but it had no `Part evidence` region, no local material picker, and did not call the mass-properties route on selection/edit. The added adapter and panel supply that missing path; the initial tests failed for the missing adapter/region before implementation. The service route already existed and was reused rather than duplicated.
- The new typed adapter is read-only. It exposes occurrence ID, input fingerprint, explicit revision when supplied (otherwise fingerprint), method, density source, status, raw and display units, values, and confidence. It does not persist a cache or derived mass; only the user's material ID and explicit unit tag are model edits. The current candidate already persists `lengthUnit` and `materialId`.
- It builds only unambiguous box/solid-plate and circular-cylinder specs from explicit `mm`/`m`; a custom mesh/CSG result, bent part, sheet/zero-thickness part, or unknown unit is not converted from its bounding box. The service's own `volume_mm3` and `mass_kg` are used, never bounding-box dimensions as volume. The adapter checks response identity when echoed, method/representation, units, density, and the mass/volume/density relation; it does not calculate a fallback mass.
- Material picker combines the project catalogue (project IDs take precedence) and bundled `data/knowledge/materials.json`. The 7800 kg/m³ fixture can be selected as `MAT-SS-17-4PH` (17-4 PH Stainless), source `Machine Creation KB Part 1`. The existing project default `m1` is 7870 kg/m³ and is not silently substituted.
- The inspector immediately hides previous values on selection/edit; a latest-token and fingerprint guard drops old replies even when `fetch` ignores abort. Missing density, invalid/unknown units, unsupported/sheet geometry, service offline/HTTP failure and invalid service data show explicit states, never a guessed mass.
- Pinned references inspected, no external source code copied and no product dependency added:
  - [OCCT `BRepGProp::VolumeProperties`](https://github.com/Open-Cascade-SAS/OCCT/blob/4dbfdcc448c0b3e565488afcd626c84483172db9/src/ModelingAlgorithms/TKTopAlgo/BRepGProp/BRepGProp.cxx#L532): blob `73881184d9381b61332f78f3dcf83ec9a29543fc`; [LGPL-2.1 terms](https://github.com/Open-Cascade-SAS/OCCT/blob/4dbfdcc448c0b3e565488afcd626c84483172db9/LICENSE_LGPL_21.txt), blob `732811e4f1faf71870b7350f211b26e00d7bfbe9`.
  - [trimesh `mass_properties`](https://github.com/mikedh/trimesh/blob/b185452cfbb1059bb17349df0f5f41c30d44d582/trimesh/triangles.py#L217): blob `bd464b964b8357ab411aa8a4bcf8f508d0b36037`; [MIT terms](https://github.com/mikedh/trimesh/blob/b185452cfbb1059bb17349df0f5f41c30d44d582/LICENSE.md), blob `d0571124dc68ee63553001f17f043d19250159cc`.
  - [Pint `UnitRegistry`](https://github.com/hgrecco/pint/blob/bbbb2451b8ffc5d65f6a1ae90f5e2b7ca7aa2703/pint/registry.py#L509): blob `4ec3e43b7e72de293f560afb6c88be0fe574fa03`; [BSD-style terms](https://github.com/hgrecco/pint/blob/bbbb2451b8ffc5d65f6a1ae90f5e2b7ca7aa2703/LICENSE), blob `49aec52e352cb22ac004957001830297944c6a0f`. No Pint dependency is used; conversions are explicit `mm`/`m` only.

## Independent numerical comparison and observed browser values

At 7800 kg/m³, `10 × 10 × 10 = 1000 mm³ = 0.000001 m³`; mass is `0.0078 kg = 7.8 g`. Doubling X gives `20 × 10 × 10 = 2000 mm³ = 0.000002 m³`; mass is `0.0156 kg = 15.6 g`.

| Step | Displayed | Raw CAD response | Input fingerprint (captured browser run) |
|---|---:|---|---|
| 10 × 10 × 10 mm | `1000 mm³`, `7.8 g` | `volume_mm3: 1000`, `mass_kg: 0.0078`, `density_kg_m3: 7800`, `units.volume: mm^3`, `units.mass: kg` | `855e55a78726e6c9` |
| 20 × 10 × 10 mm | `2000 mm³`, `15.6 g` | `volume_mm3: 2000`, `mass_kg: 0.0156`, same density and raw units | `294d6a3ab128c385` |
| Reload, select same occurrence | `2000 mm³`, `15.6 g` | Same raw volume/mass; saved `materialId: MAT-SS-17-4PH` and `lengthUnit: mm` restored | `294d6a3ab128c385` |

The live service reported `triangulated_solid` / `mesh_integration` / `exact: false`. The exact `OpenCascade_GProp` response is covered by reserved adapter and inspector tests but could not be run live: the sandbox lacks `libGL.so.1`; installing `cadquery==2.8.0` and `cadquery-ocp==7.9.3.1.1` still produced `ImportError: libGL.so.1: cannot open shared object file`. The same limitation was recorded for the earlier 2.002 review. The live mesh path was exercised directly, through Node, through Vite, and through the normal browser entry. No exact-kernel qualification is claimed.

## Reproduce

1. Fetch and verify the issued candidate in an isolated checkout; apply the patch from this handoff:
   ```sh
   git fetch origin refs/pull/49/head
   git worktree add --detach /tmp/szm-3.003-review 999b7a9db195b078de492828cf5419fbb72f895f
   git -C /tmp/szm-3.003-review apply --check /absolute/path/to/handoff/3.003/candidate.patch
   git -C /tmp/szm-3.003-review apply /absolute/path/to/handoff/3.003/candidate.patch
   ```
2. Install and test in that checkout:
   ```sh
   cd /tmp/szm-3.003-review/'new ui'
   PUPPETEER_SKIP_DOWNLOAD=true npm ci --no-audit --no-fund
   npx tsc --noEmit --pretty false
   npm test -- --run src/components/BodyDesign/partEvidence.test.ts src/components/BodyDesign/partEvidenceView.test.tsx
   npm test
   npx vite build --outDir /tmp/szm-3.003-build --emptyOutDir
   ```
3. For the live normal-entry replay, start the CAD service and the existing Node proxy in separate terminals, then Vite:
   ```sh
   # Python 3.12 is the qualified runtime; this sandbox used 3.11 for the mesh replay.
   python3 -m venv /tmp/szm-3.003-cad
   /tmp/szm-3.003-cad/bin/pip install -r /tmp/szm-3.003-review/cad_service/requirements-mesh.txt
   cd /tmp/szm-3.003-review
   PYTHONPATH=. /tmp/szm-3.003-cad/bin/uvicorn cad_service.main:app --host 0.0.0.0 --port 8010
   # second terminal
   cd /tmp/szm-3.003-review/webui/backend && npm ci && HOST=0.0.0.0 PORT=8000 node server.js
   # third terminal
   cd /tmp/szm-3.003-review/'new ui' && npm run dev -- --host 0.0.0.0
   ```
4. Open `http://127.0.0.1:3000` in a clean profile. Choose **Design review → MESH → Block**; set width/height/depth to `10` and click **SPAWN**. Click **Box 1** in Scene Objects; in **Part evidence**, select **17-4 PH Stainless**. Expect `1000 mm³`, `7.8 g`, density `7800 kg/m³`, source `Machine Creation KB Part 1`. Edit **WIDTH (X)** to `20`; expect `2000 mm³` and `15.6 g`. The mass tooltip shows raw API kilograms.
5. Optional automated browser replay: `cd /tmp/szm-3.003-review/'new ui' && npx playwright install chromium`, then `SZM_PLAYWRIGHT_ROOT=/tmp/szm-3.003-review/'new ui' node /absolute/path/to/handoff/3.003/browser-replay.cjs`. The script resolves the UI's locked Playwright from this handoff location when run from the active repository, or can be copied into a `handoff/3.003` folder in the review checkout. `SZM_REPLAY_URL` overrides the UI URL; `SZM_CHROMIUM_EXECUTABLE` optionally selects an existing Chromium. The script additionally waits for local autosave and reloads to verify the material, dimensions and remeasured mass survive reopening.

## Verification and failures

- Candidate focused tests: **14/14 passed**; candidate focused plus existing viewport unit suites: **23/23 passed**; candidate full UI suite: **320/320 passed** (44 files); candidate TypeScript: exit 0; candidate Vite build to `/tmp`: exit 0. The full suite emitted non-failing jsdom canvas warnings and existing React/Three warnings.
- Active branch focused tests: **14/14 passed**; active TypeScript: exit 0; active full suite: **154/154 passed**; active Vite build: exit 0 (generated tracked dist restored to its original bytes).
- Live browser replay: exit 0; Chromium `143.0.7499.0`; no page errors. The live mesh route returned `200` directly, through Node and through Vite, and the browser captured the values above. The script also waited for autosave, reloaded, selected the restored occurrence and observed the same 2000 mm³, 0.0156 kg and fingerprint. `browser-result.json` contains the latest run.
- Patch integrity: `git apply --reverse --check` on the modified issued checkout passed; forward application to a minimal clean archive of the exact candidate passed and all four resulting files matched byte-for-byte. Patch SHA-256: `08aa8a8261b57498001090fb69f5fd51e9f994901668a5ca094edabcb769b187`.
- `repo_guard.py --scope-only` was run against the exact candidate as base and head and returned 0 with **0 committed changes** (the product work is uncommitted); that is not a substitute for a committed-diff guard. `git diff --check` passed and the patch's four paths were checked explicitly. The handoff files are not in the product patch. The script's optional Git metadata template is saved in `git-metadata.txt`; its two `node_modules` entries are temporary symlinks excluded from the patch.
- An extra full temporary checkout failed because the sandbox disk filled while checking out vendored `codes/`; Git removed the failed checkout. The minimal clean-candidate archive replay succeeded instead. Standard Puppeteer Chrome download failed TLS; the browser replay used Chromium from the npm registry (`@sparticuz/chromium@143.0.4`) with its bundled NSS libraries, outside the repository. No dependency was added to Forge.
- Independent reviewer replay remains required. No CI, PR, merge, release or Set 2 acceptance is claimed.
