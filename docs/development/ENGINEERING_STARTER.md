# Engineering starter walkthrough (7.003)

A human-readable replay of the desktop engineering starter workflow against the **issued product**
(`86967f4b900bfefca1635a841a4810d6dd13e23f`) with the **real local CAD service** — plus the
measured before/after table for job 7.003. The automated twin of this walkthrough is
`new ui/tests/e2e/engineering-starter.spec.ts` (support:
`new ui/tests/e2e/support/starterMeasurements.ts`); run details, commands and evidence live in
[`docs/reports/7.003/replay-log.md`](../reports/7.003/replay-log.md).

Design rules the replay follows: values are read from what the product **renders** (no store
injection), the successful solver is never stubbed, outbound cloud calls are blocked while the
local service stays reachable, and every step that a control blocks is recorded as the **first
failed step** instead of being faked.

## 1. One-time setup

```bash
# 1) Issued product in an isolated worktree (main checkout stays for plan commands)
git worktree add --no-checkout .wt-86967 86967f4b900bfefca1635a841a4810d6dd13e23f
cd .wt-86967 && git sparse-checkout set --cone "new ui" cad_service data scripts tests docs/engineering

# 2) UI deps + approved build (skip puppeteer's browser download)
cd "new ui" && PUPPETEER_SKIP_DOWNLOAD=true PUPPETEER_DOWNLOAD_SKIP=true npm ci && npm run build

# 3) CAD service (Python 3.11 venv)
cd .. && python3 -m venv .venv
.venv/bin/pip install fastapi uvicorn numpy trimesh shapely manifold3d cadquery
# Hosts without a system libGL.so.1 need a load-time stub for libTKOpenGl — see
# "libGL note" in docs/reports/7.003/replay-log.md (mass math is unaffected).
LD_LIBRARY_PATH=/tmp .venv/bin/uvicorn cad_service.main:app --host 127.0.0.1 --port 8010 &
curl -s localhost:8010/cad/health   # kernel=opencascade, exact_brep_available=true

# 4) Serve the built UI (preview does not proxy /api — the UI talks to :8010 directly)
cd "new ui" && npx vite preview --port 3000 --strictPort --host 127.0.0.1 &
```

Chromium for Playwright (CDN is unreachable in this sandbox):
`npm i --no-save @sparticuz/chromium@138.0.0`, extract `bin/chromium.br` → `/tmp/chromium` and
`bin/al2023.tar.br` → `~/.cache/szm-chromium/lib/lib` (ESM import of the package), then always run
tests with `LD_LIBRARY_PATH=$HOME/.cache/szm-chromium/lib/lib SZM_CHROMIUM_PATH=/tmp/chromium`.

## 2. Run the replay

```bash
cd ".wt-86967/new ui"
export LD_LIBRARY_PATH=$HOME/.cache/szm-chromium/lib/lib SZM_CHROMIUM_PATH=/tmp/chromium
export SZM_PLAYWRIGHT_BASE_URL=http://127.0.0.1:3000
export SZM_STARTER_REVISION=86967f4b900bfefca1635a841a4810d6dd13e23f
export SZM_STARTER_EVIDENCE_DIR="$PWD/../docs/reports/7.003/evidence"

npx playwright test engineering-starter --output=/tmp/szm-test-results --reporter=line          # default: gates record
SZM_STARTER_STRICT=1 npx playwright test engineering-starter --reporter=line                   # gates hard-fail
# failure case: stop the service (kill the uvicorn process) and rerun the default command
```

Exit summary from the recorded runs: default+service on → **1 skipped, 3 passed**; strict → **1
failed (first failed step S3), 3 passed**; service off → **2 skipped, 2 passed**; CI parity on the
test branch (no backend) → **2 skipped, 2 passed**. The chat POST to `/api/graphrag` has no backend
by design and falls back to the product's canned local reply — that fallback is what the failure
case asserts.

## 3. The walkthrough, step by step (normal controls)

Steps marked **gated** are blocked on the issued product: the control does not exist there yet, so
the replay records it as the first failed step (input branch / owner in brackets). Everything else
was executed and measured — values in **bold** are from `evidence/service-on|service-off`.

1. **Empty profile → app.** No cookies, no stored origins. Splash shows the build identity
   **`UI 86967f4b9 · 2026-12-17`**; status chip reads **`BACKEND LIVE`**.
2. **Command Center (TOOLS & AI → CMD CENTER).** "CAD kernel" metric resolves from CHECKING to
   **`EXACT B-REP`** with detail *representation: exact_brep · cadquery 2.8.0 / OCP 7.9.3.1.1*.
   Outbound `fonts.googleapis.com` is blocked by the test context; the local service stays allowed.
3. **Open the example project** (File → *Open example project*) — **gated** [3.002, Desktop
   onboarding engineer]. Strict mode stops here: *"first failed step: S3 — open the example from
   the File dialog"*.
4. **Two blocks, physical 10:1 before any edit** (reachable path: CREATION MODULES → GEOMETRY →
   MESH → Block → SPAWN twice; second spawn's *SET INITIAL SIZE* WIDTH (X) = 10).
   COMPONENT DESIGN tab inspector: Box 1 = **100.0 mm**, Box 2 = **10.0 mm** → ratio
   **10.0000 :1**.
5. **Pick a material with a known density** (FULL BODY & MATERIALS → click part in BOM →
   catalogue): **Al 7075-T6** (2810 kg/m³) selected; BOM and card both show it; saved document
   stores `materialId: m2`.
6. **Inspector mass / assistant mass** — **gated** [3.003 Part evidence + Material combobox;
   4.002 part picker + *Recalculate with current inputs*]. Expected when integrated: mass =
   volume × density exactly as displayed, and the assistant answer equals the inspector value.
7. **Edit the primitive, expect the mass change, ask again** — the supported edit is reachable:
   Box 2 WIDTH 10 → 20 mm → ratio **5.0000 :1** (inspector shows `20.0`). The mass ×2 check and
   the updated assistant answer are **gated** with steps 3–6 [same inputs]; expected: volume ×2 →
   mass ×2, second answer matches.
8. **Save → reopen in a fresh profile.** Downloaded document: Box 1 = **100 mm**, Box 2 =
   **20 mm**, material **m2**. Reopened inspector: **100 / 20 mm** again — values survive.
9. **Gear study** (CREATION MODULES → MECHANICAL): G4 = 48T → **240 RPM** (6:1); set
   *Output gear teeth (G4)* = 32 → **360 RPM** (4:1); reload → still **360 RPM**. The *Compare
   ratio* baseline/preview (240 vs 360 pinned) is **gated** [5.003].
10. **M8 thread section** — **gated** [6.003, *Inspect thread axial section* →
    `measured-pitch`]. Expected: **1.2500 mm** measured pitch.
11. **Failure case — service off** (stop uvicorn; browser probes also aborted by the test):
    Command Center "CAD kernel" → **`UNREACHABLE`**, detail *CAD kernel service not reachable*;
    editing stays intact — spawn Box 1, WIDTH → **42 mm**, save yields **42 mm**; assistant still
    replies locally (*"The local SZM reasoning model is ready to help…"*); the direct solver check
    skips (or fails first in strict) instead of fabricating a number.
12. **Direct solver check (anti-stub):** `POST :8010/cad/mass-properties` for a 10 mm cube at
    7800 kg/m³ → **0.0078 kg** (expect 0.0078), doubled 10×10×20 → **0.0156 kg**, method
    **OpenCascade_GProp**, rel. error ≤ 1e-3.

## 4. Measured before/after table (7.003)

**Before** = issued product `86967f4b`, executed 2026-12-17 (values from
`docs/reports/7.003/evidence/`). **After** = expected once inputs 3.002/3.003/4.002/5.003/6.003
are integrated by the Set integrator — expectations from the input plans, *not* claimed as run.

| # | Check | Before — issued product (measured) | After — inputs integrated (expected) |
|---|---|---|---|
| 1 | Open example from File dialog | **BLOCKED — first failed step S3**, control absent [3.002] | Example opens, toast *Mixed-unit example opened* |
| 2 | 10:1 width ratio before edit | **10.0000 :1** (100.0 / 10.0 mm, spawned blocks) | 10 :1 via example parts (100 mm block / 10 mm cube) |
| 3 | Material with known density | **Al 7075-T6** selected (2810 kg/m³), saved as `m2` | Same + inspector density shown |
| 4 | Inspector mass = volume × density | BLOCKED — Part evidence region absent [3.003] | Displayed mass equals mm³ × kg/m³ × 1e-6 (self-checked in spec) |
| 5 | Assistant answers the mass locally | BLOCKED — part picker / recalculate absent [4.002] | Answer equals inspector mass (± display rounding) |
| 6 | Edit → expected mass change → updated answer | Edit reachable: **5.0000 :1** after 10→20 mm; mass ×2 + updated answer BLOCKED [3.003/4.002] | Volume ×2 → mass ×2; second answer matches new mass |
| 7 | Save / reopen keeps values | **100 / 20 mm** saved and reopened, material `m2` kept | Same, plus mass re-read after reopen |
| 8 | Gear outputs 240 vs 360 RPM | **240 RPM** (48T, 6:1) → **360 RPM** (32T, 4:1), survives reload | Same + *Compare ratio* baseline 240 / preview 360 [5.003] |
| 9 | M8 section measured pitch | BLOCKED — section control absent [6.003] | `measured-pitch` = **1.2500 mm** |
| 10 | Build identity from empty profile | **`UI 86967f4b9 · 2026-12-17`** | Same (identity regenerates per build) |
| 11 | Backend status capture | Chip **`BACKEND LIVE`**; kernel **`EXACT B-REP`** (cadquery 2.8.0) | Same |
| 12 | Service off → unavailable + editing intact | **`UNREACHABLE`** + *CAD kernel service not reachable*; edit **42 mm** saved; local assistant reply | Same |
| 13 | Real solver, no stubbing | **0.0078 / 0.0156 kg**, `OpenCascade_GProp`, rel. err ≤ 1e-3 | Same |
| 14 | Cloud blocked, local allowed | `fonts.googleapis.com` aborted; `127.0.0.1:8010` served | Same |

## 5. What "blocked" means here

`gateControl()` waits for the control; if it is missing it records `step / input / owner / probe /
revision` and, in default mode, skips the remainder of the success case with that annotation (the
first failed step is S3 — File → example — because every later input-dependent step sits behind
it). In `SZM_STARTER_STRICT=1` the same condition fails the test with the identical message. No
store injection, no mocked solver, no silent pass: the mock-only replay fails by construction
(T4 posts to the real service; T2/T3 read rendered values only).
