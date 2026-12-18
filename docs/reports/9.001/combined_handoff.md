# Set 9 combined handoff — drawing + integrated product

**Published SHA** `25379344472159be142972e98e4043b49e1a0f4d` (branch `set-9-combined-handoff`) · **Date** 2026-12-18 · **Purpose** resolve the coordination blocker in [issue #91](https://github.com/Enigmaticzain/szm_forge/issues/91): Set 10 jobs (10.003, 10.005) require one fetched commit containing the Set 9 drawing and the integrated product. **Promotion to `main` remains the release owner's decision.**

## What this commit contains

| Parent | Content | Review state |
|---|---|---|
| `6c89ea7b9f2013a88797ccb5a8ef85075208d378` (PR #84 head) | integrated product through Set 5 (mixed-unit example producer + STEP fixture + File action, unit-aware viewport helpers, document schema, unit and material work) | comparison point with known failures (SET_7.md) |
| `5b1f7992c0324054ddebbedf292a5506ab6217ec` (PR #87 head) | 9.001 dimensioned plate drawing (top + side DXF, authored dimensions, regeneration, stale references) | **independently replayed for this handoff** (below); author did not self-approve |

Merge commit `253793444721…` keeps both sides; conflicts in `cad_service/documents.py`, `cad_service/main.py` and `new ui/src/offline/dxfImport.ts` were resolved keeping every feature of both parents (schema migration + drawing metadata; `on_conflict` + `drawing` on create/update routes; F01 unit machinery + DIMENSION/CIRCLE reader). `webui/src/components/CadWorkbench.tsx` auto-merged.

## Independent review of the drawing return (5b1f7992c)

Reviewer: a different agent session than the author; replayed in a clean worktree at the exact SHA with the pinned environment (fastapi 0.165.2, trimesh 5.2.2, manifold3d 3.5.5, ezdxf 1.4.5, scipy 1.17.1, networkx 3.6.1; mesh-fallback, `STEP_CAPABLE=False`).

- `python -m pytest tests/ -q` → **17 passed** (matches the return's claim exactly).
- Independent ezdxf readback of the committed sheets (never the generator's values): `plate_100x60x6.dxf` measures `[6, 9, 30, 50, 60, 100]` mm with circle `(50, 30, r 4.5)`; `plate_100x60x6_hole10.dxf` measures `[6, 10, 30, 50, 60, 100]` with circle `(50, 30, r 5.0)`. `$INSUNITS=4` (mm), audit 0 errors, no stale notes. Acceptance checks 1 and 2 pass: 100 × 60 × 6 mm with ⌀9 central hole, and a bore edit to ⌀10 regenerates with the other dimensions unchanged. Missing-reference behaviour (stale, never re-pointed) is covered by the return's failing-control test.

## Combined replay (exact commands and counts)

From the product root of the handoff SHA, project environment as above (`PUPPETEER_SKIP_DOWNLOAD=1 npm ci` in `new ui` for the UI run; Chrome binary unavailable and not needed for vitest):

| Command | Result |
|---|---|
| `python -m pytest tests/ -q` | **271 passed, 22 failed, 21 skipped**, 328 subtests passed |
| same suite on product parent `6c89ea7b9` (control) | 266 passed, **the same 22 failed**, 21 skipped |
| `cd "new ui" && npm test` | **50 files, 379 tests passed** |
| `cd "new ui" && npx tsc --noEmit` | 0 errors |
| `python3 -B scripts/plan.py --check` (control checkout) | Verified 231 jobs in 67 sequential sets |

The 22 Python failures are **byte-identical to the product parent** (`diff` of the FAILED lines: identical) and are environment-class, not merge-caused: `test_cad_plate_hole.py` (14) requires the OpenCascade backend ("Datum-referenced plates require the OpenCascade backend"), `test_metrology_oracle.py` (6) requires `pxr` (OpenUSD) and node measurement tooling, `test_install_desktop_linux.py` (2) requires installer artifacts. The handoff adds **+5 passing tests** (the drawing suite) and zero new failures.

## Issue #91 replay checklist (resolution verification)

```sh
HANDOFF=25379344472159be142972e98e4043b49e1a0f4d
git fetch origin set-9-combined-handoff
git cat-file -e "$HANDOFF^{commit}"                     # ok
python3 -B scripts/plan.py --check                      # ok (231 jobs)
python3 -B scripts/plan.py --prompt 10.003 --base "$HANDOFF"
```

The reissued 10.003 prompt names `25379344472159be142972e98e4043b49e1a0f4d` as the working commit. Required inputs verified **on that tree**:

- drawing: `tests/test_cad_drawing_9001.py`, `POST /cad/drawing/export` in `cad_service/main.py`, `tests/fixtures/drawing/*`
- 3.002 example producer: `new ui/src/offline/mixedUnitExample.ts` (+ `.test.ts`), `new ui/tests/e2e/open-example.spec.ts`
- STEP fixture with recorded digest: `new ui/public/examples/szm-cube.step`, `EXAMPLE_STEP_SHA256` in `mixedUnitExample.ts`
- unit-aware viewport helpers: `new ui/src/offline/viewportUnits.ts` (+ test)
- File action: `openExampleProject` in `new ui/src/ModernApp.tsx`

## Remaining known state (unchanged by this handoff)

- F23 (mixed-unit example unit boundary) remains open on the product side; its repair is assigned to 10.003 on this base. The handoff makes that work possible; it does not claim F23 fixed.
- The 22 environment-class Python failures need a project environment with OpenCascade, OpenUSD (`pxr`) and installer fixtures before they can be judged; they are not suppressed here.
- Sets 6–8 returns (#78–#85) are **not** in this handoff (per SET_7.md they must not be merged as a substitute for integration); their incorporation remains the Set 10 integrator's job.
- A separate reviewer and the release owner still sign off acceptance records; this handoff publishes a combined, verified SHA and evidence only.

## Provenance

- Independent review + integration performed on the release owner's direct request (the owner reported the blocker in issue #91 and asked for its resolution). No acceptance record (`docs/engineering/reviews/*`, `DEFECTS.md` dispositions, `agent_plans`) was edited.
- No third-party payload added; both parents are this repository's own branches.
