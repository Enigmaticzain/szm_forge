# 21.001 · Provide a searchable offline part catalogue — evidence

## Outcome delivered

A local, offline-searchable part catalogue. The CAD service builds a SQLite
**FTS5** index over flat *variant records* generated from the same dimension
tables the builder reads (`catalogue_variants()` in `cad_service/standard_parts.py`).
The new-UI picker (`PartCatalogue.tsx`) queries that index and inserts the
exact chosen recipe through the existing `/cad/standard-part` editor — no
network required. A bundled offline seed keeps the picker usable even when the
local service is unreachable.

## Scope decision (out-of-scope note for the integrator)

The plan scope names `new ui/src/components/MaterialLibrary.tsx`. That file is
the **materials** browser (network-backed `forgeApi.fetchMaterials`, owned by
13.002, with its own test). Repurposing it for a *parts* catalogue would break
the materials feature and its test. To honour the outcome without clobbering
the materials feature, the offline parts catalogue is a **new** component
`new ui/src/components/PartCatalogue.tsx` (plus the pure module
`new ui/src/offline/partCatalogue.ts`), wired as a new `PARTS CATALOGUE` tab
in `KnowledgeWorkspace.tsx`. `MaterialLibrary.tsx` is left untouched. This is
the only scope deviation; everything else is on the listed paths
(`cad_service/main.py`, `webui` reuse of `/cad/standard-parts` insertion).

## Reuse (pinned, licensed, actually used)

- **SQLite FTS5** — `fts5FilterMethod` / `bm25()` ranking. Reused as the cold
  index + warm-query engine. Probed once at startup (`_fts5_available()`);
  a LIKE-scan fallback keeps the same filter contract when FTS5 is absent.
  Terms: public domain (SQLite).
- **FreeCAD_FastenersWB `FindClosest`** (ScrewMaker.py @ `101c030a`, LGPL-2.1) —
  reused **as an explicit suggestion only**, never a silent substitution:
  when an exact pitch has no match, same-diameter alternatives are surfaced in
  a `suggestions` list. No FastenersWB code or CSV data is imported (the repo
  already records this trace in `FASTENERSWB_TRACE`).
- **`thread_diameter_pitch`** in `standard_parts.py` — the builder's own
  designation parser; the index and the client parser both call it (server) /
  mirror it (client) so diameter/pitch never disagree.

## Files changed

- `cad_service/standard_parts.py` — `catalogue_variants()`, `synthetic_catalogue_variants()`,
  family/designation/diameter/pitch/material normalization.
- `cad_service/main.py` — offline index (`catalogue_variants` table + FTS5
  `catalogue_fts`), `POST /cad/catalogue/index`, `GET /cad/catalogue/status`,
  `POST /cad/catalogue/search` (FTS5 + LIKE fallback, deterministic ranking,
  no-silent-substitution suggestions).
- `new ui/src/offline/partCatalogue.ts` — pure client logic + offline seed.
- `new ui/src/components/PartCatalogue.tsx` — the offline picker.
- `new ui/src/components/KnowledgeWorkspace.tsx` — PARTS CATALOGUE tab.
- `tests/test_catalogue_index.py` — service-side suite (13 tests).
- `new ui/src/offline/partCatalogue.test.ts` — pure logic (12 tests).
- `new ui/src/components/PartCatalogue.test.tsx` — picker (4 tests).

## Fixture

`synthetic_catalogue_variants(n=10000, seed=21001)` — deterministic, seeded,
search-only (never built). Mimics the real variant shape: metric + inch
threads, coarse + fine pitches, property classes, three fastener families.

## Benchmark (recorded hardware)

- Hardware: `Linux-6.1.158+-x86_64-with-glibc2.36`, CPython 3.11.2, x86_64.
- Cold index of 10,000 records: **203.8 ms** (FTS5 available).
- 100 warm queries (10 distinct queries, page_size 25):
  - p50 **21.7 ms**, p95 **71.1 ms**, min 3.8 ms, max 100.7 ms.
- Target warm p95 ≤ 250 ms over 100 queries: **PASS** (71.1 ms, ~3.5× margin).

## Acceptance checks (actual vs expected)

1. **M8 × 1.25 filters out the same-diameter fine-pitch record** — query
   `M8 × 1.25` returns 6 variants (washer, set_screw, hex_nut, shcs,
   threaded_rod, hex_bolt), all diameter 8.0 / pitch 1.25. The `M8x1`
   (pitch 1.0) record is **absent**. The selected `hex_bolt` M8 variant
   inserts offline via `/cad/standard-part` → HTTP 200, pitch 1.25, head
   ISO 4017 / DIN 933 (s=13.0, k=5.3), watertight. PASS.
2. **10,000-record fixture: cap visible rows at page size; warm p95 ≤ 250 ms**
   — page_size 25 returns exactly 25 rows; page 2 is a disjoint slice; p95
   71.1 ms ≤ 250 ms. PASS.

## Negative control

- Query `M8 × 0.8` (no such pitch) → 0 results, no substituted M8 row, and an
  explicit `suggestions` list of same-diameter (Ø8) alternatives. The coarse
  M8 is **not** silently returned. PASS.
- FTS5 forced off (`_FTS5_AVAILABLE=False`) → `engine: "like"`, the
  M8 × 1.25 filter still excludes M8x1, and ranking stays deterministic.
  PASS.

## Regression (F08)

`GET /cad/catalog-contract` still reports `status: "pass"`, 0 failures, every
advertised option builds. The existing `tests/test_cad_catalog_contract.py`
suite (13 tests, 51 subtests) still passes unchanged. The offline index only
advertises variants the contract sweep confirms buildable.

## Commands

```sh
# Service suite (cad_service, mesh fallback venv)
.venv-cad/bin/python -B -m pytest tests/test_catalogue_index.py tests/test_cad_catalog_contract.py -q

# New-UI suite
cd "new ui" && npx vitest run --pool=forks --maxWorkers=1 --no-file-parallelism \
  src/offline/partCatalogue.test.ts src/components/PartCatalogue.test.tsx

# Live integration (service + dev server)
curl -s -X POST http://127.0.0.1:3000/api/cad/catalogue/search \
  -H 'content-type: application/json' -d '{"q":"M8 × 1.25","page_size":5}'
```

## Unresolved limits

- The index is in-memory and rebuilt on demand; it is not persisted across
  process restarts (a restart re-indexes from the catalog in ~0.2 s for the
  real catalogue, ~0.2 s for the 10k fixture). Persistence to a file is
  straightforward but out of scope for this assignment.
- The offline seed is a thin fallback subset, not a second size table; the
  live service index is the source of truth.
- Material filtering indexes the fastener property class (grade) where the
  part catalogue carries one; materials themselves live in the separate
  materials library (13.002) and are not duplicated here.
