# Shorter build and engineering feedback cycles

[Task index](../TECHNOLOGIES.md) · [Development sources](REGISTER.md#development-and-regression-testing) · [CAD and graphics sources](REGISTER.md#cad-and-interactive-graphics)

## Find the shortest trustworthy loop

Start with the active workflow in the [repository map](../../development/REPOSITORY_MAP.md). Trace one input through the visible command, store, calculation, view and save. Read only the relevant brief, fixture and caller chain. If the graph is stale, use scoped text search. Use ast-grep for repeated syntax patterns and verify aliases, generated calls and indirect consumers with type checks. Never apply a bulk rewrite on the strength of a match count.

From the repository root these commands **preview** the existing checks. Append `--run` to execute the chosen profile after satisfying its prerequisites. Record the actual branch and product revision. The native configuration can fetch dependencies. The bench profile requires an installed test environment and a built executable.

```sh
python3 -B scripts/forge_dev.py check native --jobs 2
python3 -B scripts/forge_dev.py check ui
python3 -B scripts/forge_dev.py check e2e
python3 -B scripts/forge_dev.py check bench
```

| Change | First feedback | Evidence before acceptance |
|---|---|---|
| Geometry, units or constraints | Run one analytic fixture and the neighboring invalid case. | Repeat through the normal editor, serialize and reopen. Check affected simulation evidence and undo. |
| FastAPI request or response | Compare the local schema and typed client before regenerating. | Replay valid, missing, non-finite, wrong-unit and stale-revision cases through the client. |
| Native code | Build the affected target and run its CTest case. | Rebuild and run required regression profiles. If packaging changed, confirm installed identity. |
| Workshop UI | Run the affected Vitest file and one Playwright interaction. | Check the actual `new ui/` consumer, clean profile, app restart and a failed edit. The separate dashboard needs separate evidence. |
| Dependency change | Compare a fresh and cached environment from identical pinned inputs. | Restore the old environment, repeat offline checks and compare the dependency inventory. |

### Trial A — native rebuilds

The [native profile](../../../scripts/forge_dev.py) uses Release, `SZM_BUILD_FULL_DESKTOP=OFF`, `BUILD_TESTING=ON` and two jobs. Match those settings. Keep all build trees out of the tracked source and change only the generator or compiler launcher at each comparison.

1. **Control** — measure configuration, compilation, linking and tests separately in a fresh tree with the current generator. Record compiler, toolchain, flags, cache state, disk and peak memory.
2. **Generator** — try Ninja with the same compiler and job limit. Measure a no-op build, a single implementation edit, then a shared-header edit. Use identical patches and trees with the same dependency inputs. Roll each disposable tree back independently.
3. **Compiler cache** — in a separate Ninja tree set the CMake [C and C++ compiler launchers](https://cmake.org/cmake/help/latest/variable/CMAKE_LANG_COMPILER_LAUNCHER.html) to ccache. Use a bounded local cache. Measure first compile and a clean rebuild with warm cache. Inspect [hit and miss statistics](https://ccache.dev/manual/latest.html). A no-op build alone says nothing about cache hits.
4. Run the affected tests and change a header constant used by one of them. Require the new behavior. Verify generated resources, UI digest and build identity match the intended source. A cache that serves old code fails regardless of timing.
5. Use five paired trials when feasible, alternating order. Report median, slowest, peak RAM and storage. Include first-run cost. Keep only a repeatable gain on the actual edit mix with unchanged test outcomes. If linking dominates, profile that stage before more compiler work. Revert by choosing the original tree and launcher configuration.

**Environment setup.** Compare [uv's pip interface](https://docs.astral.sh/uv/pip/compatibility/) with the current pinned install in disposable environments. Match Python, indexes, platform wheels and dependency versions. Check native imports such as CAD bindings. Verify that a warm offline rebuild really has all wheels. Do not replace a lock, bootstrap script or CI matrix as part of this comparison.

### Trial B — stop repeating schema mistakes

Freeze an authorized local OpenAPI export of the tested FastAPI instance. Record enabled routers, spec version and schema digest. Use [openapi-typescript](https://openapi-ts.dev/introduction) to generate a temporary type surface. Compare only the active requests and responses, including missing versus nullable values and unit fields. Compile a real consumer. A renamed field should break a typed consumer. A changed physical unit can retain the same numeric type, so add a runtime assertion.

Test [Schemathesis](https://schemathesis.readthedocs.io/en/stable/) against an isolated in-process fixture with remote providers, shell execution, device I/O and persistence outside a temporary project disabled. Start with read-only operations in scope. Keep an explicit example for every failure. Use [Hypothesis](https://hypothesis.readthedocs.io/en/latest/) for domain properties such as millimetres to metres and back, undo restoring values and invalid edits preserving the last valid state. Include known numeric examples because two inverse bugs can cancel.

Reuse [the existing Playwright fixture](../../../new%20ui/tests/e2e/open-example.spec.ts). The user measures a 100 mm manual block and a 10 mm imported cube, moves the cube 50 mm and reopens. A separate path checks corruption and cancellation. Capture a [trace](https://playwright.dev/docs/trace-viewer) only with synthetic assets. Keep snapshots, credentials and private project content out of reports. Measure developer time to a reproduced failure, failed reruns and escaped regressions. Faster green checks that skip the broken path are a regression.

## From a request to a checked part

[CADTestBench](https://arxiv.org/abs/2605.07807) evaluates geometric requirements using executable tests. [CADGenBench](https://github.com/huggingface/cadgenbench) provides generation and editing evaluation ideas. Use the idea on owned fixtures. The benchmark harness, dataset and generated code carry distinct risks and terms.

**Proposed plate fixture.** Ask for a 100 × 60 × 5 mm plate with one 10 mm diameter through-hole, normal to the large face, centered 20 mm and 30 mm from named datum edges. Feed only validated parameters into an existing trusted operation. Compare the exact result with the following independent requirements.

| Check | Expected result | Mutation that must fail |
|---|---|---|
| Shape | One solid, one through-bore, axis normal to the specified face | Blind pocket with the same front view |
| Volume | 30,000 − 125π mm³, about 29,607.301 mm³ | Mistaking a 10 mm diameter for radius |
| Datums | Bore center (20, 30) mm in the named frame | Same volume, shifted bore at (25, 30) mm |
| Edit | Change the diameter to 12 mm. Volume decreases by 55π mm³. | A stale display mesh still shows 10 mm |
| Persistence | Save and reopen the editable Forge project. Keep feature identity, placement and undo contract. | A mesh-only result masquerades as an editable feature |
| Interchange | Export and reimport STEP. Recheck physical dimensions, orientation and volume within declared kernel tolerances. | Scaling by 1,000 or swapping datum axes |

Set tolerance from kernel precision and the engineering requirement before running. [Forge's reader](../../../ai_service/cad_kernel.py) uses CadQuery and Open CASCADE. Two OCCT-backed readers share failure modes. Use the analytic requirements above plus an independent reader when needed. STEP geometry transfer alone cannot establish editable Forge history. For [mesh groups](../../../agent_plans/sets/30/30.003.md), verify that the bore's boundary condition still selects the right surface after the edit. Invalidate the dependent solve when correspondence is ambiguous.

**Scans and drawings.** Tesseract can propose a dimension only with a source crop and confidence. Require review of units, diameter symbols and tolerances. For [inspection](../../../agent_plans/sets/48/48.005.md), align a scan to named datums, then test [Open3D registration](https://www.open3d.org/docs/release/tutorial/pipelines/icp_registration.html) using withheld check points. A symmetry-related pose may fit the surface while locating a hole on the wrong side. Reject ambiguous alignment and include measurement uncertainty.

## Keep complex assemblies usable

The [UI manifest](../../../new%20ui/package.json) already includes Three.js, three-mesh-bvh, three-bvh-csg, occt-import-js, Playwright and Vitest. Check which are actually reached before adding another library.

- **Repeated parts.** Instance identical visual meshes while retaining a per-occurrence ID and transform. Use a fixture of 100 repeated fasteners, edit one and check selection and picking against an unoptimized reference. A shared visual mesh must never make all fasteners change.
- **Slow selection.** Compare BVH construction plus repeated ray queries against direct picks. Refit only for compatible vertex changes. Rebuild after topology changes and invalidate stale selection records. Include occluded and mirrored instances.
- **Large previews.** Use meshoptimizer or glTF Transform on derived copies. Preserve small critical features or switch back to the full mesh on selection. Compare silhouette error, pick identity, storage and decoder startup. Keep exact solids, finite-element meshes and collision shapes independent of display simplification.
- **Delivery.** Replay one camera path with a cold cache and again warm. Compare p95 frame time, time to first usable frame, total process memory, picking errors and cancellation. Follow the [resource budget](../RESOURCE_BUDGET.md). For [headset claims](../../../agent_plans/sets/54/54.002.md), repeat scale, tracking loss and recovery on the named device. Desktop timings cannot qualify XR.
