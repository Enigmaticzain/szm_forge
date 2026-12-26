# 13.002 · Material provenance and closed-solid mass

## Scope and route

- Issued product `0ce7052bbedc9631c40f22b3e83373360ef70af0`; Arena base `7eba4da4d17e317cf725381fb25022b128dc5ca4`. The only delta between them was `docs/reports/12B.001/return.json`. Prerequisite 12.001 document revision and 12.002 profile work were present. The scoped adapter and dashboard Part Register are product changes. The **Workshop recipe/occurrence/inspector wiring is a proposed patch**, not active on the worker branch.
- `webui/src/App.tsx` opens `MaterialsWorkbench`; `/api/matdb/materials` is the separate comparison/mixing library and its IDs are not recipe IDs. The Part Register reads the existing 48 recipe IDs. In Workshop, `ComponentDesignView` uses `buildPartEvidenceInput` and the resolver to call `/api/cad/mass-properties`; `ProjectContext` and the existing project codec own persisted part definitions and occurrences. The patch reuses the request, geometry checks, stale-reply filtering, and codec. It does not use the disconnected mixer, the AI material prediction, or the assembly AABB/steel-default fallback to qualify a part.
- The patch adds a definition selection and a separate occurrence replacement (absence inherits, explicit null clears). The existing recipe picker still sets the recipe ID; the occurrence form changes only one occurrence. The inspector distinguishes measured supplier mass read from the project input, calculated mass, and unavailable calculated mass. Calculated mass is not persisted. A change to density/range/temperature invalidates the evidence fingerprint but not the geometry spec or the sibling selection. The assistant shares the resolved selection in the proposed patch.

## Source and rights

- The supporting [Forge register](https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/webui/src/data/materials.json) is original blob `8e7feb9491a05fe7a02551da48248e34a332a23c`, identical to the pre-change shipped knowledge copy. The existing 48 rows cite only “Machine Creation KB Part 1”, not a supplier datasheet, measured batch, upstream revision or temperature interval. Units are the original property-key units. No numeric material value was added or changed; unknown upstream validity and redistribution rights stay explicitly unknown. The nominal values are displayed as unverified references, not applied to a temperature-qualified calculation. The historical [BOM contract](https://github.com/Enigmaticzain/szm_forge/blob/94dedc1a7d486eb9f59e5480f6d33af0b23b2753/docs/mechanical/BOM_AND_MASS_CONTRACT.md) informed missing-vs-zero and provenance behavior; no code was copied from it.
- Pint `UnitRegistry`: inspected pinned revision `bbbb2451b8ffc5d65f6a1ae90f5e2b7ca7aa2703` (`4ec3e43b7e72de293f560afb6c88be0fe574fa03`), BSD-3-Clause. Replay uses released Pint 0.25.2 to derive normalized factors and directly check 7.85 g/cm³ → 7850 kg/m³. Offline TypeScript uses the verified factors stored in the register; it does not ship a Python runtime.
- CoolProp `PropsSI`: inspected pinned revision `c12dea10cda30c689c6f7d1cca806680963e8222` (`dae93cd5a6dd88bcac97088fd0483cad2dc7f8b7`), MIT. The released CoolProp 7.2.0 returned **998.207150468 kg/m³** for liquid water at 293.15 K/101325 Pa (sanity check 998.21 ± 0.03). It is a fluid-state check only, not a source for any solid property. No third-party source, wheels, supplier data or new datasets checked in.

## Replay

From the repository root, install the existing Workshop npm lockfile and create a **mesh-only** Python venv. On Python 3.12 use `cad_service/requirements-mesh-test.txt`. The sandbox had Python 3.11.2, so this replay used `requirements-mesh.txt` plus `httpx2==2.18.1` and `scipy==1.17.1` (the shipped 1.18.1 test pin requires ≥3.12). Both use `Pint==0.25.2` and `CoolProp==7.2.0`. Do not install CadQuery in the mesh replay venv.

```sh
(cd 'new ui' && PUPPETEER_SKIP_DOWNLOAD=true npm ci)
PYTHONPATH=. python -B docs/reports/13.002/replay.py /tmp/13.002-cube.json
node docs/reports/13.002/replay.mjs /tmp/13.002-cube.json
# In a disposable integration worktree, with scoped changes already applied:
git apply --check docs/reports/13.002/proposed-workshop-binding.patch
git apply docs/reports/13.002/proposed-workshop-binding.patch
cd 'new ui'
npx tsc --noEmit
npm test -- src/offline/materialBinding.test.ts src/offline/partContract.test.ts src/offline/projectPersistence.test.ts src/components/BodyDesign/partEvidence.test.ts src/components/BodyDesign/partEvidenceView.test.tsx src/components/AIChatBot.part.test.tsx
```

| Fixture/operation | Mesh CAD result | Offline adapter |
|---|---:|---|
| 10 × 10 × 10 mm watertight cube; synthetic scoped 7,850 kg/m³ | 1,000 mm³; 0.00785 kg | 0.007850000000000001 kg; calculated |
| Same input recorded as 7.85 g/cm³ | 1,000 mm³; 0.00785 kg | Same mass; original value/unit/source/revision/range retained |
| Override to 2,700 kg/m³ | 1,000 mm³; 0.0027 kg | 0.0027000000000000006 kg; unchanged volume |
| Missing density | 1,000 mm³; no `mass_kg` | Unavailable, unchanged volume |
| At 25.001 °C, range 15–25 °C inclusive | No qualified density sent by proposed binding | `outside-validity`; mass unavailable; still 1,000 mm³ |
| Independently supplied synthetic certificate fixture | Not sent to CAD | Measured 0.008 kg, separately from calculated 0.00785 kg |
| Invalid −7,850 kg/m³ or open solid | Negative density HTTP 422; retry still 0.00785 kg | Negative/unsupported unit rejected; open solid not calculated |

Mesh tolerances are `0.0001 mm³` in volume and `0.000001 kg` in mass (**CAD-01 planar box only**, not a general mesh claim); JS numerical replay uses `1e-12 kg`. Project round trip with proposed binding: siblings reopened on one definition with independent 2,700 kg/m³ and explicit missing-density overrides, untouched poses and definition shape revision. An invalid override left the opened project unchanged. Proposed-patch test response is mocked there; CAD is exercised separately through real FastAPI/Manifold in `replay.py`.

## Regression and release limits

- Linux x86-64, Node 22.22.3. Isolated issued baseline: 48 focused tests passed. Scoped Workshop: 488 passed, one skipped (optional live-assembly-service URL not set). Both frontends typechecked and built. Proposed patch separately typechecked and passed 65 focused contract, persistence, inspector and assistant tests. The numeric replay takes ~2.6 s wall time; local Python venv 294 MiB, existing npm dependencies 329 MiB (Workshop) and 154 MiB (dashboard); no new runtime dependency.
- Fixed the replay's initial incorrect expectations for optional mesh keys: `watertight: true` is present, `solid_mass_suitable` may be omitted, and no-density omits `mass_kg` rather than always returning null. Proposed binding also exposed a coupled assistant test that expected an unqualified nominal density. The revised regression verifies live calculation with an explicitly selected project density and no nominal answer for the unqualified bundled reference.
- The scoped branch does not activate Workshop changes. Patch SHA-256: `07c8c81c1e42d6573c903d3cc300d2e31de18f6f42908a835a64a717eae171b3`. Reconcile with 13.001, replay on the combined head, and run the full CAD-backed browser and assembly checks. No browser binary, exact B-Rep fixture replay, third-party data qualification, independent reviewer or main verification is claimed. Supplier mass is user-provided evidence, not verified by Forge; no synthetic density rule was promoted to a measured property. Existing unrelated BOM/analytical fallback behavior was not changed.
- Rollback before integration: do not apply the patch, or `git apply -R` on the unchanged proposal. Revert the scoped implementation commit if needed. Back up any project with new material inputs before reopening in an older application that will not interpret those fields.
