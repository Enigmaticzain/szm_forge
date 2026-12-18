# 10.023 return — Prove which frontend the installed executable contains

**Job** 10.023 (BUILD-DIFF) · **Owner role** Artifact investigator
**Status** Submitted for independent review — never self-approved.
**Base** `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` (origin/main at dispatch, clean worktree)
**Head** `9462013e61ea11b7d2c51a20f5d606446666f6a6` — deliverable head carrying the CLI, tests, fixtures, evidence and this report (branch `arena/624c6428-szm-forge`, PR [#93](https://github.com/Enigmaticzain/szm_forge/pull/93)). The code landed in `080a25b603e4310256b0baa3188073e5dd3ca397`; any later docs-only amendment is recorded in the PR.
**Date** 18 December 2026 (UTC)

## Scope actually written

| Path | Role |
|---|---|
| `scripts/verify_workshop_identity.py` | the read-only CLI (new) |
| `scripts/test_workshop_identity.py` | reserved tests (new) |
| `tests/fixtures/workshop_identity/**` | synthetic fixtures + manifest schema (new) |
| `docs/reports/10.023/**` | evidence, this report, `ci-hook.patch` (evidence dir per plan rule 3) |

Nothing else was edited. The CI hook touches five shared files **only as a
proposal**: `docs/reports/10.023/ci-hook.patch` (200 lines; `.github/workflows/full-build-release.yml`,
`scripts/package_bundle.sh`, `CMakeLists.txt`, `src/Core/CMakeLists.txt`,
`src/Core/Application.cpp`). `git apply --check` passes against this base.

### Base decision (delta report required by the brief)

The dispatcher’s default working commit was `999b7a9db…` (the Set 2 approved
product, `refs/pull/49/head`). It predates the Set 9 drawing and the combined
product, and at dispatch time **no combined Set 9 handoff existed yet** (9.001
was still open as PR #87). While review is pending the plan allows dispatch, so
this job ran on the newest published product, `1f637b3bc`, which contains the
Set 7 review, the defect register and the Set 10 assignments (#86).

**Update (2026-12-18): the combined handoff landed.** Issue #91 was solved after
an independent review of PR #84 (integrated Sets 2–5 product) and PR #87 (Set 9
drawing), a three-file union merge, and publication to `main` as
**`3cf23cb9059df6066145b50d64f2f23224df7cdf`** (both PR heads are ancestors of
`main`; PR #84 and PR #87 are MERGED). Full review, conflict-resolution log and
replay commands: [`set9-handoff-review.md`](set9-handoff-review.md). The brief’s
re-run against that SHA was executed on this branch with the handoff merged in:
`scripts/test_workshop_identity.py` → **24 passed**, full `scripts/` suite →
**67 passed + 23 subtests** (identical to the `1f637b3bc` results — nothing in
the CLI depends on the base beyond fixture paths), `scripts/plan.py --check` →
231 jobs / 67 sets.

## Outcome against the brief

- Read-only CLI accepting **candidate SHA, package, declared UI digest and
  extraction path** — plus optional `--manifest`, `--build-id`, `--json` and
  the `--print-declared-digest` helper the CI hook uses.
- Compares **installed served content and build ID to the manifest with the
  checkout unavailable**: extraction is confined to `--extract-dir`, the
  package is opened read-only, no git state is read (tests run with `cwd`
  outside the repository and with `GIT_*` stripped from the environment).
- **Exact CI hook as a proposal** — `ci-hook.patch`, validated and exercised
  in an isolated overlay (below).
- Prove list satisfied: stale UI under the correct file name, one changed
  byte and a mismatched candidate SHA each fail (tests + overlay controls).
- Original #84 job errors preserved; a clean combined Linux and frontend
  rerun is linked under *F28 comparison*.

## Active-caller trace (before editing)

Saved in [`evidence/baseline-before.md`](evidence/baseline-before.md):

- `src/Core/Application.cpp:179-181` — `reactUIPath = SZM_REACT_UI_PATH`
  (or `config.ThemePath`), then `APIManager::GetInstance().Initialize(8000, reactUIPath + "/dist")`.
- `src/WebAPI/FastAPIBridge.cpp:814` — `APIManager::Initialize`; `:2043`
  `g_Server->set_mount_point("/", uiDistPath)`; `:2044-2055` serves `index.html`.
- Second entry point `src/main.cpp:382` uses the header default
  `"new ui/dist"` (`src/WebAPI/FastAPIBridge.hpp:184`).
- The frontend the executable is wired to is a **compile-time input**:
  `src/WebViewer/CMakeLists.txt:33-34` sets
  `SZM_REACT_UI_PATH="${CMAKE_SOURCE_DIR}/new ui"`.
- `webui/dist` is served only by `webui/backend/server.js` (`run-web.sh`),
  never by the executable. The packaged bundle contains **both** frontends;
  only one is what the installed executable serves.
- Missing behavior recorded before editing: no `scripts/verify_workshop_identity.py`,
  and `grep 'identity/manifest\|SZM_BUILD_ID' scripts .github src CMakeLists.txt`
  matched nothing — no identity mechanism existed anywhere in the packaging path.

## The CLI

`scripts/verify_workshop_identity.py` (stdlib only, Python ≥3.9):

1. Validates the four contract arguments (40-hex candidate SHA, 64-hex
   declared digest; extract dir absent or empty — refused input leaves prior
   work untouched).
2. Detects format by magic: `tar.gz`/`tar`, `zip`, type-2 AppImage (ELF +
   `hsqs`); anything else → exit 3 with the fallback recorded
   (whole-package sha256 only). AppImage extraction uses `unsquashfs -o`
   at the detected squashfs offset — **the artifact is never executed**;
   without `unsquashfs` the verdict stays `incomplete` with the reason.
3. Extracts with path-traversal, absolute-path, drive-letter, link-escape
   and device-member refusals (exit 2).
4. Locates `SZM_Forge`, scans its bytes for a path-like string ending in
   `new ui` or `webui` (the embedded `SZM_REACT_UI_PATH`) → **which frontend
   the installed executable serves**; zero or multiple distinct tokens →
   `incomplete` (fail closed).
5. Maps that token to the packaged served root (`<frontend>/dist`, with the
   AppImage `usr/share/szm_forge/ui` layout as the documented fallback) and
   computes `sha256-tree-v1`: SHA-256 over `relpath\0file_sha256\0` records
   in ascending POSIX relative-path order (a total order, independent of
   traversal order).
6. Reads the in-package `identity/manifest.json`
   (schema `szm-forge-workshop-identity/v1`) and the embedded
   `SZM_BUILD_ID=<value>` marker.
7. Runs the comparisons; any failure → exit 1; missing dependency → exit 3;
   bad input → exit 2. The JSON report always carries package sha256
   (package digest for F28), fallbacks and limitations.

Exit codes: **0 verified · 1 mismatch · 2 invalid input · 3 incomplete.**

## Reproduction commands

From the product root (project environment: any Python ≥3.9; this host used
Python 3.11.2 with pytest 9.2.0 in an isolated venv because the host has no
system pytest):

```sh
# reserved tests (the brief's exact command)
python3 -B -m pytest -q scripts/test_workshop_identity.py

# surrounding suite
python3 -B -m pytest -q scripts/

# same suite without pytest
python3 -B -m unittest scripts.test_workshop_identity
```

Full CLI replay on a real package (what the CI hook step runs; overlay
session recorded in `evidence/`):

```sh
UI_DIGEST="$(python3 -B scripts/verify_workshop_identity.py --print-declared-digest 'new ui/dist')"
python3 -B scripts/verify_workshop_identity.py \
  --candidate-sha "$GITHUB_SHA" \
  --package dist/szm-forge-linux-x86_64.tar.gz \
  --declared-ui-digest "$UI_DIGEST" \
  --extract-dir "$TMPDIR/szm-identity-extract" \
  --json
```

## Test counts (including skips)

| Run | Result |
|---|---|
| `pytest -q scripts/test_workshop_identity.py` | **24 passed, 0 skipped** (exit 0) |
| `pytest -q scripts/` after the change | **67 passed, 23 subtests** (exit 0) |
| same command before the change (baseline) | 43 passed, 23 subtests (exit 0) |
| `python3 -B -m unittest scripts.test_workshop_identity` | 24, OK (exit 0) |
| Skips | **0 on this host.** `test_appimage_without_unsquashfs_is_incomplete` runs here (no `unsquashfs`); it self-skips only where `unsquashfs` exists, where live extraction belongs to the integration replay. |

Details: [`evidence/test-runs.txt`](evidence/test-runs.txt).

## Before and after evidence

**Before** — [`evidence/baseline-before.md`](evidence/baseline-before.md):
the CLI did not exist; no manifest/build-id mechanism; served path is
compile-time only. The failing measurement (file missing) was saved before
any edit.

**After** — overlay exercise of the *actual proposal* in an isolated product
root (`/tmp/overlay10023`, built from this base plus `ci-hook.patch`; a
cp-based `rsync` stand-in was needed because this host has no rsync — CI
installs the real one):

| Step | Command | Result |
|---|---|---|
| Package with hook | `SZM_CANDIDATE_SHA=1f637b3b… SZM_BUILD_ID=50130655084.1.1f637b3b… ./scripts/package_bundle.sh --build-dir build-final --output-dir dist` | exit 0; 15 MB bundle; `identity manifest written: candidate_sha=1f637b3b… ui_digest=8157321a…` ([log](evidence/overlay-package-bundle.log)) |
| Declared digest from checkout | `--print-declared-digest 'new ui/dist'` | `8157321a832423c83d83b7cb93f184db5fb51638e59b80439cf007bc8dd72a7f` (1 file, 12,337,277 bytes — the committed built `index.html`) |
| Workflow verify step | verify tarball with that digest | **exit 0, verdict `verified`**, frontend `new ui`, embedded build id matched, 6/6 comparisons true ([json](evidence/overlay-verify-pass.json), [human](evidence/overlay-verify-pass-human.txt)) |
| Control: stale declared digest | wrong `--declared-ui-digest` | exit 1 `mismatch` ([json](evidence/overlay-control-stale-declared.json)) |
| Control: mismatched candidate SHA | `--candidate-sha 0000…0001` | exit 1, only `candidate_sha_matches_manifest` fails ([json](evidence/overlay-control-wrong-sha.json)) |
| Control: one changed byte | flip one bit of packaged `new ui/dist/index.html`, same file name | exit 1 `mismatch` ([json](evidence/overlay-control-changed-byte.json)) |
| Baseline package without the hook | re-tarred bundle with `identity/` removed | exit 3 `incomplete`, reason names the missing manifest, measured digest still reported ([json](evidence/overlay-baseline-no-manifest.json)) |

Fixture-level controls (stale UI under the correct file name, changed byte,
mismatched SHA) are additionally locked in as tests so a reviewer can repeat
all three in one command.

## Source decision

No Forge implementation existed (baseline), so the CLI is implemented
independently from the documented behavior above. Pinned sources were
verified against the [source ledger](../../engineering/REUSE.md):

- [appimagetool · `main (int argc`](https://github.com/AppImage/appimagetool/blob/11d54c9acc7f246df1398050a4b880314ac76862/src/appimagetool.c#L935)
  (ledger blob `02702efd…`, [MIT terms](https://github.com/AppImage/appimagetool/blob/11d54c9acc7f246df1398050a4b880314ac76862/LICENSE)).
  Read for the type-2 AppImage layout (ELF + embedded squashfs) that the
  format detection mirrors. **No code copied**; MIT triggers no copyleft
  obligation here. **Rejected:** running appimagetool or the AppImage itself
  to inspect contents — the brief and the REA procedure require read-only
  inventory without executing the artifact; the CLI uses `unsquashfs -o`
  and records the fallback when it is unavailable.
- [upload-artifact · `uploadArtifact(`](https://github.com/actions/upload-artifact/blob/cf430e030ddbb5b0abf93d22962f4752f3646cd9/src/upload/upload-artifact.ts#L85)
  (ledger blob `432ec11d…`, MIT). Consulted for how CI artifacts are wrapped
  (ZIP) — the reason `.zip` is a first-class input format. **No code
  copied**; **rejected:** any re-upload/retention behavior (out of job).

## Skill action

- **szm-feature-reconstruction** (control checkout): traced
  command → handler → store → output (trace above), captured the failing
  measurement before editing, then chose “Forge already ships the
  capability? no → implement independently from documented behavior” and
  proved parity with differential fixtures. Call sites named: `Application.cpp:181`
  → `FastAPIBridge.cpp:814/2043` → `CMakeLists` input `SZM_REACT_UI_PATH`.
- **reverse-engineer-anything** via the Forge adapter on an owned fixture
  package: `rea-agents@7.1.0` installed in an isolated tools dir outside
  Git after `npm view` matched the pinned integrity
  `sha512-hUVnKHWF5V2E6S8qFzNsCb80Zy4agVynuv1+4ZzHV0Wt8vVZx2M3OESjrOKORLi5fPYysCnWhAoz4mh+obBkFg==`
  exactly. The CLI then refused to run: *“REA requires Node.js 22.x
  (>=22.23.4)…”* — host has 22.22.3 ([result](evidence/rea-adapter-result.json)).
  **Recorded: REA inventory did not run; no version gate was bypassed.**
  Documented fallback actually run, with an independent reader:
  - Python `tarfile` vs GNU tar 1.34 member lists — equal after normalizing
    directory trailing slashes (12 members);
  - `index.html` sha256: Python `c0569d5b…` == `tar -xOzf | sha256sum`
    `c0569d5b…`;
  - package sha256: Python `9d9b6e75…` == `sha256sum` `9d9b6e75…`
    ([json](evidence/independent-readers.json)).

## F28 comparison (original errors preserved, new rerun linked)

Original errors, re-fetched from the API on 2026-12-18
([`evidence/pr84-original-job-errors.md`](evidence/pr84-original-job-errors.md)):

- Head `6c89ea7b9f2013a88797ccb5a8ef85075208d378` (#84).
- Run [50130664679](https://github.com/Enigmaticzain/szm_forge/actions/runs/50130664679)
  “SZM Forge Pipeline”: *Build React Frontend* **failed at step 8
  “Test UI (E2E)”**; siblings *Build C++ Engine* and *Test Python AI Engine* passed.
- Run [50130655084](https://github.com/Enigmaticzain/szm_forge/actions/runs/50130655084)
  “Full App Build & Release”: *Build Full App (Linux x86_64)* **failed at
  step 8 “Build and test new ui (Workshop 3D)”**; *Publish verified tag
  release* skipped.
- Remote log archives still redirect to `productionresultssa*.blob.core.windows.net`,
  unreachable from this sandbox; annotations endpoint returns 404 — same
  inaccessible-log condition SET_7 recorded. The failing **step names,
  conclusions and head** above are therefore the preserved original errors.

New combined rerun on the deliverable head `9462013e61ea11b7d2c51a20f5d606446666f6a6`
(no product files changed by this job — only the three in-scope additions
plus this evidence directory):

- **Linux** — [run 50228175100](https://github.com/Enigmaticzain/szm_forge/actions/runs/50228175100)
  “Full App Build & Release”, job *Build Full App (Linux x86_64)*:
  **success, 27/27 steps, 0 failed** (04:55:03Z → 05:05:53Z). Uploads
  artifact `szm-forge-linux-x86_64`, 97,733,202 bytes, ZIP digest
  `sha256:14c6712022604c2235b90e247d0636b1eec3cf6162fd90e3d9a4d623bbbd7f57`
  (artifact id 17196428497) — the package digest half of F28.
- **Frontend** — [run 50228181642](https://github.com/Enigmaticzain/szm_forge/actions/runs/50228181642)
  “SZM Forge Pipeline”: **success** — *Build React Frontend* 11/11 steps
  (includes “Test UI (E2E)”, the step that failed on #84), *Test Python AI
  Engine* 9/9, *Build C++ Engine* 7/7, 0 failed.
- Same-head checks: [Repository hygiene](https://github.com/Enigmaticzain/szm_forge/actions/runs/50228181646)
  success, [Verify Engineering Stack](https://github.com/Enigmaticzain/szm_forge/actions/runs/50228181685)
  success, [SZM Forge Integration Checks](https://github.com/Enigmaticzain/szm_forge/actions/runs/50228175141)
  success.
- Process note (preserved, not hidden): the first Linux run on
  `080a25b60` ([50227747203](https://github.com/Enigmaticzain/szm_forge/actions/runs/50227747203))
  was **cancelled** by the workflow’s `cancel-in-progress` concurrency
  group when the report commit pushed minutes later; its frontend
  counterpart [50227791594](https://github.com/Enigmaticzain/szm_forge/actions/runs/50227791594)
  had already completed **success** (3/3 jobs) on that head. The reruns
  above are the clean combined Linux + frontend pair for the deliverable.

Both original #84 failing steps (“Test UI (E2E)”, “Build and test new ui
(Workshop 3D)”) now pass on this head; the run links above are the rerun
evidence F28 asks for. F28 itself stays open until the integrator repeats
these on the *combined* Set 10 SHA together with the starter, offline
budget and rollback replays.

## Exact integration steps

1. **Registration diff.** Apply `docs/reports/10.023/ci-hook.patch` with
   `git apply docs/reports/10.023/ci-hook.patch` (verified:
   `git apply --check` passes on this base). Shared-file ownership: the
   workflow and `scripts/package_bundle.sh` belong to the packaging writers
   (10.001/10.002) and CMake/`src` to the release owner — route the patch
   through those owners exactly as the parallel-work rules require; do not
   let a worker edit them directly. Files:
   - `CMakeLists.txt` — `SZM_BUILD_ID` cache string (default `dev`).
   - `src/Core/CMakeLists.txt` — `target_compile_definitions(SZM_Core PRIVATE SZM_BUILD_ID="${SZM_BUILD_ID}")`.
   - `src/Core/Application.cpp` — `#ifndef` fallback + one startup print so
     the launched package reports its identity (input 7.003’s “displayed
     build identity”).
   - `scripts/package_bundle.sh` — writes `identity/manifest.json`
     (requires `SZM_CANDIDATE_SHA`, `SZM_BUILD_ID` env; fails closed).
   - `.github/workflows/full-build-release.yml` — passes
     `-DSZM_BUILD_ID=${run}.${attempt}.${sha}`, exports the two env vars to
     the package step, adds the bundle verify step, writes the AppImage
     manifest at `usr/share/szm_forge/identity/` (served path `ui`), adds
     `squashfs-tools`, and verifies the AppImage before upload.
2. **Syntax gates already run on the overlay copies:** `bash -n
   scripts/package_bundle.sh` OK; `yaml.safe_load` of the workflow OK (24
   steps); `bash -n` of each new `run:` block OK. The CMake/C++ lines were
   **not compiled here** (no cmake/toolchain on this host) — the first full
   CI build after applying the patch is their compile check.
3. **Replay of the hook** (isolated overlay, already executed — commands in
   *Before and after evidence*): package with env → `--print-declared-digest`
   → verify (exit 0) → three negative controls (exit 1 each) → no-manifest
   baseline (exit 3).
4. **Reviewer acceptance replay** (independent, clean state, combined SHA):
   ```sh
   git fetch origin && git worktree add --detach ../review-10.023 <COMBINED_SHA>
   cd ../review-10.023
   python3 -B -m pytest -q scripts/test_workshop_identity.py     # expect 24 passed
   python3 -B -m pytest -q scripts/                              # expect 67 passed, 23 subtests
   ```
   Then repeat one control by hand: rebuild a fixture package, replace a
   single byte under `new ui/dist/`, re-run the CLI, record the first failing
   assertion (`served_digest_matches_manifest`) and the measured digest.
5. **Post-download verification (F19/F28):** when 10.002 re-adds the
   artifact retrieval step, run the same verify command against the
   *downloaded* `szm-forge-linux-x86_64.tar.gz` with the digest recorded at
   build time (`${RUNNER_TEMP}/szm-ui-digest.txt`) — checkout still
   unavailable on that runner step.
6. **Held for the integrator:** rebuild both UIs, run the frontend and Linux
   jobs on the combined SHA, match installed build ID and package digest
   (this CLI), then replay the starter (F27/10.010), the offline budget
   (10.024) and rollback (10.002). F28 closes only after all of that.

## Remaining defects and limits (kept open, never closed here)

- **F28** remains open: this job supplies the identity half (measurement +
  hook) and preserves the original errors; the combined rebuild/replay and
  the starter/benchmark/rollback repeats belong to the integrator, 10.002,
  10.010 and 10.024.
- Static inspection only: the CLI never executes the package. Runtime
  resolution of `config.ThemePath`, the native-UI fallback when
  `ReactUIManager::Initialize` cannot find `<path>/package.json` (packaged
  bundles ship only `dist/`), and which bytes an *actually launched*
  install serves are launch-time questions for 10.002/11.001. The CLI
  states this limitation in every verdict.
- The embedded `SZM_REACT_UI_PATH` is the **build-tree absolute path**; on a
  machine without that path the executable’s compiled-in default cannot
  resolve. The identity hook makes this visible (the scan reports the exact
  embedded string) but does not fix path resolution — out of scope here.
- REA inventory blocked by the host Node version (above) — not bypassed.
- AppImage live extraction untested on this host (`unsquashfs` absent);
  covered by the skip-and-fallback test and, after the hook, by CI where
  `squashfs-tools` is installed.
- `--print-declared-digest` reads a checkout dist by design (it *is* the
  checkout-side declaration); verification mode never does.

## Independent acceptance checks (for the reviewer)

1. Repeat the proof on the combined SHA from a clean worktree using the
   commands in *Integration steps* 4; compare the measured digest in the
   JSON report to `--print-declared-digest` output — they must be equal
   (units: 64 lowercase hex, algorithm `sha256-tree-v1`).
2. Failing control without corrupting prior work: run
   `test_nonempty_extract_dir_is_rejected` and
   `test_package_bytes_are_never_modified` (package sha256 before/after);
   reopen the JSON report in a second process (`test_second_process_repeats_the_same_verdict`).
   Unavailable dependencies stay visible: run the CLI on any package without
   `identity/manifest.json` and confirm verdict `incomplete` (exit 3), not
   `verified`.

## Handoff

- Skill action, source revision/terms, reuse decision, changed paths,
  runnable comparison, expected vs observed values and failing controls are
  all above and in `evidence/`.
- `scripts/repo_guard.py` run for the declared scopes at handoff (result
  recorded in the PR).
- CI: PR [#93](https://github.com/Enigmaticzain/szm_forge/pull/93) (draft).
- Set 9 combined handoff review + publication (issue #91):
  [`set9-handoff-review.md`](set9-handoff-review.md), handoff SHA
  `3cf23cb9059df6066145b50d64f2f23224df7cdf` on `main`.
- **This report does not accept the job.** Review and acceptance are
  recorded separately by the release owner per the plan.
