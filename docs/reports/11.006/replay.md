# 11.006 replay — mate edits and cancellation (report-only)

Real assembly mate path exercised through the same exports AssemblyView /
InteractiveAssemblyEditor call. No product files changed.

## Fixture

- `plate-A` 100 × 6 × 60 mm at (0, 0, 0) mm; `plate-B` same size authored at (18, 24, −10) mm.
- Authored bores: Ø9 mm, feature `mount#1`, datum `stock`, spin 0°, revision 3.
  Edited reference (per 10.005): base bore `xMm` 0 → +12 mm, revision 3 → 4.
- One generic legacy hinge joint rides along to prove removal touches only the
  last two-plate mate.

## Commands (from repo root, deps installed with `npm ci --ignore-scripts` in `new ui/`)

```sh
cp docs/reports/11.006/mate-replay.11.006.test.ts "new ui/src/components/BodyDesign/MateReplay11006.test.ts"
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/components/BodyDesign/MateReplay11006.test.ts src/components/BodyDesign/InteractiveAssemblyEditor.test.ts src/components/BodyDesign/AssemblyView.test.ts)
rm "new ui/src/components/BodyDesign/MateReplay11006.test.ts"
```

Observed: 3 files, 15 tests passed (replay 1, InteractiveAssemblyEditor 12, AssemblyView 2).
Surrounding codec regression: `projectPersistence.test.ts` + `ProjectContext.persistence/recovery`
= 53 passed. Replay was run twice in separate processes; state hashes identical.

## Measured lifecycle (SHA-256 of canonical {parts, joints}; codec null defaults projected out)

| Step | Action | Hash change | Key measurement |
|---|---|---|---|
| 1 | preview centered mate, then cancel (discard) | unchanged `ec71a76f…` | preview pure, `canCommit=true`, nothing appended |
| 2 | commit centered mate J1 | changed → `e190703d…` | moving pose (0, 6, 0) mm; face gap 18 → 0 mm; remaining DOF 1 |
| 3 | wrong-hand / duplicate / orphan edits | unchanged | `E_THREAD_HAND_MISMATCH`, `E_DUPLICATE_MATE`, `E_MISSING_PART_REFERENCE`; J1 pose retained |
| 3b | persisted wrong-hand & orphan payloads | unchanged | decode throws `E_THREAD_HAND_MISMATCH` / `references missing part "plate-B"`; save fails, stored snapshot intact |
| 4 | `undoLastTwoPlateMate` removal | changed → `30493e06…` | only J1 removed, legacy hinge intact; authored plate-B pose applies again; same reference previews again (no stale block) |
| 5a | preview +12 mm edit, cancel | unchanged | J2 not appended |
| 5b | commit edited reference J2 | changed → `8072523d…` | same joint & occurrence IDs as J1; base-hole local origin x=12 mm; moving pose (12, 6, 0) mm — exactly +12 mm in X vs J1; center offset & face gap after = 0 mm |
| 6 | encode → `reopened-project.v1.json` → decode from disk | unchanged | restored mate deep-equals J2; occurrence IDs and committed pose identical |
| 7 | undo + recommit edited reference | unchanged vs 5b | recommit deep-equals J2 (deterministic IDs/pose) |

Endpoint world measurements (10.013-style transformed pair): J1 base hole (0,0,0) /
moving hole (0,6,0) mm, mating faces coincident at (0,3,0) mm. J2 holes (12,0,0) /
(12,6,0) mm, mating faces coincident at (12,3,0) mm. Radial offset after = 0 mm.

Full per-step hashes, issue codes and payloads: `replay-evidence.json`.
Reopened project fixture: `reopened-project.v1.json`. Replay source: `mate-replay.11.006.test.ts`.

## Traced real path (tested tree)

- `previewTwoPlateJoint` — `new ui/src/components/BodyDesign/InteractiveAssemblyEditor.tsx:273`
  (also `validateTwoPlateMateDirections:209`, committed-pose overrides `:851`).
- Commit gate = AssemblyView pending-joint revalidation (`AssemblyView.tsx:159-197`);
  removal `undoLastTwoPlateMate:99`; broken-mate reporting `checkMateSources:70`.
- Codec rejection `findIncompatibleTwoPlateJoint` — `new ui/src/offline/projectPersistence.ts:319`.

## Revisions

- Branch base / tested product: `d460619d3b59452c34334a6e7846a3cb313b80fb` (current main).
- Set 11 source `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` and prior Linux package
  `b820db30d80e690c9a2c93386ebfff835a00dc05` kept distinct (per brief). Scoped product
  blobs (`InteractiveAssemblyEditor.tsx`, `AssemblyView.tsx`, `projectPersistence.ts`)
  are byte-identical between `6515c4fb…` and `d460619d…`, so this replay also covers
  the Set 11 product source for the mate path.
- Supersedes blocked checkpoint PR #122 at `e3495784973baf00de71592ef0adf1b0234c9937`
  (no replay performed then; preserved in that PR's history).

## Independent re-verification (2026-12-24, clean continuation session)

The owner replay was repeated in a separate agent session on a clean checkout with
`node_modules` reinstalled (`npm ci --ignore-scripts`). Result: 3 files, **15 passed**,
exit 0. The regenerated `replay-evidence.json` is byte-for-byte identical in every
SHA-256 state hash to the original run:

- initial `ec71a76f86421778342c27f33f92752adbc220a810949fd0b0d878f466a857bf`
- commit centered `e190703db02ddc5a339984d42b7df756241a28322536a6ed6414b8838339a370`
- removal `30493e067fae64aa540a640e606e99b94af1235231e40d0190e0fa1252488342`
- final (edit/reopen/recommit) `8072523d2620a319af4d5a8824f6a06389e4e2a4384be062d6660f9cb8efa183`

Surrounding persistence/codec suites: **53 passed** (projectPersistence 27, recovery 12,
persistence 14). Independent review record: `review.json` (verdict `pass`).

## Not run (optional exclusions)

- Browser click-through (Playwright pins in brief): the exercised functions are the
  exact exports the UI calls, but the component itself with a live CAD documents
  service was not driven in a browser. Kept as an optional exclusion; the mate-path
  exports are exercised directly and deterministically, which is what the brief's
  integration step calls.
- This return stays report-only: no product files were changed; integration/merge is
  the delegated integrator's step via `finish.py`.
