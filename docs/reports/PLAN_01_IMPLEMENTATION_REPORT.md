# Plan 01 implementation report

## Recovery and integration

Recovered all four original commits through `6a27df168` from the local `codex/plan-01-unified-project` worktree. The conversation records the original implementation and validation. Git inspection covered local and remote refs, all three worktrees, visible tracked and untracked changes, and the stash list. No stash or separate uncommitted implementation was found. The prior workflow and limitations remain in [the original record](../architecture/plan-01-project-file-slice.md).

Recovery branch `recovery/plan-01-unified-project` incorporates the published Plan 00 tip `7f0984bb`. The provider conflict was resolved to preserve both the correct furniture preset and explicit motor-analysis error from Plan 00 and the recovered request invalidation. Legacy saved solver rows are now suppressed at hydration and omitted from autosave because they have no matching input revision. The file codec retains compatibility with old v1 records. Plan 00's hosted desktop evidence applies to its own ref. This recovery verifies the React flow independently.

## Ownership and compatibility

| Surface | Observed owner | Reconciliation status |
| --- | --- | --- |
| React `new ui` | `ProjectContext.tsx` owns working project, members, scene parts, joints and materials. `projectPersistence.ts` owns v1 encoding and browser recovery. | Shared by the tested Mesh, Assembly and Materials views. A prior secondary furniture snapshot writer was removed. |
| React view layer | `ForgeStoreContext.tsx` owns workspace and view controls. Mesh edit history and selection live inside the editor. | View state is separate from saved engineering data. Mesh undo/redo remains local. |
| Native C++ | `SceneGraphManager` and the embedded HTTP `TableProjectService` carry native node and furniture state. | Separate ownership remains. A reviewed adapter and release-shell decision are required to route shared operations to one project authority. |
| `webui` | Separate dashboard state and Express routes in `webui/backend/server.js`. | Existing separate entry point. Shared project identity and interchange are unverified. |
| CAD and analysis | The tested browser snapshot stores authored scene records and mesh buffers. CAD kernels and solvers own their computations. | Meshes carry existing coordinates and transforms. Native B-rep, parametric history, kernel references and durable solver provenance remain outside this format. |

The roadmap branch calls the architecture contract **proposed**. This recovery follows its ownership boundaries for the implemented path. Application-wide consolidation needs the review recorded by that contract. Provider operations and the persistence codec have TypeScript types. Direct setters still exist, geometry editing has mixed unit conventions, and the file has no universal coordinate frame or handedness metadata. Existing string IDs survive round trips. A general command/query protocol, universal ID guarantees and project-wide transaction history remain incomplete.

## Acceptance criteria

| Criterion | Status and evidence |
| --- | --- |
| Same part ID, parameters and material across workspaces | Tested for Mesh, Assembly and Materials in Chromium. The portable round trip compares the full part record. Other workspaces remain open. |
| Save, close, reopen and compare data and view | Tested in a fresh browser context. The analytical tetrahedral volume check verifies a restored 0.001 m³ box, including mesh groups and joint references. |
| Invalid commands and migrations fail without partial changes | Malformed files, future schema, duplicate IDs and quota failure are tested. Older v1 collections with absent empty fields are supported. Older external or native formats and arbitrary commands remain incomplete. |
| Undo/redo and interrupted save | Mesh undo and redo are tested in Chromium. Failed browser recovery writes preserve the previous project. Native interrupted writes and process-crash recovery remain unverified. |
| UI synchronization and migrations | Covered for the tested React views and legacy v1 autosave. Cross-shell synchronization and a general migration framework remain open. |
| Reviewed architecture, pointer/keyboard and state contracts | The ownership inventory is ready for integration review. Browser tests cover pointer actions, Escape and focus return. Deferred-response tests cover stale structural results after newer inputs and reset. Shared units, cancellation and full accessibility acceptance remain open. |

## Verification and handoff

Run `npx tsc --noEmit`, `npm test` and `npm run build` from `new ui`. Use an external build output directory to preserve the checked-in bundle. `project-file.spec.ts` exercises the real Vite application using system Chromium. The recovery Chromium run passed.

The Plan 10 recovery consumes this provider and codec. Integration reviewers should retain both Plan 00's unsupported-motor guard and the input revision checks when resolving further overlap. Plans 02–04 still need common geometry, assembly and solver interfaces before native and web adapters can share these project records.
