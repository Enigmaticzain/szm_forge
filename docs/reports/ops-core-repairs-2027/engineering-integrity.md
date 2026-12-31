# Engineering integrity review · PR 160

**Decision requested** — Independent maintainers should replay the draft against the six priorities below. Do not activate migration or use these results for physical acceptance. The independent management result of 324 Python tests, 77 subtests and five Node tests belongs to [the previous repair](https://github.com/Enigmaticzain/szm_forge/tree/a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8). No independent qualification is attributed to this update.

The [first repair register](README.md) retains the nine native, two job and seven UI before/after cases. This supplement records the new findings, including a failure of the previous JOB-02 fix. Original architecture and diagnostic evidence remain at [0b025df5b](../ops-core-architecture-2027/README.md). Source and test code for the combined follow-up ends at `6aed197de0dd795fc09d41d883ba6c9cc5ba46e2`. See [the handoff](../../engineering/core-architecture/repair-manifest.json) for the candidate pin with supporting reports, [return.json](return.json) for the exact reviewed file set and counts, and [CONTINUE.md](CONTINUE.md) for replay. The first observed revisions below identify observations, not necessarily the introducing change.

## 1 · JOB-02 follow-up, high severity, CAD results owner

The original guard accepted positive totals of the right type. It did not establish that those totals described the components. On `a65c9ab12`, the same disposable 100 × 60 × 6 mm box measured correctly. Its volume is 36,000 mm³. At 7,500 kg/m³ the mass is 36,000 × 10⁻⁹ × 7,500 = 0.27 kg. Four new tests failed before the product change. [Baseline](bom-baseline.json) and red test commit `70378368e` retain those outcomes. The initial correction is `ca3a2c019`.

| Fault injected with the component row unchanged | Observed before | Observed after |
|---|---|---|
| A · total volume 1 mm³ | POST 201. Fresh store served 1 as valid with no recompute. Error −35,999 mm³. | POST 422 with detail code `INVALID_ENGINEERING_RESULT`. The previous file is byte-identical, the valid record still reads 36,000 mm³. |
| B · total mass 80 kg | POST 201. Fresh store served 80 as valid with no recompute. Error +79.73 kg. | Same refusal and preservation. The saved mass remains 0.27 kg. |
| A and B · legacy payload with no value digest | Registry accepted each and returned no stale reason. | Publication fails. Readback retains each wrong payload, sets `invalid_result_value` and requires recomputation. Even a matching new digest cannot validate bad arithmetic. |
| Reopen and repair | A corrupted result suppressed a new measurement. | Across three Uvicorn processes, stale evidence survives, a new request restores both correct totals and a second restart reports no outstanding recomputation. The bad request stays stale. |

[Registry and production handlers](../../../tests/test_bom_integrity.py) test the failure path, changed material revision and good inputs. [Restart test](../../../tests/core_engineering/http_restart.py) edits only synthetic stored evidence. A separate scratch replay at `958863f30` sent both faults, a consistent halving, changed grade, changed label, cm³, compact mixed grades and a false completeness claim. All eight returned 422 with original bytes unchanged. On both digestless cases only the stored validity metadata changed. This is additional implementation evidence.

**Arithmetic and identity.** [The shared check](../../../cad_service/bom_validation.py) requires nonempty rows, bounded integer quantities, a complete disjoint partition of expanded occurrence indices, labels, unique geometry/material/density row identities, correct units and source agreement. Pattern copies count separately. Duplicate labels alone do not merge grades. One compact legacy row can inherit evidence only from uniform definitions and material identity with consistent density. Nonfinite, Boolean, text, overflowed or underflowed-to-zero quantities cannot become measurements. A bill is the sum of material across instances, including overlaps.

For each row compare unit volume × quantity, any supplied row volume, unit mass from density and mm³, extended mass and known mass. Compare the stable `math.fsum` of all contributions with the published totals. Arithmetic uses 10⁻¹² relative agreement, over 4,000 binary64 epsilons to allow ordering and last-bit differences, and no absolute floor for mass totals. Expected analytic box volume allows 5.01 × 10⁻⁷ mm³ for the six-decimal B-Rep field. These are numerical allowances only. A single missing density preserves null mass on that row and on the assembly. The known subtotal may be zero. No estimate is inserted. Five overlapping plates across three grades produced 180,000 mm³, known subtotal 0.9072 kg and unknown total. Supplying the last density on revision 2 invalidated the prior bill and yielded 1.1772 kg on recompute.

**Cost.** [Benchmark](../../../tests/core_engineering/measure_integrity.py) at `b5f8ecc8f` with unchanged CAD code, Python 3.12, single OpenBLAS thread. These are separate warm medians, eleven validations and three complete handlers. The final column includes report validation. The extra document-bound BOM check is timed separately. No HTTP, JSON serialization or cold-start time is included.

| Patterned boxes | BOM and source, ms | Complete report validation, ms | Assembly handler, ms |
|---:|---:|---:|---:|
| 1 | 0.0249 | 0.2015 | 4.0350 |
| 100 | 0.2802 | 4.7024 | 23.3721 |
| 1,000 | 2.6218 | 46.7286 | 209.3583 |

At 1,000 boxes the complete check costs about 22% of the measured handler time. Geometry hashes for shared pattern definitions and exact source observations are reused only within a request. History verification does not rerun the solid kernel. Complex geometry can still be wrong if source, measurements and arithmetic all agree on a wrong model.

## 2 · Additional defect register and boundaries

Unless stated otherwise these are high-severity engineering correctness issues. [Measurements](../../../tests/test_measurement_integrity.py), [telemetry](../../../ai_service/tests/test_telemetry_integrity.py) and [native checks](../../../tests/core_engineering/native/physics.hpp) use synthetic fault injection. Commit `0aec3b4cd` captured eight failing CAD tests and seven telemetry failures. Later challenges are distinguished below.

| Owner and case | Before | After and negative control |
|---|---|---|
| CAD · scalar volume and mass | A positive 1 mm³ or 80 kg could be published for the box as a standalone measurement. | Check dimensions, multiplicity, density and unit conversion against analytical boxes on publish and digestless read. Other geometries need a known density for mass, with method-specific validation at source. |
| CAD · bounds and envelopes | Ordered extrema passed despite wrong reported size, diagonal or center. | Recompute each present field. Check finite ordered mm endpoints and box measurement dimensions and area. Relative comparison plus up to 1.51 last places on size accounts for independent rounding of both endpoints and result. |
| CAD · center, tensor and provenance | Out-of-body centers, changed units, bad kernel/method pairs and impossible inertia could be served. | Require a declared measurement frame and method, positive volume, area and eligible mass. Check centroid in bounds, symmetry, positive semidefiniteness and triangle inequalities in kg m². A centered box also requires the analytical diagonal m(b²+c²)/12. Tensor roundoff allowance is 1.51 × 10⁻¹² kg m² plus scale error for three rounded entries per row. |
| Assembly · aggregation | Corrupt membership, system center, inertia and envelope passed. Repeated labels could make density assignment ambiguous. | Verify item-to-row map, IDs, labels, masses, world envelope, weighted centroid and parallel-axis sum with offsets converted to m. Require unique override targets. A partial assembly cannot assert a complete center or tensor. |
| CAD · stale completion and summary | A concurrent edit during measurement could return the old report. A summary could reopen as current after changing its mass. | Recheck revision at completion, return 409 on conflict. Check summaries before write and on reopen, retain stale evidence. Legacy flat schema-2 scalars use their original precision. |
| CAD · contact | Generic result shape allowed inconsistent clash or pair counts and partial errors. | Completed records require no reported failures, valid indices, declared units and consistent flags and counts. The kernel can prune distant pairs outside the search span. Diagnostic partial information may still be shown by the producer. Pair checks cannot certify continuous clearance. |
| HTTP telemetry · binding | Conflicting assets or units and Boolean or string readings were admitted. | Wrong asset or changed unit gives 409. Reject nonfinite and nonnumeric samples, negative K or uncertainty and inverted thresholds. An unlabelled stream cannot acquire units retroactively. |
| HTTP telemetry · chronology | Zero timestamp could be replaced by arrival time. Late arrival moved the current time backward. Windows and statistics used the wrong samples. | Retain zero, order by event time with stable ties, support one-sided ranges and reject reversed ones. With samples at 20, 21 and 10 s the trailing five seconds include 300 and 302 K, mean 301 K. Unspecified uncertainty and one-point sample deviation stay null. |
| Native analysis · additional finding at `c68d11e60` | Missing components could look like 2.5 kg of steel. A volume floor and 7,850 kg/m³ fallback altered mass. One state generated interpolated history, fatigue life, risk and confidence. The first new probe stopped on the absent status field. | `cff93100a` exposes a uniform section estimate in SI. For 0.01 m² × 0.01 m × 2,700 kg/m³ it gives 0.27 kg. No density gives null mass in both views. A missing ID gives `not_found`. With no series or validated predictor, arrays are empty with `unavailable`, reason and null uncertainty. No physical prognosis is enabled. |
| CAD · additional cases after `c68d11e60` | A nonobject producer raised TypeError. Renamed occurrences and a compact bill combining grades X and Y at 7,700 kg/m³ both returned 201. | `958863f30` rejects all three with structured 422 before a write. |
| CAD · additional cases at `1e4280570` | A historical gear summary without generator evidence stayed current. Component centroid 1,100 mm from the origin was consumed by the aggregate. A world report declaring metres was served. | `17e8d5013` binds summaries to input fingerprints, retires unpinned gear summaries, checks exact observations once per cached measurement and reconciles the world frame, occurrence identity, geometry and transforms with source. |
| CAD · contact challenge at `f666d1a9d` | A false completion flag, foreign pair ID, 10 mm clearance contradicting the authoritative 20 mm response and inconsistent pair revision were all accepted. | `6aed197de` checks IDs, transforms, completion, revision, tolerances, source method, approximation flag, distance, overlap and classification. The optional-kernel absence case ran in a separate process. |
| Persistence · additional cases at `4bf590ff9` | Schema-zero reconstruction could discard explicit m or world coordinates, accept a Boolean revision, truncate a fractional schema, drop a required extension or admit negative density. | `3c7b4c608` checks before migration writes. All six refusals preserve source bytes. Older supported named datums remain intact. The direct store checks density on create and update too. |

The scalar test fixtures now use the actual pattern count and the accepted 0.2826 kg plate. A previous synthetic 2 kg value is explicitly refused. The stale-request assertions remain. A nonassembly BOM is tested as invalid. No previous negative expectation was removed to obtain a pass.

The [solver register](solver-integrity.md) gives before/after evidence for all 12 built-ins, including force equilibrium, motion histories, displacement, stress, modal fields, signed loads, thermal balances, flow regime and losses, electrical current and voltage, solver versions and mesh changes. The six version changes require fresh results. A digest proves byte agreement only. Field accuracy, convergence and any uncertainty estimate must be evaluated separately. Unknown measurement uncertainty remains unknown even when all consistency checks pass. Geometric tolerances and solver residuals are not confidence intervals. No instrument calibration, nonlinear contact, fatigue, manufacturing clearance, physical operation or third-party solver is qualified here.

## 3 · Research reconciliation

[Gear and sketch evidence](gear-sketch.md) covers EXP-0231 and EXP-0232. The phase rotation moved the gear center. Angular root padding accounted for the residual overlap after centering. The 20/60 projected peaks of 15.9771039597 mm² and 0.0161377748 mm² fell to zero at 64, 128 and 256 sampled phases after both repairs. The undercut-risk 20/12 control still overlaps. A successful diagnostic request may return HTTP 200 with `solved=false`. Failed iterates no longer overwrite authored geometry or become solids. Both runtimes report exact duplicate IDs. Two secondary symmetry violations still cross the Python threshold in the conflicting fixture.

[EXP-0241 and EXP-0242](solver-integrity.md) distinguish physical checks from discretization. For a 120 N/m distributed load the exact beam root stress is 11.25 MPa. Nodal equilibrium passed on the one-element mesh despite a recovered 9.375 MPa. The original 16.67% error remains visible and fails the field criterion. Optional doubling to 16 elements gives 0.065104% relative error, below the fixture's 0.1% limit. A zero reference requires an explicit absolute tolerance. Do not transfer that limit to another material, load, element or use case.

## 4 · Architecture completion

**CORE-03** was missing a safe editable design target. The [opt-in prototype](edit-integrity.md) now binds one bounded box dimension and explicit units to a host-retained revision, input digest, workflow evidence and reviewed preview. The model cannot approve, execute, undo or select its own target. A distinct authorized reviewer can apply 12 cm, changing a 20,000 mm³ block to 24,000 mm³ without moving its joints. Stale revisions, altered previews, interrupted writes and divergent snapshots fail. Undo and backup restore the former value. A production identity provider, durable approval trail and UI integration still need owners.

**PERF-01** previously took 8,909.48 ms median for a full 100,000-occurrence move. In paired single observations, full versus indexed pose commits took 6.466/0.403 ms at 100, 55.950/0.621 at 1,000, 752.136/1.071 at 10,000 and 8,996.762/5.358 at 100,000. Deep copy and validation dominated the profile. The new path shares unchanged state and invalidates two world computations for a single move. Full recomputation remains the reference. [Raw observations](edit-benchmark.json) and [the differential replay](edit-integrity.md) cover concurrency, cancellation, undo, redo, cold read and all 200,000 world values at the largest size. Dense geometry, rendering, bulk edits and durable save still require separate budgets.

### Original deliverables 1–38

The [inventory](../../engineering/core-architecture/README.md), [catalog](../../engineering/core-architecture/capabilities.json), [architecture report](../ops-core-architecture-2027/README.md), [isolated source](../../../experimental/core_engineering) and [tests](../../../tests/core_engineering) supply the original evidence. “Implemented” describes an artifact or a named path. “Prototype” means executable only within the stated boundary. “Proposed” and “owner decision” do not grant activation. The earlier independent aggregate replays have no per-deliverable attestation for this candidate. **Independent verification is pending on all 38 at this pin.**

| # | Deliverable | Current state and evidence or decision |
|---:|---|---|
| 1 | Architecture inventory | Implemented in the architecture README. The repair supplement identifies affected surfaces. |
| 2 | Dependency map | Implemented inventory and catalog. Executable graph is a prototype for selected properties. |
| 3 | Technical debt register | Implemented in inventory and domain reports. Multiple writers remain. |
| 4 | Confirmed defect register | Implemented in the original diagnostics, first repair register and this supplement. |
| 5 | Target architecture | Proposed single writer. Adoption needs owner decision. |
| 6 | Ownership matrix | Proposed domain contracts. Four paths reserved in planning, inactive. |
| 7 | Universal project schema | Prototype in project.schema.json and project.py. Unknown required semantics block editing. |
| 8 | Definitions and occurrences | Implemented V1 and native identity checks. Common authority remains a prototype. |
| 9 | Quantities and units | Implemented checks in the V1, CAD and solver paths. General quantity model prototyped. |
| 10 | Coordinate frames | Implemented native affine composition, assembly world contracts and mm/m checks. Shared host mapping pending. |
| 11 | Material properties | Implemented explicit lookup and unknown handling. Properties and adjacent revision adapter prototyped. Alias policy needs owner. |
| 12 | Geometry | Implemented specific kernel, bounds, STEP and scene repairs. Cross-kernel identity needs sidecars. |
| 13 | Assembly relationships | Implemented endpoint lifetime and contact consistency. Designed endpoints prototyped. General nonlinear assembly solution open. |
| 14 | Parametric dependencies | Prototype in dependencies.py with indexed pose updates. |
| 15 | Selective invalidation | Implemented CAD and native job guards. Project-wide dirty graph prototyped. |
| 16 | Commands and transactions | Prototype in project.py. Host adoption pending. |
| 17 | Solver adapters | Implemented registered Python checks and design adapter repairs. Common adapter in jobs.py remains a prototype. |
| 18 | Simulation lifecycle | Implemented capture, terminal and reopen checks on local jobs. Remote worker authority pending. |
| 19 | Result provenance | Implemented CAD domain stamps and checked Plan 04 inputs, outputs and versions. No universal trust service. |
| 20 | AI tools | CORE-03 prototype, one box edit under explicit grants. Owner decision on production approvals. |
| 21 | Persistence and migration | Implemented bounded existing-reader corrections. Package persistence and migration rehearsal prototyped. |
| 22 | Plugin reference | Prototype in extension.py for read-only access. Execution isolation needs a separate decision. |
| 23 | Digital twin identity | Implemented stream binding and time handling. Calibration and installation replay prototyped. Physical use withheld. |
| 24 | Manufacturing lifecycle | Prototype references for design, build and installation in twin.py. No validated service-life prediction. |
| 25 | Cross-language fixtures | Implemented V1 Python/TypeScript, native panel/disk exchange and sketch comparisons. |
| 26 | Automated validation | Implemented catalog, schema and application runners. |
| 27 | Engineering regression tests | Implemented native, UI, worker and service controls including the new failure injections. |
| 28 | Performance suite | Implemented metadata and validation timings. Representative production workloads need owner budgets. |
| 29 | Component demonstration | Working prototype in demo.py, shared plate, exact STEP and saved package. |
| 30 | Mechanical demonstration | Working gear kinematics prototype. Separate real CAD mesh projections remain sampled. |
| 31 | Decision records | Eighteen proposed decisions in decisions.md. No release approval implied. |
| 32 | Production migration plan | Proposed A–G sequence with disposable rehearsal. Activation requires explicit decision. |
| 33 | Architecture manifest | Implemented and preserved. Additive repair-manifest.json supplies current evidence. |
| 34 | Annual contribution | Implemented planning.json. Codex 1 owns all pin updates and activation. |
| 35 | Research requirements | Implemented research.json. Codex 2 owns experiment rebasing. |
| 36 | Replacement instructions | Implemented in both continuation guides. Use this repair guide for current checks. |
| 37 | Independent review instructions | Implemented replay, control cases and revision checks. Execution by an independent maintainer outstanding. |
| 38 | Readiness report | Implemented here and in the original reports. No release, device or migration qualification. |

## 5 · Migration

[Rehearsal and restore evidence](migration-rehearsal.md) covers the five historical CAD fixtures and one V1 project with stable IDs, placements, materials, worker revisions, result history and simulated telemetry. It copies sources into a private directory, reopens both project and worker evidence, tests interrupted writes and invalid identities, and restores all original inputs byte-for-byte. Missing material evidence stays missing. The experimental migration has no production startup or write target. Retain original files and job directories. Production rollout requires backup ownership, compatibility and identity decisions, representative archives and independent rehearsal of power-loss recovery.

## 6 · Reproduction and disposition

Run [the continuation procedure](CONTINUE.md). Review [the exact check record](return.json). Suites overlap and counts should not be added. The original fixed and failed cases are accessible through their pinned commits. The UI runs in Linux and headless Chromium. The live STEP and ImGui checks exercise a drilled solid and the viewport draw path. They cannot establish installed desktop, driver, physical hardware or equipment behavior. The worker tests use local inputs. Sensor memory is process-local in the HTTP bridge and legacy submissions may rely on an already registered stream ID. Physical calibration, authentication and historical retention policy are outside the synthetic evidence. Any unsupported result requires a new solve or a reviewed source, never automatic promotion.
