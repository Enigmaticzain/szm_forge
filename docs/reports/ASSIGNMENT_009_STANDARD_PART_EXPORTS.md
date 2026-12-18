# Assignment 009 — route standard-part exports to their source representation

Date: 2026-12-12 (UTC)
Working branch: `arena/2f0df64e-szm-forge`
Base SHA: `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`

## Scope and prerequisite audit

This change keeps the existing `cad_service` dual-backend contract and routes each spec through the representation that actually builds it.

- **Assignment 003 is not fully integrated on `main`.** The reviewed mailbox in the open documentation PR #23 has SHA-256 `a96d8411da4090671b86966a8f76c0c627839f50030edb9348bb921922d93416`; the current `standard_parts.py` still had the mailbox's left-hand winding defect. This change applies that thread-winding repair and adds the M8 opposite-hand regression. The USD/project-persistence parts of 003 were not ported: their patch targets the old `new ui/` tree, while the active application is `webui/`. Thus the thread portion is covered here, but 003 as a whole remains an unaccepted prerequisite.
- **Assignment 004 is not an accepted integration.** The candidate at `origin/arena/7af0cbe0-szm-forge` / `b823e123b423079952a4eb6fae13742354306248` was inspected. It replaces this service with an exact-only `cad_kernel` and removes the mesh-native standard-parts service, so transplanting it would conflict with 009's required mesh-only and OCP-enabled paths. No accepted 004 PR was found. The repo-pinned `cadquery==2.8.0` / `cadquery-ocp==7.9.3.1.1` runtime was exercised below, but the host has no `libGL.so.1`; OCP verification used the candidate's documented no-op headless GL shim, not a target OS installation. Assignment 004 therefore remains unaccepted.
- Reused existing SZM geometry builders (`_build_mesh` → `build_standard`) and the repo-pinned `trimesh==5.2.2`/`manifold3d` path; no new geometry library or copied third-party implementation was added. The existing B-Rep classes and CadQuery/OCP exporter remain the exact path.

## Implementation

- Added an explicit recursive B-Rep capability check. Only box, cylinder, sphere, tube, sketch, and booleans whose operands are all in that set can use the verified `_cq_build` STEP path. Standard parts, revolves, patterns, translations, and assemblies remain mesh-native.
- Added `POST /cad/export/capabilities`, which returns per-spec representation and per-format support/reason metadata. STL/PLY and available mesh formats use the native mesh builder for standard parts in both runtime modes; optional formats without a registered Trimesh exporter are returned as unsupported and disabled in the workbench. The mass-properties endpoint likewise uses mesh measurements for mesh-native specs even when OCP is installed, preserving the workbench's standard-part build flow.
- Added `cad_service/requirements-test.txt` with the pinned `httpx2` transport required by the repo's current Starlette `TestClient`, without adding test tooling to the runtime requirements.
- Exact STEP requests outside the verified B-Rep set now return HTTP 501 with a structured detail naming `exact_step_export`, `spec_kind`, representation, required representation, and a reason code. A mesh-only runtime returns the same structured capability shape for exact-capable primitives, with `exact_kernel_unavailable`.
- Fixed the OCP exporter call discovered during acceptance: the pinned CadQuery writer requires a filesystem path, not `BytesIO`. Exports now stage to a private temporary directory, verify a non-empty file, and return its bytes; no temp export remains.
- Export cache identity now includes dispatch representation, canonical spec parameters, source revision, format, backend/builder versions, and tessellation settings. Saved-document mesh requests use `<document-id>@<revision>`; unsaved requests use `unsaved`. Response headers expose representation and source revision key.
- The workbench requests capabilities for the current spec/revision, gates STEP and mesh-format controls from that response, shows the representation and STEP reason, sends source revision on export, formats structured capability errors, and creates a download URL only after a successful non-empty response. The Node CAD proxy forwards the representation and source-revision response headers for diagnostics.
- Added the reviewed M8 left-hand thread winding repair from the 003 mailbox and regression coverage for both handedness directions.

## Verification evidence

All results below were observed locally on the stated base plus this worktree's changes.

| Check | Result |
|---|---|
| `.venv/bin/pip install -r cad_service/requirements-test.txt` | **PASS**, exit 0; installs the CAD runtime and pinned test transport reproducibly. |
| `.venv/bin/python -m unittest tests.test_cad_service_contract` without the GL shim | **PASS**, 13 tests; mesh-only runtime reports `KERNEL=manifold`, `STEP_CAPABLE=False`. |
| Same contract suite with OCP import enabled using the documented headless GL shim | **PASS**, 13 tests; `KERNEL=opencascade`, `STEP_CAPABLE=True`. |
| `git diff --check` | **PASS**, exit 0. |
| `python3 -m compileall -q cad_service tests/test_cad_service_contract.py` | **PASS**, exit 0. |
| `npm ci` (`webui/`) | **PASS**, exit 0; npm reported 8 dependency audit findings (2 low, 1 moderate, 5 high) in the existing locked dependency tree. |
| `npm run build` (`webui/`) | **PASS**, Vite 7.3.2 production build. The repo tracks `webui/dist/index.html` and `scripts/package_bundle.sh` consumes it, so the generated single-file bundle is updated with the UI change. |
| `node --check webui/backend/server.js` | **PASS**, exit 0. |
| `python3 scripts/forge_dev.py doctor` | **PASS**, exit 0. Environment lacks `cmake`, `ctest`, `code-review-graph`, `ccx`, and `ngspice`; none are required for this scoped Python/UI validation. |

Independent export acceptance (API response bytes parsed with `trimesh`, rather than trusting the response status alone):

| Runtime | M8 threaded-rod STL | M8 threaded-rod PLY | Exact STEP |
|---|---|---|---|
| Mesh-only | HTTP 200; watertight; extents `[8.0, 8.0, 20.0]` mm; 8,724 triangles | HTTP 200; watertight; extents `[8.0, 8.0, 20.0]` mm; 8,724 triangles | Box request HTTP 501; structured `exact_step_export` / `exact_kernel_unavailable`. |
| OCP-enabled (headless shim) | HTTP 200; watertight; extents `[8.0, 8.0, 20.0]` mm; 8,724 triangles; `mesh_native` header | HTTP 200; watertight; extents `[8.0, 8.0, 20.0]` mm; 8,724 triangles; `mesh_native` header | Rod request HTTP 501 with `exact_step_export`, `spec_kind=thread`, `mesh_native_definition`; box request HTTP 200. |

The OCP-enabled box STEP (15,426 bytes) was reopened using `OCP.STEPControl_Reader`: `IFSelect_RetDone`, one transferred root, `BRepCheck_Analyzer.IsValid() == True`, and measured volume `999.9999999999998 mm³` for the 10 mm cube. The new tests also check both thread hands for 1.25 mm pitch and 8 mm extent.

## Remaining limitations

1. Assignment 003's USD/project-persistence work is still outstanding and must be remapped to the active `webui/` tree and accepted separately.
2. Assignment 004's target-runtime qualification is not complete. This sandbox lacks the real GL runtime library; OCP tests used a no-op GL shim for non-visual calls. Re-run on the target Linux image with the real native dependencies before claiming deployment qualification.
3. STEP round-trip evidence uses a separate OCCT reader API, not a second CAD vendor/application. No FreeCAD/other-kernel interoperability check was available here.
4. UI validation includes a production build and inspection of the non-success path; no browser automation suite is configured in `webui`, so the no-download-on-error interaction has not been exercised in a real browser.
5. The current pinned Trimesh environment has no `3MF` or `DAE` exporter, so those existing UI buttons are disabled by the per-format capability response. Adding optional exporters is outside this task; STL and PLY are available and verified.
6. `npm ci` reported the dependency audit findings above; this task did not modify or upgrade unrelated frontend dependencies.
