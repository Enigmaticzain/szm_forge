# Reversible migration rehearsal

**Production activation remains disabled.** This exercise implements a disposable shadow import for the [architecture migration plan](../../engineering/core-architecture/migration.md). It makes no changes to production routes, startup, writers, project formats or permissions. It requires an explicit call to [rehearse](../../../experimental/core_engineering/migration.py). Independent reproduction and approval remain open.

## Evidence and scope

The reviewed repair baseline was `a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8`. Forge already had a V1 part fixture importer, a schema-upgrading CAD reader, a TypeScript project codec, a Plan 04 job reader and a synthetic stream. There was no single reversible exercise connecting these readers to project persistence with two separate recovery paths. The Forge feature reconstruction checklist led to reusing those implementations and testing them with [controlled historical inputs and fault injection](../../../tests/core_engineering/test_migration.py). No external source, server, hardware, real customer file or new dependency was used.

An isolated source export of **`10c990b4caff662d0636b0d001eff45ac49eb8c3`** passed 43 migration tests in 1.18 seconds. A broader run including those tests passed 187 tests and 37 subtests in 9.71 seconds.

After the direct-reader correction and three additional material controls, a separate export of **`05d68167c7dcff641a12bfd6e47a0c93549a8e2b`** passed 46 migration tests in 2.35 seconds and six separate schema 0 reader tests in 3.80 seconds. The broader run including the migration suite passed 190 tests and 37 subtests in 13.97 seconds. All six fixture digests and snapshot digests matched the earlier run. Six Pydantic validator deprecation warnings came from `ai_service/evidence/spec_models.py`. No tests were skipped. The environment used Python 3.12.14, Node 24.22.3 and the workspace's installed CAD and UI dependencies. Durations are observations from one run.

For each unedited [fixture](../../../tests/fixtures), the original bytes, restored bytes and original bytes after the trial matched. The table abbreviates SHA-256 values to 12 hexadecimal characters. The trial digest covers the canonical project snapshot for project ID `workshop`. The file digest covers the exact original bytes. The checks use full digests and byte comparisons.

| Input | File digest | Trial digest | Source bytes | Package bytes |
|---|---|---|---:|---:|
| 005-part-contract.v1.json | e229b3ce97a0 | 0962bd72b6d9 | 2,189 | 2,767 |
| schema0-prototype.json | 42fbb6e20f74 | b8093f8be251 | 177 | 1,653 |
| schema1-baseline.json | ff319a64ff0d | 050e8b241d12 | 412 | 2,030 |
| schema2-dependencies.json | 4a7f07e12d4b | 094b48538087 | 785 | 2,601 |
| schema2-units.json | 0c081e96b4af | 93a5ea2dcee3 | 475 | 2,118 |
| schema3-integrated.json | 7ccbcc82cb13 | bd4cfa055c97 | 732 | 2,481 |

## What the trial changed and verified

| Before | Action and observed result |
|---|---|
| V1 contained a 120 × 60 × 10 mm plate, a historical mass result and two independently placed occurrences. | On a copy both labels were made identical. Only `occ-plate-left` moved to 0.150 m. Its x extent became 90–210 mm. Revisions became 2 and 1. The other placement, rotation, source ID, material and result survived save, a new Python process, and TypeScript `encodeProjectFile` and `decodeProjectFile` through the [projection](../../../experimental/core_engineering/ui/projection.ts). |
| V1 had a saved mass of 0.56664 kg. | With density 7,870 kg/m³ the fresh calculation yielded 72,000 mm³ × 10⁻⁹ × 7,870 kg/m³ = 0.56664 kg. Removing density preserved the old result for inspection. A new mass read failed. Density without an identified material was refused. A separate CAD file retained the MAT-STEEL identifier when its density was removed, with mass unavailable. A Boolean density and a blank material identifier were both refused before invoking the staged CAD reader. |
| CAD schemas 0, 1, both schema 2 variants and schema 3 described one 100 × 60 × 6 mm box each. | [DocumentStore](../../../cad_service/documents.py) read only a staged UUID-named copy. The persisted v3 document matched the migration result and survived a fresh reader without a second rewrite. [PartContract](../../../cad_service/part_contract.py) projected one definition per file. No occurrence or placement was invented. Revisions were 1, 4, 4, 2 and 4 respectively. Each volume was 36,000 mm³. The prototype lacked a material and mass stayed unavailable. For the other four, 7,850 kg/m³ gave 0.2826 kg. |
| The dependency-era mass had no validity version. An older integrated summary lacked required measurement evidence. | Both retained their original values with stale status in staged CAD. The experimental evidence record kept the entire original JSON object. A separate freshly issued volume record reopened as current. Changing its value to null preserved the invalid evidence as stale. The projected definition computed 36,000 mm³ from geometry either way. The synthetic journal survived. |
| A local Plan 04 spring job recorded 1,000 N/m and 0.01 m, with expected force 10 N. | A new in-process reader verified the copied artifacts for r1 and rejected r2 as `STALE_REVISION`. Removing both request and result digests simulated the older writer. Reopening returned `OUTPUT_VALIDATION_FAILED`. The old bytes remained unchanged. Nothing was retroactively sealed. The caller must recompute before reuse. |
| A simulated sensor was bound to the left plate, machine m1, build revision 1, calibration cal-1 and a string serial above the JavaScript integer limit. | The package preserved binding, event ID, units, offset, uncertainty, quality and arrival order. At 1,049 ms only the 1,000 ms sample was visible. At 1,050 ms the late 300 ms sample replayed first, while 300 K at 1,000 ms stayed current. At 1,101 ms it expired. Other projects, missing occurrences, changed assets or calibration, duplicate events, mixed origins and wrong units were rejected. |

Mass checks used relative tolerance 10⁻¹² and absolute tolerance 10⁻¹⁵ kg for float arithmetic on exact rectangular dimensions and fixture densities. The integer volumes, placements in these examples, revisions, identities and bytes were compared exactly. These checks concern data preservation and nominal calculations. They establish no physical material accuracy or equipment capability.

## Refusal and rollback

1. Each invocation reads the source without writing to it. It makes a verified exclusive backup in a private temporary directory, stages any CAD upgrade there, writes a separate `forge-core/1` package and checks two reopens. The assignment 005 description stays in the original backup. Only the typed contract enters the editable projection.
2. The trial rejected partial or invalid JSON, duplicate keys, nonfinite numbers, future versions, unknown required fields, invalid IDs, conflicting filename and document IDs, conflicting authoring data for one CAD revision, dangling links, changed CAD units or frames and incomplete material authority. The allowed placement conversion used explicit metres. A forced CAD write failure was rejected even when a reader returned an upgraded in-memory value.
3. A simulated interruption before package replacement left the previous bytes intact. After a successful edit, truncating the package to 128 bytes made it unreadable. `restore_initial_package()` reopened the verified previous package into a new file and matched the entire initial snapshot. The damaged trial file remained untouched. A valid backup of the wrong revision was refused.
4. `restore_source()` separately checked the raw backup against the captured digest, wrote a new path and verified its bytes. A second restore could not overwrite it. V1 reopened through the original contract reader. CAD reopened through a further copy under the UUID filename because a production reader may rewrite on load. A damaged backup produced no restored file. The temporary directory is removed on leaving the context. Preserve the original outside it.

**Separate production observation at `10c990b4caff662d0636b0d001eff45ac49eb8c3`.** Adding `unit="m"` or `coordinate_frame="world"` to a disposable schema 0 fixture and opening it directly through `DocumentStore.get` rewrote the copy with mm and definition-local defaults. The rehearsal rejected both before invoking the reader. The canonical schema 0 fixture has neither field. The [direct-reader regression tests](../../../tests/test_measurement_integrity.py) now exercise six variants. The separate correction in `3c7b4c608060c2a2a7373dd6a63ab5ea3b5f56a4` rejects the ambiguous data before a production rewrite. See [engineering integrity](engineering-integrity.md) for that work.

## Reproduce

From the exact code revision with the CAD virtual environment and pinned UI dependencies available, run these Bash commands from the repository root.

```bash
export PYTHONPATH=.:ai_service OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py=.venv-cad/bin/python
"$py" -B -m pytest -q --tb=short -rs tests/core_engineering/test_migration.py
PYTHONPATH=. "$py" -B -m pytest -q --tb=short -rs \
  tests/test_measurement_integrity.py::test_legacy_cad_read_never_reinterprets_or_drops_authored_input
"$py" -B -m pytest -q --tb=short -rs \
  tests/core_engineering/test_{migration,project,twin,geometry}.py \
  tests/test_part_contract.py tests/test_cad_document_{schema_migration,persistence,recovery}.py \
  tests/test_result_validity.py ai_service/tests/test_plan04_jobs.py
"$py" -B - <<'PY'
from cad_service.part_contract import FIXTURE_PATH
from experimental.core_engineering.migration import rehearse
for p in [FIXTURE_PATH, *sorted((FIXTURE_PATH.parent / "document_revisions").glob("*.json"))]:
    before = p.read_bytes()
    with rehearse(p, project_id="workshop") as trial:
        assert trial.restore_source().read_bytes() == before
        print(p.name, trial.source_sha256, trial.digest, len(before), trial.package.stat().st_size)
    assert p.read_bytes() == before
PY
```

## Remaining gates

This exercise is limited to recognized V1 part data, historical CAD boxes, single-writer Linux sidecars, a single previous package revision, a completed synthetic spring job and simulated telemetry. The V1 projection uses the project codec with unrelated UI fields empty. No arbitrary desktop archive, external geometry, multi-file project, real installation, prior packaged binary, power failure after replacement or network filesystem was qualified. Digest equality checks integrity within this trial and supplies no author identity. The in-memory worker restart exercise is separate from HTTP restart coverage.

The persistence and CAD owners must approve a compatibility window, legacy identity and unit policy, durable backups, conflict handling and old-reader rollback before migration. Solver owners must define the recomputation queue for unverified history. Twin and hardware owners must validate installation and calibration sources. The release owner must retain one writer, verify an integrated revision independently, provide an explicit opt-in and authorize any activation. No planning or research files were changed.
