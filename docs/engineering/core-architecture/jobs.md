# Solver delivery and read-only extension boundary

**AUDITED** on `d460619d3b59452c34334a6e7846a3cb313b80fb`. **EXECUTABLE PROTOTYPE** in [jobs.py](../../../experimental/core_engineering/jobs.py) and [extension.py](../../../experimental/core_engineering/extension.py). No change to production endpoints, engine registrations or project formats.

## What the current readers accept

Run from the repository root with the CAD environment. The first two commands print observations, including defective behavior. They alter only temporary copies. The third checks the experimental protection and neighboring production regressions.

```sh
PYTHONPATH=. .venv-cad/bin/python -B tests/core_engineering/test_jobs.py
PYTHONPATH=.:ai_service .venv-cad/bin/python -B tests/core_engineering/test_jobs.py --http
PYTHONPATH=.:ai_service .venv-cad/bin/python -B -m pytest -q tests/core_engineering/{test_jobs,test_extension}.py tests/test_result_validity.py ai_service/tests/test_plan04_{jobs,solvers}.py
```

Both findings below are reproduced on the baseline through actual FastAPI handlers with isolated storage. They concern altered files. No spontaneous corruption was observed. The earliest affected build is unknown. The regression run passed 59 tests and 17 subtests. The bridge warned that PyTorch was absent and ezdxf could not save its optional home cache. Neither solver requires training or DXF.

### JOB-01 · High · Plan 04 worker evidence

- `ai_service/external_engine_bridge.py::plan04_job_result` → `ai_service/solvers/service.py::PhysicsSimulationService.get_result` → `ai_service/solvers/jobs.py::JobManager.get_result` → `contracts.py::SolverResult.from_dict`.
- Submit the beam below. After the successful worker commit, set `result.json` outputs to an empty object and quality.converged to false. Leave provenance unchanged. Request the result at the matching revision.
- Expected a failed read with no usable output. Observed HTTP 200 and `ok=true`. The read compares the stored input digest against the request and optionally checks revision. It does not repeat the registry's output field and convergence checks. A downstream report could treat incomplete work as evidence.
- The isolated `_extract` checks the raw output against the descriptor, worker identity, normalized inputs, units, convergence, conservation and a model-specific scalar check. Replay `test_worker_failures_do_not_publish` and `test_beam_worker_cannot_supply_unchecked_scalar`.
- Before scheduling shared result retrieval or cross-session reuse, have the solver owner validate the raw envelope before coercion in the production reader, bind result integrity to the terminal worker commit, and classify unverifiable historical artifacts as read-only. Preserve old bytes. Repeat the HTTP probe expecting a structured refusal and replay existing Plan 04 tests.

### JOB-02 · High · CAD measurement validity

- `cad_service/main.py::recompute_document_result_route` calls `DocumentStore.begin_result_request`, computes `_derived_value`, publishes through `publish_result_request` and cancels the token on exit. `document_derived_results_route` calls `cad_service/documents.py::get_derived_results` and `cad_service/result_validity.py::result_is_current`.
- Recompute volume on a 100 × 20 × 10 mm box. Replace the resulting record's value in the isolated document with JSON null. Reopen with GET derived.
- Expected invalid volume and required recomputation. Observed 20,000 mm³ before mutation, HTTP 200 with null, `valid=true`, `recompute_required=false` after. `result_stale_reason` checks JSON shape and input provenance. Null passes its generic JSON test. This can suppress recomputation for a missing measurement.
- The prototype checks the typed worker scalar before CAD publication and checks the output digest on cache reads. Replay `test_cache_is_selective_and_detached` and the null case in `test_worker_failures_do_not_publish`. Production data remains affected.
- Before scheduling AI or manufacturing consumers, have the CAD owner insert per-kind value, unit and range checks at both production boundaries. Preserve unknown historical representations and mark unsupported values stale during additive migration. Repeat the HTTP probe expecting `valid=false` and `recompute_required=true`, then replay all historical schema cases in `tests/test_result_validity.py`.

## Executable adapter

Use one `Jobs` context per private queue directory. Omitting a directory creates a temporary one. It accepts one CAD document ID as the project key for this example. Multi-document adoption needs the project's stable document mapping. The owner supplies an atomic document snapshot at each boundary. For delayed delivery pass a callable returning the latest committed document after waiting. The owner must serialize edits and final attachment in production.

```python
from experimental.core_engineering.jobs import Cantilever, Jobs, box

doc = box("fixture", 1, [100, 20, 10])
doc.update(material_id="fixture", material_properties={
    "source": "synthetic", "youngs_modulus_pa": 2e11, "poisson_ratio": 0.3,
})
case = Cantilever(10, 0, 8, "mesh-1")
with Jobs() as jobs:
    job_id = jobs.start(doc, case)
    delivery = jobs.complete(job_id, lambda: doc, case)
    assert delivery["state"] == "completed"
    print(jobs.current(doc, case)["value"])
```

- The host calls `capabilities()` for the two supported descriptors, including method, version, fields and applicability. Omitting the case requests analytical volume. A case selects the existing `beam.cantilever.fe_static` solver. Missing stiffness, load units inconsistent with the API, unsupported cases and invalid boxes fail before publication. No default alloy. The beam uses explicit synthetic elastic properties in a temporary CAD projection. A persisted CAD density snapshot alone cannot supply them.
- The project keeps the document. The worker sees a detached SI projection with a content identity, validated through `SolverRegistry`. `JobManager` owns atomic requests, resource estimates, cancellation, worker status and restart recovery. Its default pool supports at most two threads. The adapter stores a separate delivery journal in the private worker directory. Each record carries the CAD geometry and material fingerprints as content revisions, input revision, mesh identity, solver version, numerical settings, UTC times, lifecycle log, and on successful computation worker wall time, quality, output ID and provenance. CPU and RAM estimates are estimates. Worker peak RAM was not instrumented here.
- A submission creates and validates the request, then queues it. Delivery stays running until consumed. `progress` exposes actual worker progress separately. `cancel` passes through cancelling to cancelled and removes publication rights even if a worker finished first. `complete` can mark failure, timeout, supersession, invalidation or completion. Its timeout bounds waiting for delivery. It requests cooperative cancellation and cannot kill an unresponsive foreign process. Duplicate deliveries return the previous decision. A restart interrupts outstanding delivery and archives completed evidence. Explicit `archive` also removes eligibility. Jobs which fail admission raise before active-token replacement.
- The current CAD `ResultRequestRegistry` supplies session, request, document and revision checks at publication. The newest request wins within each document and kind. Older output is historical even if bytes match. `current` is the only cache query. It rechecks `result_is_current`, the projected numerical key and output digest. History contains past decisions. A bare CAD record cannot establish beam freshness because CAD knows only geometry, pose and material. Never persist the detached read as an independent authority.
- `reuse=True` permits a matching completed cache hit inside a session. Moving the document or changing density preserves intrinsic volume. Beam results additionally depend on material, local load case, solver version, uniform mesh generator, element count and mesh revision. Mesh identity changes even if scalar settings do not. Explicitly changed source revision always rejects an in-flight publication, matching the CAD policy. A new session requires recomputation. Coverage A–F is in [test_jobs.py](../../../tests/core_engineering/test_jobs.py), including a solver interrupted before the adapter journal, gated timeout, simultaneous duplicate deliveries and malformed outputs.

### Analytical check

The example clamps the root at local x = 0 and loads the free tip at x = 0.100 m with +10 N transversely. Uniform load is 0 N/m. Width is 0.020 m and bending height 0.010 m. The reference is Euler–Bernoulli small-deflection theory with rectangular inertia `I = b h³ / 12`. With synthetic E = 200 GPa the expected `P L³ / (3 E I)` is 0.000010 m. The production eight-element Hermite solver 1.0.0 returned 0.000010000000000004417 m, absolute error about 4.42 × 10⁻¹⁸ m. The fixture requires max(10⁻¹⁵ m, 10⁻⁹ relative) for this exact nodal solution. The adapter additionally enforces the existing solver's conditioning-aware bound and conservation checks from `ai_service/solvers/beam.py`. This checks a 1D idealization. It establishes neither Tet4 accuracy nor material suitability.

## Proposed integration limits

Reuse Plan 04 descriptors for other static, dynamic, contact, thermal, electrical, fluid, fatigue and learned capabilities. Refuse unsupported physics. Require geometry reference, actual mesh content and topology, material source, local frame, load, boundary and initial condition identities, tolerances, precision, runtime and solver version in each applicable projection. A native Tet4 port needs nodes, ordered connectivity, constraints and nodal load fingerprints. The uniform-beam generator key cannot represent arbitrary meshes.

Keep the same immutable input and terminal evidence protocol for an eventual isolated process, approved local service or separately approved remote CPU/GPU worker. Discover backend, precision, resource limits and cancellation guarantees before dispatch. Do not silently switch engines. Production multi-process delivery requires a durable transactional token shared with the project writer, versioned artifact reads and bounded retention. Roll back by disabling the adapter and reading unchanged production formats.

For coupling, a proposed exchange declares producer, consumer, quantity, direction, source and destination frame, unit conversion, spatial map, time origin, interval, interpolation, residual norm, tolerance and iteration limit. For example, electrical losses in W feed a thermal domain. Temperature in K returns to the electrical material model only in a declared feedback iteration. Bind every exchange to both input snapshots and the synchronization step. Reject missing mappings, incompatible units or non-converged steps. No coupled solution was executed.

## Read-only reference extension

The native `src/Core/ExternalEngineManager.hpp` has engine registration and lifecycle calls including a generic command string. The experiment leaves that interface unchanged. `Extensions` accepts only the built-in `forge.box-diagonal` 1.0.0 for the 0.2.1 application version declared in CMake. The host supplies `read:box-dimensions`, `part.v1` and `geometry.dimensions_mm`. The descriptor declares I/O, resource, lifecycle and license status. No redistribution license is inferred.

The host validates the real V1 part contract, resolves one definition and passes only three positive dimensions to the calculation. A diagonal is read-only and tied to shape revision. [test_extension.py](../../../tests/core_engineering/test_extension.py) compares the shared fixture against √18,100 mm, exercises discovery, version and dependency refusal, injects non-finite execution output and disables the extension without changing any project field. The in-process capability list is for reviewed built-ins. It does not sandbox foreign code. Refuse untrusted code until there is an independently reviewed isolated runtime, scoped data exchange, resource enforcement, compatibility checks and licensing review.
