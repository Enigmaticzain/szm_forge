# 1.017 · Verify rejected measurement leaves stored bytes unchanged

- **Job ID:** `1.017` (Set 1 · technical evidence for `2.002`, covering **F15**)
- **Owner:** Persistence reviewer
- **Scope:** `handoff/1.017/` (`persistence.py`, `report.md` only)
- **Verdict:** **PASS for the isolated persistence check on PR #51 (`0b4b565df`) under the `manifold` mesh-only backend.** For a schema-v3 open sketch document (`closed=False`), PR #51 returns a named HTTP `422`, leaves every saved `*.json` file byte-identical across measurement/extrusion/mesh attempts and fresh-store reopen, writes no `derived_results` or `derived_mesh` cache stamp, and preserves and measures a separate valid closed document (`18000.0 mm³`, `0.018 kg`). On the comparison product PR #48 (`86967f4b9`), **F15 reproduces**: measurement and mesh export both return `200 OK`, fabricate `18000.0 mm³`, stamp `derived_results`/`derived_mesh` as `current`, and mutate the stored JSON bytes. One additional persistence nuance is documented on PR #51 for raw schema-v2 files (see §6). This is isolated diagnostic evidence only; it does **not** certify `2.002`, merge either PR, or approve any product change.

---

## 1. Revisions, worktrees, and drift check

All experiments ran in detached worktrees outside the active checkout so `arena/5bb794b8-szm-forge`, PR #48, and PR #51 remained untouched.

| Ref | Branch | Pinned SHA | Fetched head SHA | Drift | Worktree |
| --- | --- | --- | --- | --- | --- |
| `origin/main` (plan control) | `main` | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | None | `/home/user/szm_forge` (`arena/5bb794b8-szm-forge`) |
| PR [#51](https://github.com/Enigmaticzain/szm_forge/pull/51) (`refs/pull/51/head`) | `fix/f15-review-prototype-2026-12-14` | `0b4b565dff9994015572c969d137a73005969695` | `0b4b565dff9994015572c969d137a73005969695` | None | `/tmp/szm-pr51` (detached) |
| PR [#48](https://github.com/Enigmaticzain/szm_forge/pull/48) (`refs/pull/48/head`) | `fix/sketch-profile-closure-2026-12-13` | `86967f4b900bfefca1635a841a4810d6dd13e23f` | `86967f4b900bfefca1635a841a4810d6dd13e23f` | None | `/tmp/szm-pr48` (detached) |

- **PR #51 diff vs PR #48** (2 files):
  - `cad_service/main.py` (`+9 / -2`): adds `_require_closed_profile(profile: SketchSpec)` raising `HTTPException(422, "open sketch perimeter: close the profile before extrusion")`, calls it in `_build_mesh` (mesh path), `_validate_extrusion` (replaces inline check), and `_cq_build` (exact B-Rep path).
  - `tests/test_open_sketch_mass.py` (`+58`): 6 pytest tests covering open `sketch`/`translate`/`assembly`, closed control, and saved-drawing non-mutation.
- Local workspace note: `handoff/1.008/` was already present as untracked files from the prior turn and was left untouched.

---

## 2. Exact inputs, checksums, and environment

| File | SHA-256 |
| --- | --- |
| `handoff/1.017/persistence.py` (this handoff) | `ac56b97adf32049ea13e0b1b9bbd13e3d8cc04d69748cb688bb0cc29e1f956e3` |
| PR #51 `cad_service/main.py` | `e98cd0f7c36dd5607a34366662716bbd80030b5feb1c030127a07e59306ae3b4` |
| PR #48 `cad_service/main.py` | `118a6e0f6ecc7f0849e3a153567932a8442b80ab32c21f24a6e9a367f42997a9` |
| PR #51 `cad_service/documents.py` | `c9a8f69a0ec4e4fc88a19d3f711f464c32645484c7766ac723ce00dd8814465e` |
| PR #51 `tests/test_open_sketch_mass.py` | `14c4da4fbaec49b9e42dec786a4bff388a123af64ef5afe4fc2fc33f6bbbb3c6` |

### Seeded temporary-store inputs (`handoff/1.017/persistence.py`)

- **Legacy open drawing** (`closed=False`, `density_kg_m3=None`, `material_id=None`, schema v3 via `DocumentStore.create`):
  ```json
  {"kind":"sketch","points":[[0,0],[100,0],[100,60]],"height":6,"closed":false}
  ```
- **Separate valid closed drawing (passing control)** (`closed=True`, `density_kg_m3=1000.0`, `material_id=None`, schema v3 via `DocumentStore.create`):
  ```json
  {"kind":"sketch","points":[[0,0],[100,0],[100,60]],"height":6,"closed":true}
  ```
  Analytic volume: `100 × 60 × 6 / 2 = 18000.0 mm³` (tol `1e-4 mm³`); analytic mass at `1000.0 kg/m³`: `0.018 kg` (tol `1e-6 kg`).
- **Diagnostic schema-v2 open JSON file:** raw `schema_version: 2` JSON (`551` bytes, omitting `unit` and `coordinate_frame`) written directly to a separate temporary directory to observe `DocumentStore._read_path()` migration behavior.
- **Additional stateless F15 specs (`POST /cad/mass-properties`):** `sketch`, `translate (z=3)`, `assembly` (1 item), `assembly` (2 items, `x=120`), and `boolean cut` (box `120×80×10 mm` minus open triangle).

### Environment

- **Host:** Linux, 2 CPUs, 3.8 GiB RAM, 5.1 GiB free disk on `/`.
- **Python:** `3.11.2`; isolated venv `/tmp/szm-cad-venv` (not added to repo dependencies):
  - Installed from `cad_service/requirements-mesh.txt` + `httpx2==2.18.1` + `pytest==9.2.0`:
    `fastapi==0.165.2`, `starlette==1.10.0`, `manifold3d==3.5.5`, `numpy==2.4.6`, `shapely==2.2.0`, `trimesh==5.2.2`, `mapbox-earcut==2.1.0`, `uvicorn==0.55.0`, `httpx2==2.18.1`, `pytest==9.2.0`.
  - Active CAD backend: `manifold` (`step_capable: false`; `cadquery` / OCP intentionally absent in mesh-only runtime).
  - Note: `scipy==1.18.1` (pinned in `cad_service/requirements-mesh-test.txt`) requires Python `>=3.12` and is not installable on Python `3.11.2`; it is not required by `persistence.py` or `tests/test_open_sketch_mass.py`.

---

## 3. Commands and exit codes

All commands executed from `/home/user/szm_forge` unless shown in a subshell.

| # | Command | Expected | Exit code | Result |
| --- | --- | --- | --- | --- |
| 1 | `(cd /tmp/szm-pr51 && PYTHONPATH=/tmp/szm-pr51 /tmp/szm-cad-venv/bin/pytest -v tests/test_open_sketch_mass.py)` | 6/6 pass | `0` | `6 passed in 0.97s` |
| 2 | `(cd /tmp/szm-pr48 && PYTHONPATH=/tmp/szm-pr48 /tmp/szm-cad-venv/bin/pytest -v /tmp/szm-pr51/tests/test_open_sketch_mass.py)` | Baseline F15 failure | `1` | `5 failed, 1 passed in 0.62s` (closed control passed; all 5 open cases returned `200 OK`) |
| 3 | `/tmp/szm-cad-venv/bin/python handoff/1.017/persistence.py --repo /tmp/szm-pr51 --json /tmp/szm-1017-pr51.json` | 28/28 pass | `0` | `PASS` (`28/28`) |
| 4 | `/tmp/szm-cad-venv/bin/python handoff/1.017/persistence.py --repo /tmp/szm-pr48 --json /tmp/szm-1017-pr48.json` | Meaningful F15 failure | `1` | `FAIL` (`12 passed, 16 failed`) |
| 5 | `/usr/bin/python3 -m py_compile handoff/1.017/persistence.py` | Syntax valid | `0` | `PY_COMPILE_OK` |

---

## 4. Expected vs measured results (with units)

### Primary persistence matrix (`handoff/1.017/persistence.py`)

| Check | Expected | PR #51 (`0b4b565df`) | PR #48 (`86967f4b9`, F15 baseline) |
| --- | --- | --- | --- |
| `POST /cad/documents/{open}/extrusion` (`expected_revision=1, thickness=6`) | HTTP `422`, no `volume_mm3`/`mass_kg`, bytes unchanged | **`422`** (`"open sketch perimeter: close the profile before extrusion"`), bytes unchanged (**PASS**) | `422`, bytes unchanged (PASS — confirms pre-F15 route mismatch) |
| `POST /cad/documents/{open}/mass-properties?expected_revision=1` | Named HTTP `422` (`error=geometry_build_failed`, `document_id`, `expected_revision`, `"open sketch perimeter"`), no `volume_mm3`/`mass_kg` | **`422`**, named `document_id=5d0f3540-90ac-457a-8b95-247e218ed2d6`, `expected_revision=1`, `error=geometry_build_failed`, `"open sketch perimeter: close the profile before extrusion"` (**PASS**) | **`200 OK`**, fabricated **`18000.0 mm³`**, stamped `derived_results.state="current"`, `source_revision=1` (**FAIL — F15**) |
| Open JSON file snapshot after measurement attempt | Byte-identical (`bytes` + `sha256`) | `976 B` / `55bb68ac…c156` → **`976 B` / `55bb68ac…c156`** (**PASS**) | `976 B` / `413f9be0…6ab5` → **`1507 B` / `b9979851…6e15`** (**FAIL**) |
| Valid JSON file snapshot after open measurement attempt | Byte-identical (`bytes` + `sha256`) | `984 B` / `e14b6960…5f35` → **`984 B` / `e14b6960…5f35`** (**PASS**) | `984 B` / `a41e255e…a6da` → `984 B` / `a41e255e…a6da` (PASS) |
| `*.tmp` debris in store | `[]` (0 files) | `[]` (**PASS**) | `[]` (PASS) |
| `POST /cad/documents/{open}/mesh?expected_revision=1` | HTTP `422`, bytes unchanged | **`422`** (`"open sketch perimeter: close the profile before extrusion"`), bytes unchanged (**PASS**) | **`200 OK`** (binary STL returned), stamped `derived_mesh.state="current"`, mutated JSON `1507 B` → **`1498 B` / `690b90d0…7b35`** (**FAIL**) |
| Reopen via fresh `DocumentStore(store_dir)` — `open` doc | `revision=1`, `closed=False`, `derived_results={state:"not_measured", source_revision:null}` (no `summary`), `derived_mesh={state:"not_generated", source_revision:null}`, bytes unchanged | All exact (**PASS**) | `derived_results.state="current"`, `source_revision=1`, `has_summary=True`, `derived_mesh.state="current"`, `source_revision=1` (**FAIL**) |
| Reopen via fresh `DocumentStore(store_dir)` — `valid` doc | `revision=1`, `closed=True`, `derived_results.state="not_measured"` | All exact (**PASS**) | All exact (PASS) |
| Passing control: `POST /cad/documents/{valid}/mass-properties?expected_revision=1` | HTTP `200`, `18000.0 mm³` (±`1e-4`), `0.018 kg` (±`1e-6`), `derived_results.state="current"`, `source_revision=1`, `open` JSON still unchanged | **`200`**, **`18000.0 mm³`**, **`0.018 kg`**, `valid` JSON `984 → 1531 B`, `open` JSON still **`976 B` / `55bb68ac…c156`** (**PASS**) | `200`, `18000.0 mm³`, `0.018 kg`, `valid` JSON `984 → 1531 B`; `open` JSON already mutated at `1498 B` (**FAIL** on open preservation) |
| `POST /cad/documents` (`validate_geometry=True`, open triangle) | HTTP `422`, `0` JSON files written | **`422`**, **`0` files** (**PASS**) | **`201`**, **`1` file written** (**FAIL**) |
| Stateless `POST /cad/mass-properties` (`sketch`, `translate`, `assembly_1`, `assembly_2`, `boolean_cut`) | All 5 return HTTP `422`, no `volume_mm3`/`mass_kg` | **All 5 → `422`** (**PASS**) | **All 5 → `200 OK`**: `18000.0`, `18000.0`, `18000.0`, `36000.0`, `90600.0 mm³` (**FAIL**) |

- **Non-JSON store entries:** `.cad-doc-<uuid>.lock` advisory lock files (2 files, one per document) are created by `_DocumentLock.acquire()` during read/write cycles on both PRs. No `*.tmp` files remain.
- **Exact named `422` body observed on PR #51 (`/cad/documents/{open}/mass-properties?expected_revision=1`):**
  ```json
  {
    "error": "geometry_build_failed",
    "message": "kernel rejected the definition: open sketch perimeter: close the profile before extrusion",
    "document_id": "5d0f3540-90ac-457a-8b95-247e218ed2d6",
    "expected_revision": 1,
    "current_revision": null,
    "note": "The definition was rejected before writing; the last valid revision is unchanged on disk."
  }
  ```

### Full PR #51 JSON snapshot SHA-256 trail

| Step | `5d0f3540-90ac-457a-8b95-247e218ed2d6.json` (`open`) | `61c7b11b-9cd4-4660-8da7-e920dce976a9.json` (`valid`) |
| --- | --- | --- |
| Initial seed | `976 B` · `55bb68ac12e26ee7c1708e1872ceb30ef31f95053e5372c802dad767c4dcc156` | `984 B` · `e14b6960a2bf9cc764f9831f6b3e2b8de20d334107c741be9b8a9657bc415f35` |
| After `/extrusion` (`422`) | Identical | Identical |
| After `/mass-properties` (`422`) | Identical | Identical |
| After `/mesh` (`422`) | Identical | Identical |
| After fresh-store reopen | Identical | Identical |
| After valid control `/mass-properties` (`200`) | Identical | `1531 B` · `7848bd499811d771d99fe8b48ebad45fc208d758e372a17116e821a99f2aa6d5` |

### Additional diagnostic: raw schema-v2 legacy open document

When a pre-v3 (`schema_version: 2`, `551 B`, missing `unit`/`coordinate_frame`) open JSON file is seeded directly on disk and measured via `POST /cad/documents/{id}/mass-properties?expected_revision=1`:
- On **PR #51**: HTTP **`422`**, `derived_results` remains `{"state": "not_measured", "source_revision": null, "authority": "derived_measurement"}` (no cache stamp), **but the file bytes DO change**: `551 B` (`adb1be86f03c883372ad2cdc3b95af5f5d75ba84701f842b604d600b0e028ae9`) → `601 B` (`51bdefa7e87e9ef90428639797ce8b2fe46c598dd3f1182549871f71568be36b`), `schema_version: 2 → 3`. Cause: `DocumentStore._read_path()` (`cad_service/documents.py:355-363`) eagerly migrates schema v0/v1/v2 → v3 and calls `self._write(document)` on read before the route validates geometry.
- On **PR #48**: HTTP **`200 OK`**, `18000.0 mm³`, `551 B` (`078be98b300099d283947e41ab084afdc84e9c614c13ed41ec081ceda3d045ac`) → `1132 B` (`097212eb9160de70441c1e2ad291e3fd158eadcd03a36f7ede885f13109bdcc2`) — both migrated to v3 **and** stamped `derived_results.state = "current"`.

---

## 5. Unavailable checks and limitations

- **Exact OpenCascade/CadQuery B-Rep runtime (`cadquery` / `OCP`):** not installed in this sandbox (`step_capable: false`). PR #51 adds `_require_closed_profile(spec)` inside `_cq_build` (`cad_service/main.py:2057`), which was inspected statically only and **not** executed here.
- **`scipy==1.18.1` (`cad_service/requirements-mesh-test.txt`):** requires Python `>=3.12`; unavailable on Python `3.11.2`.
- **Multi-process lock contention (`uvicorn --workers 2`), native C++ (`cmake`/`ctest`), FEA/circuit solvers (`ccx`/`ngspice`), and UI/browser tests:** not run / unavailable in this sandbox.
- **Note on `persistence.py` scope:** verifies schema-v3 open documents (matching `tests/test_open_sketch_mass.py`) plus the schema-v2 diagnostic above; does not cover `schema_version: 0` or `1`, filesystem permission failures, or disk-full interruptions.
- **What this does not certify:** exact-kernel F15 behavior, `1.016`/`1.018`/`1.019`/`1.020`, or combined `2.002` acceptance.

---

## 6. Findings and notes for `2.002` integration (no edits made here)

1. **PR #51 closes F15 on the `manifold` backend** across `/cad/mass-properties`, `/cad/documents/{id}/mass-properties`, `/cad/documents/{id}/extrusion`, `/cad/documents/{id}/mesh`, and `/cad/documents` (`validate_geometry=True`), leaving schema-v3 open documents byte-identical and preserving sibling valid documents.
2. **Read-time migration caveat on schema `< 3` files:** `DocumentStore._read_path()` persists schema v0/v1/v2 → v3 upgrades during read-only/rejected measurement calls. For `2.002`, either confirm read-time schema migration is acceptable (distinct from measurement caching) or defer migration persistence to explicit writes if raw legacy bytes must remain untouched on rejected calls.
3. **Minor API detail:** `document_measurement_route` (`cad_service/main.py:1744`) calls `_geometry_failure_detail(document_id, expected_revision, ...)` without passing `current_revision=document["revision"]`, leaving `current_revision: null` in the `422` response body.
4. No changes were made to `main`, PR #48, PR #51, `handoff/1.008/`, `agent_plans/`, or `agent_plans/record.json`.
