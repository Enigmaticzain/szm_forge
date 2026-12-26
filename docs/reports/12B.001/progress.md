# 12B.001 · Integrate execution batch 12 — reconciliation and blocked handoff

**Owner** Integration lead (this session)
**Issued base** `d460619d3b59452c34334a6e7846a3cb313b80fb` — current `origin/main`, and the common merge base of every batch-12 submission
**Issued product** **none.** `scripts/plan.py --context 12B.001` returns `"product_sha": null` and the worker context says *PREVIEW ONLY*, because `docs/reports/11B.001/return.json` is still `working` (PR #181, 47 pass / 1 fail / 2 skip). Batch 12 has never been issued a working revision.
**Verdict** `blocked`. Nothing is integrated, nothing is published, and no product file was changed by this branch.

| Command | Result |
|---|---|
| `python3 -B scripts/plan.py --check` | `Verified 252 worker assignments across 57 worker batches and 48 integration handoffs` |
| `python3 -B scripts/plan.py --context 12B.001` | `product_sha: null`, `approved_product_sha: 999b7a9d…` (owner record — never substituted) |
| `python3 -B scripts/plan.py --next` | still routes to **batch 11** (`11.001`); the dispatcher does not consider batch 12 issued |
| `python3 -B scripts/returns.py board 12 --github` | 3 of 5 workers have a submission; none has a merged return |
| `python3 -B scripts/forge_dev.py doctor` | git, g++, node, npm available; **cmake/ctest, pytest, fastapi, cadquery/OCP, MuJoCo not installed at start** |
| baseline tooling suite | `python3 -B -m unittest scripts.test_plan scripts.test_set_cycle scripts.test_agent_handoff scripts.test_repo_guard scripts.test_forge_dev` → `Ran 50 tests … OK` (32.99 s) |

Raw evidence: `evidence/` in this directory. Every claim below names the file that measured it.

## 1. Submission matrix (read from Git and GitHub, not from prose)

| ID | Owner (brief) | Submission | Actual head | Declared `status` / `tested` | Paths | Missing work |
|---|---|---|---|---|---|---|
| 12.001 | Integration engineer | [PR #182](https://github.com/Enigmaticzain/szm_forge/pull/182) — draft | `ac8349666aae15a78649d15cab36f9a150a3168c` | **no `return.json` at all** (`evidence.md` only) | 13 files: `src/Mechanical/*`, `tests/test_mechanical_library.cpp`, `docs/mechanical/PART_PORT_CONTRACT.md`, root `CMakeLists.txt` | no return; `required-return` CI job fails; two of three assigned files untouched; the day-15 catalogue-bearing path, port-incompatibility reason code and undo round trip are explicitly not implemented |
| 12.002 | Library data engineer | [PR #183](https://github.com/Enigmaticzain/szm_forge/pull/183) — ready | `c2dacbcb344e19ba4c6c63660e1148593400d4c2` | `ready`, `tested 48a16f972da8e5028d6be5ea233fbbce3ba32875` | 8 files: `cad_service/standard_parts.py`, `cad_service/main.py`, `data/knowledge/standards.json`, tests + 3 fixtures | complete and green CI, but a fail-open defect in the rights gate (§4, D12B-01) must be repaired before this can be trusted as the rights boundary |
| 12.003 | Solver infrastructure agent | **none** | — | — | — | no branch, no PR, no report anywhere on `origin` (`evidence/pr-matrix.txt`) |
| 12.004 | Library UI engineer | **none** | — | — | — | no branch, no PR, no report anywhere on `origin`; the only Workshop job in the batch, so the batch has no UI delta at all |
| 12.005 | Asset metrology engineer | [PR #184](https://github.com/Enigmaticzain/szm_forge/pull/184) — draft | `3e7ef884cf763bb6a439304c3e7afe416be1c7dc` | `blocked`, `tested 9d620061ef5c474afed4d6c60dae2a1d721b25ea` | 7 files: `ai_service/assets/qualification.py`, `tests/test_asset_qualification.py`, 4 evidence artifacts + `registration.patch` | registration targets `ai_service/assets/routes.py`, which only 11B.001 creates; `git diff --check` fails on its patch artifact; 7 MuJoCo-dependent checks cannot run; no independent reviewer |
| 11B.001 | Integration lead (batch 11) | [PR #181](https://github.com/Enigmaticzain/szm_forge/pull/181) — draft | `84ce20e0010675782e06fe41193ecc466686828d` | `working`, `tested 074d4221d86760e81a090548dc579f2dd58d30d5` | 358 files / +72 588 | **this is the publication that issues batch 12.** While it is unpublished, no 12B product exists to integrate onto |

All four heads descend directly from `d460619d3`, so the deltas are mutually independent and apply to current main without conflicts (`evidence/combined-preparation.txt`).

## 2. Independent replays I performed (not the authors' own tests)

Python 3.11.2, local `.venv` with the pins from `cad_service/requirements-test.txt` (`fastapi==0.165.2`, `numpy==2.4.6`, `shapely==2.2.0`, `trimesh==5.2.2`, `manifold3d==3.5.5`, `mapbox-earcut==2.1.0`) plus `pytest` and `httpx`. No exact B-Rep kernel, no MuJoCo, no cmake.

**12.002 — reproduced on its tested tree `48a16f9`** (`evidence/replay-12002-*.txt`)
- its own suite: `23 passed in 1.49 s`.
- my own probe, written separately: only `synthetic_allowed` reaches the pack; `synthetic_noncommercial` is excluded with *"redistribute is denied"*, `synthetic_unknown` with *"review_state is 'unreviewed'"*; `included_bytes` are byte-identical to `tests/fixtures/part_sources/synthetic_allowed.txt` (62 bytes, sha256 `8f00bec3…`) with the attribution inside the generated NOTICE; the three declared hashes equal both the inline bytes and the committed fixture bytes.
- invalidation: changed `approved_hash` → rejected (*"changed asset hash invalidates approval"*); citation-only ISO row → *"redistribute is unknown, not allowed"*, never approved; invalid SPDX `MIT AND (Apache-2.0` → diagnostic and exclusion, last good pack unchanged.
- service path: `GET /cad/part-sources?use=redistribute` 200 (15 approved catalogue records), `GET /cad/part-sources/notice` 200 (6 835 bytes, `Content-Disposition`), `POST /cad/part-sources/pack` 200, `GET /cad/part-sources?use=delete` → **422**.
- `data/knowledge/standards.json`: 6 entries, all `reviewed` with `redistribute: denied`, i.e. citations never grant redistribution — verified, not assumed.

**12.005 — reproduced on its tested tree `9d62006`** (`evidence/replay-12005-*.txt`)
- its own suite: `26 passed in 0.19 s`.
- my own closed form: 10 mm cube at 7 800 kg/m³ → `mass 0.0078000000000000014 kg`, `I_diag 1.3000000000000003e-07 kg·m²`, `V 1.0000000000000002e-06 m³`. The auditor returns exactly those values (relative error 0), the input record is unchanged, and the owned `cube_10mm.step` and its `manifest.json` dependency match their declared SHA-256.
- provider evidence is audited **separately** and its `dynamics` verdict stays ineligible — a provider eligibility flag cannot grant physics.
- failing controls, all with the input record preserved: flipped scale → `flipped_scale`, `non_rigid_scale`, every verdict `rejected`; impossible tensor → `impossible_inertia` with display/collision still `qualified`; visual+collider mass → `duplicated_visual_collider_mass`, `dynamics` rejected, mass never summed.
- persistence: the result JSON reopens in a separate process with identical values and `status: qualified`.
- `base` omitted → `review_required` with `dependency_unavailable`: the fail-closed default is real, not claimed.

**12.001 — independent build** (`evidence/provenance-12001.txt`, `evidence/combined-preparation.txt`)
- all ten ported files are **byte-identical** to the pinned PR #19 head `94dedc1a7d48…` (same repository, MIT) — the reuse claim checks out and imports no outside payload.
- standalone `g++ -std=c++20 -Wall -Wextra` build of the four sources plus `tests/test_mechanical_library.cpp` → 0 warnings, `=== 425 checks, 0 failures ===`.
- the CMake stanza resolves `nlohmann_json::nlohmann_json` from the root `FetchContent` (v3.11.3); CI's `Build C++ Engine` job passes on the head, which is the authoritative build because this sandbox has no cmake/ctest.

## 3. Combined preparation (a measurement, not a delivery)

Because no product was issued, I combined the three available deltas in a **detached throwaway worktree** at `d460619d3` — no branch was created, nothing was pushed:

- `git apply` of `git diff d460619…origin/pr/182` and `…origin/pr/184` on 12.002's tested tree: **clean** (only 7 blank context lines in 12.005's stored patch warn as trailing whitespace).
- baseline combination `caf828ccdab2fcbb285d29d7cd90b763676fcf75`: `49 passed` for the two worker suites; `19 passed` asset permissions; `13 passed, 51 subtests passed` catalogue contract; mechanical C++ `425 checks, 0 failures`.
- `git diff --check d460619d3 caf828ccd` → **exit 2**, trailing whitespace in `docs/reports/12.005/registration.patch`. The mandated combined baseline check therefore fails today.
- repaired combination `28aa83471ac7d0bcb09ab3f964cb6c9c34ae6878` (baseline + the proposed 12.002 null-evidence fix): clean-extraction replay from `git archive` → `69 passed` for the three Python suites, `13 passed, 51 subtests` catalogue contract, C++ `425 checks, 0 failures`.

These two SHAs are **local test objects**, reachable only from this session's throwaway worktree. They are reproducible from the recorded `git apply` commands, and they are not a combined product: they carry no issued base, no reviewer and no report of their own.

## 4. Defects registered by this integration

Severity, first affected ID, expected vs observed, fixture, owner and retest, per the working agreement. Shared registers (`docs/engineering/DEFECTS.md`) are owned elsewhere; the rows below are the proposal for them.

**D12B-01 · A JSON `null` license evidence still approves redistribution — Medium · 12.002**
Expected: `license_evidence` that is not a non-empty string invalidates approval (the module docstring and the author's own C3 claim say so).
Observed on `48a16f9`: `is_approved_for_use` uses `str(record.get("license_evidence", "")).strip()`, so `None` becomes the string `"None"` and passes. `{"license_evidence": null}` → approved for `redistribute` and packed; `validate_part_source` returns **no** diagnostic; an absent key, `""` and `"   "` are correctly rejected. No shipped catalogue or synthetic record currently carries `null`, so nothing is mis-distributed today — this is a latent fail-open at the rights boundary, which is exactly what 12.002 exists to close.
Reproducer: `evidence/replay-12002-independent.txt` ("null license evidence fail-open probe").
Repair: `evidence/proposed-12002-license-null.patch` (value-aware checks in both functions plus the regression `test_c3_null_license_evidence_never_approves`). Measured: the new test **fails** on the submitted file and the full suite is `24 passed` with the patch (`evidence/replay-12002-failing-control.txt`).
Owner: 12.002 library data engineer. Retest: `pytest -q tests/test_part_source_rights.py` on 12.002's branch, then the same suite in the combined product.

**D12B-02 · 12.001 has no return and does not touch its assigned path — High (integration-blocking) · 12.001**
Expected: `docs/reports/12.001/return.json` plus the day-15 catalogue-bearing insertion, the port-incompatibility reason code and an undo round trip.
Observed: no `return.json` on the head (CI `required-return` **fail**); 12 of 13 changed paths are outside the brief scope (`evidence/repo-guard.txt`); `src/Assembly/AssemblyGraph.cpp`, `new ui/src/components/MechanicalWorkspace.tsx` and `tests/test_cad_service_contract.py` are unchanged (`evidence/provenance-12001.txt`); the worker's own evidence says the app path is not implemented. The root `CMakeLists.txt` is a shared registration file — only the integrator/release owner should carry that hunk.
Owner: 12.001. Retest: PR check `required-return` plus the two independent acceptance checks of the brief on the combined product.

**D12B-03 · 12.003 and 12.004 have no submission at all — High (set cannot complete) · 12.003, 12.004**
Expected: one return each, on a branch or PR, at the issued base.
Observed: no branch, no PR and no `docs/reports/12.003|12.004/return.json` anywhere on `origin` (`evidence/pr-matrix.txt`). The batch therefore has no solver delta and no Workshop delta, so the combined product would not exercise the solver fixtures or the asset shelf at all.
Owner: batch lead must re-issue or reassign both IDs. Retest: their numbered acceptance checks plus the combined baseline.

**D12B-04 · 12.005's stored registration patch fails the combined `git diff --check` — Low–Medium · 12.005**
Expected: `git diff --check origin/main...HEAD` exits 0 for the combined revision.
Observed: exit **2**, seven trailing-space lines, all inside `docs/reports/12.005/registration.patch` (`evidence/diff-check.txt`). Stripping trailing whitespace from those blank context lines keeps the patch applicable to 11B's `routes.py` (`evidence/registration-dependency.txt`), so the repair is lossless.
Owner: 12.005. Retest: `git diff --check` on its head and on the combined product.

**D12B-05 · 12.005 registration depends on an unpublished file — Medium · 12.005 (after 11B.001)**
Expected: the auditor is registered in the asset route table of the product under test.
Observed: `ai_service/assets/routes.py` does not exist on current main; it is created by 11B.001 (PR #181). The proposal applies cleanly to that 11B head and cannot apply to main (`evidence/registration-dependency.txt`). Seven `tests/test_mjcf_scene.py` cases also need MuJoCo, which is absent (`ModuleNotFoundError: mujoco`).
Owner: 11B.001 to publish, then 12.005 to rebase the registration and finish the MuJoCo-dependent checks on a host that has the engine.

**D12B-06 · Batch 12 has no issued product — High (blocks publication) · 12B.001**
Expected: `scripts/plan.py --context 12B.001` yields the tested SHA of 11B.001.
Observed: `product_sha: null`; 11B.001 is `working` with one failed replay (11.011) and two skips (11.020, 10.004). Per the working agreement a missing SHA allows preparation only and `approved_product_sha` must never be substituted. Closing 11B.001 is the single unblocking action for this batch.

## 5. Resume plan, in order

1. **11B.001 (PR #181)** finishes 11.011's replay and the two skips, publishes `ready`, and merges. Batch 12 is then issued from its `tested` SHA — this is the only route to a real 12B product.
2. **12.002** applies `evidence/proposed-12002-license-null.patch`, reruns its suite (`24 passed`), re-stamps and keeps `ready`. Do not merge the rights boundary with D12B-01 open.
3. **12.001** adds `docs/reports/12.001/return.json`, implements the day-15 catalogue-bearing path and the incompatible-port reason code, and moves the root `CMakeLists.txt` hunk into a proposed diff for the integrator.
4. **12.005** strips the patch artifact's trailing whitespace, rebases `registration.patch` onto the published `ai_service/assets/routes.py`, and records the MuJoCo-dependent checks as `not-run` with the engine named.
5. **12.003 and 12.004** are re-issued (or reassigned) by the batch lead; without them batch 12 is not a batch.
6. Only then open `integration/batch-12-product` from the issued base, apply the reviewed deltas in the order mechanical → library/rights → UI → metrology registration, and run the combined baseline plus the affected native, Python, CAD, UI and end-to-end workflows.

```sh
# exact next safe commands (control checkout = current main with full history)
git fetch --no-tags origin main
python3 -B scripts/plan.py --check
python3 -B scripts/returns.py board 12 --github
python3 -B scripts/plan.py --context 12B.001     # expect a non-null product_sha after 11B.001 merges
python3 -B scripts/plan.py --next --live
```

## 6. What this branch changes, and rollback

Only `docs/reports/12B.001/` (this report, its `return.json` and `evidence/`). No product file, no shared registration, no branch, no PR elsewhere, no owner record. Rollback: revert the single report commit; nothing in the product depends on it.

Not run here, with reasons: root CMake configure/build (no cmake, no X11 headers; CI covers both heads), CAD-backed Playwright and the native suites (no exact kernel, no cmake), `npm ci`/`test`/`tsc`/`build` in `new ui` (no batch-12 delta touches the Workshop), MuJoCo checks (engine absent), NVIDIA/SimReady live provider access (no provider credential and out of scope for this batch).
