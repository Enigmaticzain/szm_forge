# Assignment 019 — BOM handoff

## Scope and provenance

- Base: `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` (the planning baseline and `origin/main` as checked on this task); branch `arena/7835035f-szm-forge`. Doctor reported one worktree and a clean start. Candidate SHA is the commit containing this file.
- Prerequisite assignments 005/012/016 were read from `origin/docs/forge-75-day-agent-plan` at `348d560d3`; their independent acceptance or integration SHAs were not established. Do not assume those assignments are complete.
- Reused the existing CAD assembly report, density override mechanism, material catalog, document store and mesh builders. Mechanical PR #19 (`origin/pr19`, compared on 2026-12-12) groups by part ID and records, but does not apply, material overrides; it is not a compatible density implementation. No new runtime dependencies or vendored code.
- Geometry revision is a SHA-256 content fingerprint of the normalized spec actually consumed by the report, not a persistent part/document revision ID. Row ID hashes that fingerprint, material ID, grade and density. Item indices are request-local, including expanded pattern copies; labels need not be unique. These identifiers do not claim cross-document part identity.
- API returns unrounded floating-point kg and mm³; formatting is a presentation concern. `mass_complete`, `known_mass_kg` and `unknown_density_item_indices` distinguish partial from complete totals; total mass and COM are null if any density is unknown. Legacy unassigned items retain the existing 7850 kg/m³ fallback (or the supplied assembly density), whereas an explicitly named material without density is unknown. The service trusts supplied material IDs and densities; it does not look them up or verify them against the catalog. Per-item fields survive document save/reopen.
- The report continues to integrate triangulated solids, including when a B-Rep kernel is available. Its mass is not an exact B-Rep measurement. Volumes are summed without overlap correction; clash checking is separate. Limit is 1024 expanded report items; clash checking remains capped at 256.

## Evidence

Environment: Linux x86_64, Python 3.11.2, Node 22.22.3, mesh-only manifold3d/trimesh fallback. Local venv installed the pinned lightweight CAD dependencies, FastAPI, pytest and httpx; CadQuery/OCP were not installed. This is not a full release environment.

- Baseline before changes: two 10 mm cubes, density overrides 1000 then 9000 kg/m³: total 0.010 kg, one BOM row 0.002 kg; reversed: total 0.010 kg, row 0.018 kg. Expected 0.010 kg both ways.
- `.venv/bin/python -m pytest tests/test_cad_service_contract.py -q --tb=short` — exit 0, 13 passed, one Starlette/httpx deprecation warning. Includes both cube orders, analytic 0.010 kg reference and line reconciliation; same-spec/material/grade grouping, content revision changes, missing density, item-to-row mapping, invalid density/expansion limit, and document create/load/update/re-report.
- 1,000 M3 washers: analytical regular-64-gon annulus reference `32 sin(2π/64) (3.5² − 1.6²) × 0.5 mm³` per item, × 1000 kg/m³ × 1e-9; expected and observed unit mass about 0.0000151965774367 kg and total about 0.0151965774367 kg. Test tolerances 1e-12 kg/unit, 1e-10 kg/total. This checks mass before display rounding, not a physically exact circular washer.
- Plate demonstration API: selected existing M10 bolted-joint preset, plate aluminium 2700 kg/m³ and other parts steel 7850 kg/m³. HTTP 200, four rows, line sum and total both 0.09622073579040769 kg (mesh result, not independent physical certification).
- `npm ci --no-audit --no-fund` and `npm run build` in `webui` — exit 0. Build generated a tracked dist file which was restored, not included.
- `npx tsc --noEmit` in `webui` — exit 2 on existing errors in AssemblyBomView, KnowledgeGraphExplorer, MechanicalView and Viewport3D; none reported in changed CadWorkbench. Full dashboard typecheck is not green.
- `git diff --check` — exit 0. `python3 scripts/agent_handoff.py --task 019` — exit 0. Doctor: cmake/ctest and Code Review Graph unavailable.

## Remaining verification and limitations

- An independent reviewer must rerun acceptance tests on the candidate SHA. The references above were computed by the implementation agent; independent review has not occurred.
- No browser executable was available, so actual interactive UI selection/save/reopen was not exercised. API persistence was exercised, and UI production build passed; browser workflow and end-to-end persistence remain outstanding. Assembly-default density is UI state, not persisted; explicit selected per-item material and density are stored in the assembly spec.
- Native/OpenCascade, full application CI, and packaged release tests were not run. Full typecheck fails as above. Floating-point displayed rounded line totals can differ from a separately rounded system total by normal rounding increments; unrounded values reconcile.
- The existing override lookup prioritizes matching labels over indices and duplicate labels can match multiple items. For unambiguous identity use per-item fields or unique labels/index overrides. Material grades and densities must be supplied by the caller; the report does not resolve a material database revision. A saved document revision is not directly consumed by this endpoint.
