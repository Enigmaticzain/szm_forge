# 16.001 — switchable lightweight/detailed geometry (DRAFT)

**Status: PARTIAL, UNVERIFIED FOR INTEGRATION, NOT ON `main`.**
This is an evidence handoff, not an acceptance record, approval, or integration claim.

## Identity, authority, and scope

| Item | Value |
|---|---|
| Branch | `arena/cf83f0ba-szm-forge` |
| Base / current HEAD | `46b2c62d51a19dc8f685f383682791225db6dc41` |
| Tracked worker source diff SHA-256 | `3e439780529e2c1f3450cd70d1a56f9ec2afccb1ffe0dbd9ab1572fbeed66ba4` |
| Tracked disposable combined source diff SHA-256 | `ea91c931a5b99131cf0c5c193bb1752ac49fa3f78b61454e243e01d998052a91` |
| Worker tracked edits | `cad_service/standard_parts.py`, `cad_service/documents.py`, `webui/src/components/CadWorkbench.tsx` |
| New worker regression | `tests/test_standard_part_display_cache.py` |
| Read-only overlapping worker paths | `cad_service/main.py`, `cad_service/assembly_report.py` |
| Independent reviewer / integration | Not run; no authorization or issued product SHA was available |

The plan tool returned a preview with a null product SHA. No commit, push, PR, acceptance-record update, self-review, or merge was performed. The combined worktree is a detached disposable replay at the same base, with the proposed hunks applied only there.

### Worker implementation

- Adds a bounded, process-local standard-part mesh LRU. Keys contain the authored family revision, display representation, and builder version; occurrence IDs and transforms are deliberately not cache keys. Cached meshes and metadata are copied on return.
- Adds recursive family identity and display labels. Simplified and helical views of one definition share a family revision while retaining distinct derived-mesh keys. Nested assemblies can be labeled `mixed` rather than attributed to the first item. Washers and bolts/SHCS with `thread="none"` report `mesh_native` and share a display-independent cache entry because their geometry has no display-dependent thread.
- Declares display-fixture tolerances: major diameter **0.02 mm**, pitch **0.01 mm**. These are not manufactured-thread or ISO tolerance-class limits.
- Adds explicit lightweight/helical controls, an authored-versus-derived spec split, Three.js `InstancedMesh` previews, a bounded browser STL buffer cache (16 entries / 64 MiB), and telemetry for representation, family, cache, counts, and timings. The frontend applies display choices only to threaded definitions, matching the backend's washer/unthreaded-fastener behavior.
- Uses `/cad/assembly-report` for ordinary instanced assemblies instead of the former whole-assembly mass-properties call. Saved document revision sources are retained when the authored assembly is unchanged; derived previews do not stamp a document mesh.
- Mesh/STEP download requests explicitly use the detailed helical spec. Capability checks also use that detailed spec.
- `DocumentStore.mark_mesh_current` accepts an optional representation label, retains an existing label for old callers, and never promotes a display mesh to FEA/exact authority.

### Proposed overlapping hunks — not applied to the worker

| Proposed file | SHA-256 | Purpose |
|---|---|---|
| `proposed/assembly-report-family-identity.diff` | `3967813b3abdd5293f245fe2e83642d00c3eb3bb6bcb3438cf7eace33c40c5b7` | Stable family/BOM revisions; representation-partitioned measurement cache, including nested display choices |
| `proposed/service-export-representation.diff` | `c28b30ebb1543738b05b43c53cb2e9ce3e6d9b2c46af3d9129da20126158a72e` | Additive family/display headers and representation-aware document mesh stamps |

Both patches passed `git apply --check` against the base and were replayed in `$COMBINED`. The worker's `main.py` and `assembly_report.py` remain unchanged.

## Fixture and runtime

- **M8 rod:** `threaded_rod`, `size=M8`, length 10 mm, single-start ISO profile, 16 samples per turn and a 64-sided core. Right and left hands are separate exports.
- **Display tolerances:** major diameter 0.02 mm; pitch 0.01 mm; scope is “triangulated display fixture only; not a manufactured tolerance class.”
- **100-occurrence assembly:** two authored M8 rod definitions, lengths 10 and 12 mm, 50 copies each. Rod A uses a linear pattern `(dx=12, dy=1, dz=0.5)`; rod B uses a polar pattern `(radius=75 mm, start=15°)`. Density is 7850 kg/m³. Selected records are `rod-a#1`, `rod-a#50`, `rod-b#1`, and `rod-b#50`.
- **Runtime:** Linux x86_64, CPython 3.11.2, trimesh 5.2.2, NumPy 2.4.6, manifold3d import available (module has no `__version__`). The selected kernel is `manifold`; `step_capable=false`. CadQuery/OCP import fails with `ImportError: libGL.so.1: cannot open shared object file: No such file or directory`. The repository's qualified runtime note calls for Python 3.12; this host run is not that qualified exact-B-Rep run.
- **Cache limits:** standard-part LRU 67,108,864 bytes total, 8,388,608 bytes/entry, 128 entries; export cache 67,108,864 bytes total and 8,388,608 bytes/entry. Browser preview cache is bounded at 16 entries / 67,108,864 bytes.

## Commands and final checks

Set `VENV` to the local Python environment, `COMBINED` to a disposable combined worktree, `TMPDIR` to a writable scratch directory, and `REPLAY` to this report's `replay.py` path before running the commands below. Dependencies were restored with `npm ci --ignore-scripts --no-audit --no-fund` and a fresh local virtual environment (`VENV`) using `cad_service/requirements.txt`, `pytest`, `scipy`, and `httpx2`. Earlier missing dependency errors were environmental, not product test failures.

```sh
# Worker scoped regressions: 40 passed, 5 subtests passed
PYTHONPATH=. "$VENV/bin/python" -B -m pytest \
  tests/test_standard_part_display_cache.py \
  tests/test_cad_document_persistence.py \
  tests/test_cad_document_recovery.py \
  tests/test_cad_document_schema_migration.py -q

# Original targeted baseline: 39 passed, 320 subtests passed
PYTHONPATH=. "$VENV/bin/python" -B -m pytest \
  tests/test_cad_thread_contract.py tests/test_thread_section.py \
  tests/test_cad_catalog_contract.py -q

# Frontend: TypeScript and production build passed; catalog: 9 passed
cd webui
npx tsc --noEmit
npm run build
npm run test:catalog

# Frontend occurrence/identity replay: all assertions passed
cd ..
webui/node_modules/.bin/esbuild docs/reports/16.001/frontend_replay.ts \
  --bundle --platform=node --format=esm --packages=external \
  --outfile=webui/.16.001-frontend-replay.mjs
node webui/.16.001-frontend-replay.mjs
rm -f webui/.16.001-frontend-replay.mjs
```

Frontend replay output:

```json
{"occurrences":100,"uniqueIds":100,"idsAndTransformsPreserved":true,"authoredDisplayUnchanged":true,"backendPatternDefaults":true,"fallbackIdsMatchService":true,"mixedDisplayNormalized":true,"detailedExportSpec":true,"nonThreadedDisplayIgnored":true}
```

Combined disposable replay (after applying both proposed hunks):

```sh
cd "$COMBINED"
PYTHONPATH="$COMBINED" "$VENV/bin/python" -B -m pytest \
  tests/test_standard_part_display_cache.py \
  tests/test_cad_thread_contract.py tests/test_thread_section.py \
  tests/test_cad_catalog_contract.py \
  tests/test_cad_document_persistence.py tests/test_cad_document_recovery.py \
  tests/test_cad_document_schema_migration.py -q
# 79 passed, 325 subtests passed
```

The combined TypeScript, production build, and catalog checks also passed. `git diff --check` passed in the worker. The full repository test suite was not run.

Evidence generation (sequential, without concurrent test/build load):

```sh
PYTHONPATH=. "$VENV/bin/python" -B \
  docs/reports/16.001/replay.py --output "$TMPDIR/16.001-worker-sequential.json"
REPLAY="$PWD/docs/reports/16.001/replay.py"
SZM_FORGE_ROOT="$COMBINED" \
PYTHONPATH="$COMBINED" \
  "$VENV/bin/python" -B "$REPLAY" \
  --output "$TMPDIR/16.001-combined-sequential.json"
cp "$TMPDIR/16.001-worker-sequential.json" docs/reports/16.001/evidence-worker.json
cp "$TMPDIR/16.001-combined-sequential.json" docs/reports/16.001/evidence-combined.json
```

Full-precision values, per-file source hashes, response hashes, selected axes, BOM rows, and cache telemetry are in `evidence-worker.json` and `evidence-combined.json`.

## Export and M8 evidence

The detailed STL is 195,484 bytes with SHA-256 `be208e5e62ea7c6b6e5d136f17ecf8e73c23ff5259fc660acc13a0802d4ed2c8`; the simplified STL is 12,884 bytes with SHA-256 `1a54c68a825f072f371a9bb28fd99321e48f09d31e7ff3ed2a70f68a674cd7af`. A detailed → simplified → detailed request sequence returned the original detailed bytes (`detailed_bytes_unchanged_after_switch=true`), while detailed and simplified bytes differ.

| Export | Triangles | Vertices | Bytes | SHA-256 | Measured result |
|---|---:|---:|---:|---|---|
| M8 right helical | 3,908 | 1,956 | 195,484 | `be208e5e62ea7c6b6e5d136f17ecf8e73c23ff5259fc660acc13a0802d4ed2c8` | extents `[8,8,10]` mm; major 8.0 mm; pitch 1.25 mm; crest shift +0.3125 mm |
| M8 left helical | 3,908 | 1,956 | 195,484 | `a3d8a1666ff8315cfb0fc30117159655cee12d6c2cc8ef79f66e9a65cfb7d6ea` | extents `[8,8,10]` mm; major 8.0 mm; pitch 1.25 mm; crest shift −0.3125 mm |
| M8 simplified | 256 | 130 | 12,884 | `1a54c68a825f072f371a9bb28fd99321e48f09d31e7ff3ed2a70f68a674cd7af` | envelope only; not valid for the helical pitch claim |

Both helical exports are watertight with consistent winding. Left/right export hashes differ and crest-shift signs are opposite. Both meet the declared major-diameter and pitch fixture tolerances.

For both hands, STEP capability is `supported=false`; the actual STEP request returns **501**, `reason_code=mesh_native_definition`, `required_representation=exact_brep`, and `geometry_representation=mesh_native`. Thus the unsupported exact format reports its real capability. **No supported STEP/B-Rep export was available on this host, so a supported exact-STEP before/after comparison remains unrun.**

The combined assembly metadata probe additionally reports:

| Assembly display | Header label | Bytes | SHA-256 |
|---|---|---:|---|
| simplified | `simplified_envelope` | 25,684 | `48530380c2e5a885ebd8bbaa8fe079b577cb3d07ac33565d277cc90a9678cdba` |
| helical | `helical_simplified` | 428,684 | `e7ff31a3a5317c3a371515f102a71edd6a9cb6495b8de3355007aaa721a6c3cb` |
| mixed | `mixed` | 246,084 | `97cdf77925249dafd780d112c04abda77201019bd85b1b6cd3d6d638aafbb839` |

All three combined responses carry family revision `f88ee9f388cd610807b66bd8d9c5f3367eaf792c6010fdcb60424255c8408b86`; helical and simplified bytes differ. The worker-only responses have no new display/family headers because those headers are in the proposed `main.py` hunk.

## 100-occurrence identity comparison

Each tree was compared against its own simplified/helical pair; the tables are not a cross-tree byte comparison.

| Check | Worker only | Disposable combined |
|---|---|---|
| Occurrences / unique IDs | 100 / 100 | 100 / 100 |
| All occurrence IDs equal | true | true |
| All world transforms equal | true | true |
| Selected IDs, axes, and transforms equal | true | true |
| BOM quantities equal | true (two rows, quantity 50 each) | true (two rows, quantity 50 each) |
| BOM row IDs equal | **false** | **true** |
| Geometry revisions equal | **false** | **true** |

Worker-only geometry revisions are display-sensitive: helical `{7bf3a61c…, 8f57000c…}` versus simplified `{3ad52fe1…, 91ba5e0c…}` (full values are in the JSON). The combined family revisions are `54316a662a2f86c3e52645844a66fc62dcd97d9b5f15f4f7da65e4bb56aa4254` and `838f93a7ea4f42581a164f5cb4c0c093075b6925bbd9b56ec5194d8076a2a140` for the two definitions in both representations. BOM row order is row-ID sorted and is not occurrence order.

## 100-occurrence benchmark

Times are seconds, rounded to six decimals; JSON retains full precision. “Unique” counts are per distinct mesh; “scene” counts multiply by the 50 occurrences of each definition. Peak RSS is the process high-water mark for imports, export probes, and report/instancing measurements, not a per-request allocation measurement.

| Tree / representation | Cold report | Cache-hit report | Unique triangles | Scene triangles | Unique vertices | Scene vertex instances |
|---|---:|---:|---:|---:|---:|---:|
| Worker helical | 0.132660 | 0.065151 | 8,572 | 428,600 | 4,290 | 214,500 |
| Combined helical | 0.152428 | 0.075439 | 8,572 | 428,600 | 4,290 | 214,500 |
| Worker simplified | 0.039646 | 0.039380 | 512 | 25,600 | 260 | 13,000 |
| Combined simplified | 0.048511 | 0.042266 | 512 | 25,600 | 260 | 13,000 |

Detailed cold unique builds (length 10 / length 12):

- Worker: 0.031532 s / 0.036372 s; vertices 1,956 / 2,334; triangles 3,908 / 4,664.
- Combined: 0.036964 s / 0.038582 s; the same vertex and triangle counts.
- Direct detailed cache hits: worker 0.826 / 0.789 ms; combined 1.013 / 0.769 ms.
- Simplified cold builds: worker 0.000755 / 0.000687 s; combined 0.001052 / 0.000918 s. Direct simplified hits: worker 0.358 / 0.241 ms; combined 0.250 / 0.207 ms.

After the hit reports, detailed telemetry is **2 entries, 308,688 bytes, 6 hits, 2 misses**; simplified telemetry is **2 entries, 18,528 bytes, 6 hits, 2 misses**. Report-path peak RSS is **143.07 MiB worker** and **143.86 MiB combined**.

The former whole-assembly `/cad/mass-properties` diagnostic took **0.770517 s** in the worker detailed run and reached **359.76 MiB** high-water RSS; the combined detailed diagnostic took **0.791867 s** and reached **353.64 MiB**. These are diagnostic comparisons, not acceptance thresholds. The report/instancing path avoids that whole-assembly measurement allocation in the UI.

**Draft host guardrail, not an acceptance criterion:** detailed 100-occurrence cold report < 2.0 s and cache-hit report < 0.5 s, chosen with substantial margin over this host's observed approximately 0.14 s / 0.07 s. The combined run meets this draft guardrail. A reviewer must confirm or replace it; no general performance qualification is claimed.

## Deliberately failing controls

1. Passing the simplified envelope to the helical axial mesh check returns `mesh_check=null`; it cannot produce a passing 1.25 mm pitch claim.
2. Scaling the detailed mesh Z by 2.0 produces a measured pitch of **2.5 mm**, versus nominal **1.25 mm**, outside the **0.01 mm** fixture tolerance. The control is correctly rejected.
3. The frontend replay mutates neither the authored spec nor occurrence IDs/transforms; it also checks backend pattern defaults and fallback IDs.

## Failed attempts and repairs retained

- Catalogue sequences exposed an LRU eviction unpacking bug (`OrderedDict.popitem()` returned `(key, value)`, not a three-item entry). Both eviction loops now consume `(key, value)` and subtract the stored byte count. The new cache tests cover entry and byte bounds.
- An early UI draft could apply a global helical default to an authored simplified document. The authored/derived split now preserves the saved spec unless the user explicitly chooses a preview mode.
- A probe initially expected `display_cache` metadata from the uncached builder and failed with `'display_cache'`; the probe was corrected to use the identity helper. This was a probe error, not a geometry result.
- Missing `node_modules`, virtualenv packages, and `httpx2` were restored; the failed collection attempts are not counted as passing tests.

## Source rights and provenance

- This change edits the existing SZM Forge source and adds original regression/evidence files. It does **not** import an external mesh, drawing, catalogue CSV, or other third-party asset. The M8 fixture is a synthetic specification in `replay.py` and the regression test.
- Existing `cad_service/standard_parts.py` provenance code describes SZM table data as original work derived from cited ISO/DIN/ASME facts, marks the Fasteners Workbench trace as `imported: false`, and records its LGPL-2.1 notice. Those are pre-existing repository statements, not a new legal clearance for this change.
- The existing runtime notice (`cad_service/RUNTIME.md`) lists trimesh (MIT), manifold3d (Apache-2.0), CadQuery (Apache-2.0), and CadQuery-OCP/OCCT notices. The exact OCP path was unavailable in this run, so no OCP redistribution or exact-kernel rights conclusion is made here.
- **Rights remain unresolved for release:** this checkout has no root `LICENSE`/`COPYING` file, the provenance code's referenced revision `d460619d3b59452c34334a6e7846a3cb313b80fb` is not present locally, and the public GitHub repository license endpoint returned HTTP 404. Before packaging or redistribution, the owner must supply and verify the project license, per-part provenance/content hashes, allowed uses, attribution, and dependency notices. This handoff does not claim commercial-redistribution approval.

## Unresolved limits and next owner

1. **Integration gap:** the worker alone still has display-sensitive assembly geometry/BOM row revisions and no new HTTP display/family headers. The integrator must review and apply the two proposed hunks, then replay the combined checks.
2. **Exact geometry gap:** OCP/STEP is unavailable because `libGL.so.1` is missing; Python 3.11.2 is not the repository's stated Python 3.12 qualified runtime. A supported exact B-Rep/STEP export before/after switching remains **not run**. Do not describe the STL result as exact STEP evidence.
3. **Review gap:** no independent reviewer has replayed this head; no acceptance record, PR check, CI result, or integration receipt exists. The next owner must obtain independent review and use the authorized integration process.
4. **Browser gap:** TypeScript, production build, catalog tests, and helper replay passed, but a real browser/Three.js visual and interaction E2E was not run. Mounting-generated assemblies and other non-ordinary assembly paths retain the existing STL behavior.
5. **Measurement scope:** these are display meshes and display tolerances, not manufactured thread qualification, root-fillet/fit verification, FEA meshes, or load ratings. Timings are one host run, not a portable benchmark.
6. **Cache scope:** caches are process/browser-local and bounded; they are not distributed or persistent. Builder-version identity does not prove a hot-reload source revision.
7. **Source-rights scope:** the existing provenance statements and dependency notices are recorded above, but the project license and release redistribution rights were not independently verified. Resolve that before release; do not treat the mesh measurements as rights clearance.

**Next safe action:** an authorized integrator should apply/review the proposed hunks in a clean combined worktree, run the combined tests and replay, then obtain independent review on the exact resulting head. Only then should the authorized integration agent invoke the repository's review/finish workflow.

## Rollback

No rollback was executed. To roll back only the worker's tracked edits without touching the report evidence, save and reverse the worker diff:

```sh
git diff --binary -- cad_service/standard_parts.py cad_service/documents.py \
  webui/src/components/CadWorkbench.tsx > "$TMPDIR/16.001-worker.patch"
git apply -R "$TMPDIR/16.001-worker.patch"
```

The new regression and report files are separate untracked artifacts and require an explicit integrator decision before removal. In the disposable combined worktree, reverse each proposed patch with `git apply -R` using its absolute path under `docs/reports/16.001/proposed/`; do not apply a rollback to the worker's read-only overlapping files.

## Evidence index

- `evidence-worker.json` — worker-only full-precision export, identity, benchmark, runtime, and source hashes.
- `evidence-combined.json` — disposable combined replay with proposed hunks.
- `replay.py` — reproducible backend/export/benchmark probe.
- `frontend_replay.ts` — reproducible occurrence and authored-spec helper checks.
- `proposed/assembly-report-family-identity.diff` and `proposed/service-export-representation.diff` — exact overlapping hunks.
