# Plan 01 project file slice

## Decision for this slice

Extend the existing `new ui` project snapshot and `ProjectProvider`. Keep v1 identifiers and authored values, and reuse the existing Three.js geometry codec for meshes. The browser keeps one recovery snapshot. Portable files carry the same versioned data and exclude analysis results whose input revision is unknown. The workflow uses the current storage, geometry kernel and application entry point.

A portable open validates the complete file before changing the active project. The browser writes the recovery snapshot in one storage operation. A validation, geometry or storage error leaves the previous project active. Project files are limited to 20 MiB, and the browser may enforce a lower recovery storage quota. These checks cover the current browser workflow. Crash durability of native filesystem writes and recovery after browser termination have yet to be tested.

The provider owns authored state for the Mesh and Assembly views exercised here. The component file importer remains a separate action in the same dialog. The old furniture helper now returns calculations and proposed project data without maintaining a second project snapshot. Broader consolidation awaits a reviewed shell decision.

## Entry-point comparison

| Entry point | Evidence in the repository | Evidence for this slice |
| --- | --- | --- |
| `new ui/src/main.tsx` via Vite | Existing project provider, geometry and assembly workspaces, versioned autosave | Observed in Chromium on port 3011. Created a part, assigned a material, switched from Mesh to Assembly, saved and reopened it in a fresh context. |
| `src/main.cpp` via CMake | Lightweight terminal presentation and full desktop builds. Desktop can embed the modern React app or launch the native workshop. | Source-reviewed. Desktop package launch, accessibility and performance on a representative host remain unverified here. |
| `webui/src/main.tsx` and `webui/backend/server.js` | Separate React dashboard and Express backend. | Source-reviewed. Shared project ownership and feature parity remain unverified. |
| `src/WebViewer/react-app/src/main.tsx` and `website/src/main.tsx` | Additional checked-in React entry points. | Source-reviewed. Current user usage remains unknown. |
| `scripts/dev_server.py`, `cad_service.main:app` and `ai_service.main:app` | Standalone status service and separate CAD/AI services. The bundle script can start CAD and AI. | Source-reviewed. The project round trip runs in the browser with these services absent. |

The roadmap was read at `d94375616`. Relevant architecture-cleanup, engineering-stack and mechanical-attachment branch tips were inspected for changes to the existing project persistence/provider. None supplied a newer implementation of those files. The Code Review Graph MCP tool was unavailable and the repository config points to an interpreter absent from this machine. Source and test tracing provided the evidence above.

## Verification and dependencies

- **PROJ-01, integrated for the exercised browser path.** `new ui/tests/e2e/project-file.spec.ts` covers Mesh undo/redo, material assignment, Mesh-to-Assembly navigation, project download, fresh-context open, malformed-file rejection, Escape and focus restoration, and identity/geometry parameter comparison after a second download. Chromium ran with software rendering, so this run does not establish comparative shell performance.
- **Analytical check.** `new ui/src/offline/projectPersistence.test.ts` round-trips a triangulated 0.2 m × 0.1 m × 0.05 m box and independently integrates signed tetrahedron volumes. Expected volume is 0.001 m³, with a 1e-9 m³ absolute tolerance for Float32 vertex coordinates. The same test compares stable IDs, joint endpoints, material ID, dimensions and mesh groups. CAD and solver qualification requires separate benchmarks.
- **Stale structural results.** The existing provider clears its structural outputs when a newer request changes the effective inputs. A deferred-response test resolves two requests out of order and completes another after a project reset. Only the current request can publish results in those cases. Durable result provenance and other workspaces remain separate acceptance work.
- **Compatibility.** Existing browser v1 autosaves have a targeted recovery test. Future or malformed versions are rejected. Other frontend/native formats have yet to be inventoried and mapped. Continued use of the existing v1 storage key means a code rollback can still read the authored snapshot.
- **Plan 00.** The supported shell, release startup, and any cross-branch consolidation require its protected baseline and launch evidence. This branch has not integrated Plan 00 changes.
- **Plans 02–04 and 10.** Kernel-owned B-rep and feature history, assemblies with datums and constraints, solver results keyed to immutable inputs, and the gearbox fixture need shared ownership and unit decisions. This slice carries existing mesh and joint data. The shared contracts will determine how later gearbox files and durable solver results are represented.
- **Remaining Plan 01 work.** Review shell options using the same workflows and accessibility/performance measurements. Establish a typed command/query contract across retained workspaces, define explicit units and frames, track dependency revisions, and verify transactional undo/redo. Native file atomicity and crash recovery still need acceptance tests.

Reproduce the frontend build and unit suite from `new ui` using `npm run build -- --outDir /tmp/szm-plan01-dist`, `npm test`, and `npx tsc --noEmit`. Run the browser acceptance test with `npm run test:e2e -- project-file.spec.ts` and a configured Playwright Chromium. This Cloud run used the system Chromium and the Vite development server on port 3011 through a temporary runner config, with one browser worker.
