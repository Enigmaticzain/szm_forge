# 13.001 · Version family definitions and individual occurrences — evidence

**Owner** Project model engineer (Arena agent)
**Issued product** `0ce7052bbedc9631c40f22b3e83373360ef70af0` (batch 12 integration, verified ancestor)
**Branch point used for the diff** `7eba4da4d17e317cf725381fb25022b128dc5ca4` (current main; adds the merged 12B.001 return on top of the issued product)
**Branch** `arena/b7b3180e-szm-forge`

## Outcome

One reusable family definition per part, plus one record per placed part that keeps
its own identity, pose and overrides. Changing the family propagates to inherited
values only; changing an occurrence never touches the family or its siblings.

| Concern | Family definition | Occurrence |
|---|---|---|
| Identity | `familyId` + `definitionRevision` | persisted UUID `occurrenceId` |
| Numbers | `parameters` with their own `unit` (explicit source unit) | `overrides.parameters` (detached values only) |
| Material | `material {materialId, revision, densityKgM3}` | `overrides.material` |
| Pose | **never** | `transform {frame, unit, translation, rotation}` |
| Derived preview | `contentKey` (identity + revision + units + every value + recipe) | `previewKey` (family key + effective values) |

## Changes

| Path | Change |
|---|---|
| `new ui/src/offline/familyOccurrence.ts` (new) | Versioned codec: validation, content key, `resolveOccurrence`, `overrideFamilyParameter` (propagation/detach), `setOccurrenceOverride`/`clearOccurrenceOverride`, `migrateLegacyProjectDocument` (idempotent, returns `undoRaw`), `adoptFamilyForStaticOccurrence`. |
| `new ui/src/offline/projectPersistence.ts` | Optional `families` section in the normal v1 project file, re-validated on **write** and **read** before any storage write. No schema bump: files without the section load unchanged. |
| `cad_service/family_records.py` (new) | Python adapter over the same bytes: identical `fk1-…` content key, occurrence resolution, propagation/detach, migration with `undoRaw`, adoption. |
| `cad_service/documents.py` | A CAD document can be one family definition (`attach_family`), carries `family` + `unit_provenance`, resolves occurrences (`resolve_family_occurrence`), and refuses a newer pinned revision with `UnsupportedFamilyRevision` naming the occurrence IDs. Schema migration records `family: null` + unit provenance for historical records (static `spec` untouched). |
| `src/Assembly/AssemblyGraph.{hpp,cpp}` | `FamilyDefinition`, `FamilyOccurrenceRecord`, `ResolvedOccurrence`, `FamilyEditResult`, `UnsupportedFamilyRevision`; register/place/resolve/override/revise methods; **persisted occurrence ID kept separate from the runtime entity handle** with `RebindOccurrenceEntity` for a reopen. |
| `tests/fixtures/013-family-occurrence.v1.json` (new) | Shared TS/Python fixture: one PR #19 bolt family (`FST-ISO4017-M8x30`), one editable recipe family (mixed `mm`/`m` units), three occurrences (two bolts with different UUIDs, poses and overrides). |
| `tests/fixtures/013-legacy-project.v1.json` (new) | Historical v1 project file (no family section; one untagged SI row, one `mm`-tagged row) used by the migration tests. |
| `new ui/src/offline/familyOccurrence.test.ts` (new), `new ui/src/offline/projectPersistence.test.ts` (4 rows added), `tests/test_family_occurrence.py` (new), `tests/test_assembly_family_occurrence.cpp` (new) | Product-path tests for every claim below. |
| `docs/reports/13.001/evidence/generate_fixture.mjs` | Deterministic fixture generator (FNV-1a-64 over canonical JSON). |

### Content key

`fk1-` + FNV-1a-64 over `JSON.stringify` of
`{familyId, definitionRevision, sourceUnit, source, materialId, materialRevision, parameters(sorted, authored value+unit), recipe}`.
Hashing the authored value **with** its unit (not a converted number) makes the key
identical in the TypeScript and Python adapters and impossible to collide across
units. Pinned by both suites: bolt `fk1-90d37695a73b19ed`, plate `fk1-786b53ee1ff607f7`.

## Reuse and rights

| Reference | Terms | What was taken |
|---|---|---|
| FreeCAD `PropertyLinkSub::setValue` — `codes/code 7/src/App/PropertyLinks.cpp:1337` | LGPL-2.1+ (`codes/code 7/LICENSE`) | **Semantics only, no code copied.** A link stores the target and its sub-element names separately, validates the target (`invalid document object`, refuses external without the flag) and re-registers references on restore. Mirror: an occurrence stores `familyId` + pinned revision + overrides separately from the definition; placing against an unknown family is refused; a reference this build does not have is carried as unresolved (`unresolved family reference …`) instead of dropped or re-pointed. |
| FreeCAD `Document::undo` — `codes/code 7/src/App/Document.cpp:174` | LGPL-2.1+ | **Semantics only, no code copied.** Undo applies a stored transaction and returns `false` when there is nothing to undo. Mirror: `migrateLegacyProjectDocument` is a pure function returning the exact pre-migration bytes (`undoRaw`) and `changed:false` on replay, so the "undo" is a byte-exact restore and a second replay is a no-op. |
| SZM Forge PR #19 mechanical library — `src/Mechanical/Library.cpp` `MakeFastener()` (`FST-ISO4017-M8x30`, M8 row d=8, pitch=1.25, s=13, k=5.3, length 30) | MIT (same repository, blob identical per 12B.001) | Adapted as the shared `FST-ISO4017-M8x30` family: the C++ test builds the family from `FindPart()` in SI metres; the TS/Python fixture carries the same values in `mm` with `source.kind = mechanical-library`. Nothing re-derived, mass stays unavailable (the library record has no product class). |
| SZM Forge `docs/mechanical/PART_PORT_CONTRACT.md`, `cad_service/documents.py`, `partContract.ts` / `part_contract.py` (assignment 005) | MIT (same repository) | Extended the existing definition/occurrence split, unit tags and optional-section pattern instead of adding a second persistence format. |

No third-party code was copied; the two FreeCAD files were read for reference
semantics only. `PARAMETRIC_COMPONENTS.md` cited by the brief does not exist on
current main (it lives on an historical branch), so the "editable recipe" record
was defined here and is documented in the module header.

## Commands, actual values and tolerances

All commands run from the repository root at the tested commit unless noted.

| # | Command | Observed | Tolerance |
|---|---|---|---|
| 1 | `cd "new ui" && npx vitest run src/offline/familyOccurrence.test.ts src/offline/projectPersistence.test.ts src/offline/partContract.test.ts --pool=forks --maxWorkers=1 --no-file-parallelism` | 3 files, **53 tests passed** (`evidence/ui-family-tests.txt`) | exact |
| 2 | `cd "new ui" && npx vitest run src/offline --pool=forks --maxWorkers=1 --no-file-parallelism` | 18 files, **217 tests passed** (`evidence/ui-offline-suite.txt`) | exact |
| 3 | `PYTHONPATH=. python3 -m pytest tests/test_family_occurrence.py tests/test_part_contract.py tests/test_cad_document_schema_migration.py -q` | **33 passed** (`evidence/python-family-tests.txt`) | `pytest.approx(..., rel=1e-12)` only for `0.008 m → 8 mm` style conversions |
| 4 | `PYTHONPATH=. python3 -m pytest tests/test_cad_document_persistence.py tests/test_cad_document_recovery.py tests/test_result_validity.py tests/test_family_occurrence.py -q` | **64 passed, 5 subtests passed** (`evidence/python-document-regressions.txt`) | exact |
| 5 | `g++ -std=c++20 -Wall -Wextra -I src src/Assembly/AssemblyGraph.cpp src/Data/SceneGraph.cpp src/Mechanical/Library.cpp src/Mechanical/Ports.cpp src/Mechanical/Compatibility.cpp tests/test_assembly_family_occurrence.cpp -o /tmp/test_family_occ && /tmp/test_family_occ` | **41 checks, 0 failures** (`evidence/cpp-family-tests.txt`) | exact (transcribed values, no derived numbers) |
| 6 | `g++ -std=c++20 -I src -I "codes/code 7/src/3rdParty/json/single_include" src/Mechanical/{Ports,Compatibility,Json,Library}.cpp tests/test_mechanical_library.cpp -o /tmp/t_mech && /tmp/t_mech` | **425 checks, 0 failures** — PR #19 library unaffected (`evidence/cpp-mechanical-regression.txt`) | 1e-12 relative (existing suite) |
| 7 | `cd "new ui" && npx tsc --noEmit -p tsconfig.json` | exit 0, no output (`evidence/typescript-check.txt`) | n/a |

### Measured claims

* **Two instances of one bolt** (`ui-family-tests.txt`, `python-family-tests.txt`):
  occurrence IDs `8f14e45f-…7a10` and `1b4e28ba-…9c21`; translations `(20, 0, 0)` mm and
  `(140, 0, 0)` mm with a `z+90°` rotation on the second; both `definitionRevision = 2`;
  effective `length` 30 mm (inherited) vs 40 mm (overridden); material `null` (inherited,
  the family has none) vs `m-steel-109 @ 7850 kg/m³` (overridden); `previewKey` differs.
* **Parent change** (`length 30 → 35 mm`): definition revision `2 → 3`, `propagated =
  ["8f14e45f-…7a10"]`, `detached = ["1b4e28ba-…9c21"]`; left `length = 35`, right stays `40`;
  left `pitch` stays `1.25`; both poses byte-identical to before.
* **Migration** of `tests/fixtures/013-legacy-project.v1.json`: `bodyParts` unchanged
  (2 rows), occurrences `legacy-plate` (`unitProvenance {unit:"m", source:"legacy-persisted-si"}`)
  and `legacy-boss` (`{unit:"mm", source:"explicit-scene-length-unit"}`), `familyId: null`,
  `definitionRevision: 0`, `staticGeometry` preserved with the original size. Replay returns
  `changed:false` and byte-identical JSON; `undoRaw` equals the original bytes.
* **C++ family adaptation of PR #19 `FST-ISO4017-M8x30`**: family parameters are the
  library's SI values (`length_m = 0.030`); the detached occurrence keeps `0.040` while
  the inheriting one follows the parent to `0.035`; rebinding a runtime handle leaves the
  pinned revision at 2.

## Failing control

Disabling the unknown-future-revision guard in `validateFamilyDocument`
(`if (occurrence.definitionRevision > family.definitionRevision)` → `if (false && …)`)
makes two tests fail (codec-level and persistence-level):
`expected true to be false` at `projectPersistence.test.ts:481` and the codec's
`UnknownFamilyRevisionError` assertion. Transcript: `evidence/negative-control.txt`.
The guard was restored and the suites re-ran green (check 1).

## Resource costs

| Item | Cost |
|---|---|
| `npm ci` (UI deps, `PUPPETEER_SKIP_DOWNLOAD=1`) | 264 packages, ~9 s, no committed artifacts |
| vitest: 53 tests / 217 tests | 1.8 s / 17.7 s |
| pytest: 33 / 64 tests | 0.1 s / 1.9 s |
| g++ build + run (new C++ test) | ~9–11 s, 41 checks |
| `tsc --noEmit` | ~16 s |
| Fixture sizes | family fixture 4.3 kB, legacy project 0.7 kB |

## Unresolved limits

1. **No independent reviewer yet.** This return is `ready` for replay; acceptance is
   not claimed and `docs/reports/13.001/return.json` was not self-approved.
2. **No C++ JSON codec.** The persisted interchange bytes are owned by the TypeScript
   (project file) and Python (CAD document) adapters; the C++ graph owns the runtime
   record and the persisted-ID ↔ entity-handle mapping. A C++ round-trip of the *file*
   is not claimed.
3. **No packaged-application or browser replay.** The `new ui` suites run in vitest
   (`jsdom`/node), not in the built desktop/web bundle; the documents.py change was
   exercised through the FastAPI test client, not the installed app.
4. **`PARAMETRIC_COMPONENTS.md` detach-on-edit UI** is not reachable on current main;
   the detach/reattach behaviour is implemented and tested at the record level only.
5. **Migration does not identify any family** for the historical fixture by design
   (unit-provenance preservation only). Adoption is an explicit repair call
   (`adoptFamilyForStaticOccurrence`) and no automatic matcher is claimed.
6. `previewKey` is an adapter-local derived cache key; the TS and Python values are
   not required to be byte-identical (only the persisted `contentKey` is pinned).

## Proposed out-of-scope change

`new ui/src/store/ProjectContext.tsx` is outside the declared write scope, so the
autosave wiring that would pass a family document to `persistProject` is proposed,
not applied: `docs/reports/13.001/proposed/ProjectContext-families.patch`
(SHA-256 `a1507f227ebf11b14f18f208977e2a8e71985064446090b6b8fac1950419fca2`).
It was applied and type-checked in a disposable worktree at the tested commit
(`npx tsc --noEmit` exit 0) and is otherwise unverified — in particular it has no
browser save/reopen measurement. Until it lands, the app keeps writing project
files without a `families` section, which is exactly today's behaviour.

## CI on PR #191 (head `2ec783929`)

| Check | Result |
|---|---|
| repository-guard | pass (0 findings; scope declarations in this report) |
| required-return | pass |
| tooling | pass |
| verify-stack | pass (6m46s) |
| Build C++ Engine | pass (3m11s) |
| Build React Frontend | pass (5m57s) |
| Test Python AI Engine | pass (1m52s) |
| exact-plate | pass (2m12s) |
| Build Full App (Linux x86_64) | pass — packaging, tarball smoke and AppImage steps all succeeded (job 160536903982) |

Every required check on head `fec66b580` is green, so `python3 -B scripts/finish.py 191`
returns `REVIEW`: independent replay on this head is the only outstanding gate. Nothing
was merged and no approval was self-issued.
