# 11.003 · Retest the seven-set workflow on the downloaded build

**Owner** Independent package verifier · **State** automation landed, downloaded-build replay **blocked** in this environment · **Never self-approved**

| | |
|---|---|
| Base | `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` (`main`, branch `arena/9b7cc572-szm-forge`) |
| Head | the tested revision recorded in [`return.json`](return.json) (`tested`) |
| Product issued | execution batch 11; the combined Set 10 build `b820db30d80e690c9a2c93386ebfff835a00dc05` pinned in [`build-ledger.json`](build-ledger.json) |
| Scope | `scripts/verify_starter_package.py` · `tests/test_starter_package.py` · `docs/reports/11.003` |
| Reproduction | `.venv-test/bin/python -B -m pytest -q tests/test_starter_package.py` |
| Tests | **29 passed, 0 failed, 0 skipped** (`evidence/06-test-run.txt`) |
| Verdict on the downloaded build | `incomplete` (exit 3) — no gate was allowed to become a pass (`evidence/02-verdict-pinned-incomplete.json`) |

The decision record `agent_plans/record.json` is untouched: the tool hashes it before and
after every run and reports `untouched: true`. No receipt in this folder is an acceptance.

## What landed

`scripts/verify_starter_package.py` is the missing verification path from the installed
build to an ordered receipt:

1. **Job code → build digest first.** `--job-code` resolves through the pinned
   [`build-ledger.json`](build-ledger.json) *before* any starter result is read. An unknown
   code, a conflicting ledger entry or a requested SHA that differs from the resolution stops
   the run (exit 2). A receipt can therefore never be attached to the wrong build.
2. **Package identity** reuses job 10.023's independent reader
   (`scripts/verify_workshop_identity.py`): archive extraction, embedded `SZM_BUILD_ID`
   marker, `identity/manifest.json`, `sha256-tree-v1` digest of the served frontend. This job
   adds the ledger comparisons (archive digest, UI digest, expected build id) and fails a
   stale UI under the correct filename, a changed package byte and a foreign build id.
3. **Real service-on replay** (`--connected-evidence` or `--run-replay`) gates the 10.010
   measurement ledger: 17 mandatory steps with `pass` status, four evidence files
   (`connected-release`, `connected-reachable-controls`, `connected-independent-check`,
   `negative-control`), `SZM_STARTER_STRICT=1`, the resolved revision, zero failed and zero
   blocked steps, and a measurement row behind every step. A skipped Playwright test writes no
   file, so a skip can never look like a pass.
4. **Service-off recovery** gates the `degradation` ledger (`F0`–`F3`) the same way.
5. **Independent assembly inspection.** `--assembly` recomputes volume, mass, world bounds and
   the envelope from the persisted document (partContract definitions/occurrences, or legacy
   `bodyParts`), resolves densities from the document before any catalogue default, and keeps
   an unknown unit, an unknown density or an unsupported shape **unknown**. It rejects a joint
   that references a missing part, a wrong-hand bolt/nut pair, a stale result whose
   `shapeRevision`/`materialRevision`/unit no longer matches its part, and a mass or envelope
   that disagrees with the stated independent value.
6. **Ordered receipt candidates** for `F18` and `F20`–`F28` (ten rows, stable order) with the
   build identity, every observation and its source, the failures, hashed evidence links, the
   reviewer and `decision: candidate` / `promotion: withheld`.

Nothing in the tool writes a decision, promotes a task or suppresses a skip.

## The two gates that must fail, and do

| Control | Input | Observed |
|---|---|---|
| Skipped mandatory test | one of four connected evidence files removed | exit 1, `first failing step: S0 … [missing]`, reason names the missing test |
| Blocked step in strict mode | `S8` recorded `blocked` | exit 1, first failing step `S8`, blocked list printed |
| Fabricated solver success | `X1` source rewritten to `stubbed solver fixture` | exit 1, `fabricated-solver-success` finding |
| Mass mismatch / stale field after reload | `S7` mass unchanged after a 2× volume edit, reopened witness width 100 mm | exit 1, `measurement-mismatch` findings |
| Pass with no measurement | `S10` rows removed | exit 1, `pass-without-measurement` |
| Tampered tally | declared `passed: 99` | exit 2, `tally does not match its outcomes` |
| Stale UI under the correct filename | one served asset rewritten, archive rebundled | exit 1, `served UI digest … does not match the pinned digest` |
| Changed package byte | one byte appended to the archive | exit 1, `does not match the pinned job code digest` |
| Wrong build id | self-consistent package built with another `SZM_BUILD_ID` | exit 1, `build_id_matches_expected` |
| Evidence from another build | connected files recorded on a different revision | exit 1, `wrong build id` |
| Bad mate | owned `two_plate_incompatible_missing_part.v1.json` | exit 1, `references missing parts ['plate-B']` |
| Wrong hand | owned `two_plate_incompatible_wrong_hand.v1.json` | exit 1, `bolt is right-hand but the nut is left-hand` |
| Stale result after reload | result keyed to `shapeRevision 1`, part at `2` | exit 1, `stale field after reload` |
| Unknown density | part with a material the document does not define | mass `null`, stated total rejected as `unknown mass` |
| Legacy row without a unit | `artifacts/assignment-007/historical-no-unit.szm-project.json` | read as the historical metre frame, `unit_known: false`, F23's `R23-units` stays unevidenced |
| Set 7 measurement files | `docs/reports/7.003/evidence/service-on` | exit 2: they carry no strict flag, no step ledger and no build binding (`evidence/04-old-evidence-rejected.txt`) |

## Before and after

| | Before (base `6515c4f`) | After |
|---|---|---|
| Automation | `scripts/verify_starter_package.py` absent (`git cat-file` exit 128) | present, read-only, reuses the 10.023 reader |
| Reserved tests | `tests/test_starter_package.py` absent | 29 tests, 29 passed, 0 skipped |
| Can a starter pass while a step was skipped? | yes — nothing gated the ledger | no: missing file, missing step, blocked step and missing measurement each fail |
| Can a result be attached to the wrong build? | not checked anywhere | job code resolves to the digest first; foreign build id, foreign evidence and stale UI fail |
| Edited assembly inspection | ad hoc, per track | recomputed masses/bounds/envelope, bad mate, wrong hand, staleness and unknown values |
| Receipt for the combined build | none | ten ordered candidates, withheld (`receipts.md`) |

The missing behaviour was measured before editing:
[`evidence/00-baseline.txt`](evidence/00-baseline.txt). It shows the scoped paths absent on the
base, no pytest-importable starter automation anywhere in `scripts/` (the only starter logic is
the Playwright spec, which exports attachments but no gate), and the reserved test path unable
to run.

## Why the downloaded-build replay did not run here

The environment is honest about it rather than substituting a fixture:

* The pinned artifact `17266345051` exists and has not expired
  (`102,198,410` bytes), but `gh run download` is redirected to
  `productionresultssa1.blob.core.windows.net`, which this sandbox's egress allowlist refuses
  (`evidence/01-artifact-download.txt`). No bytes, so the package gate reports `unavailable`.
* No Chromium and no Playwright browser cache are installed, and the browser CDN is outside the
  allowlist, so the real service-on and service-off replays cannot be driven here. `run_replay`
  reports `Incomplete` with the exact command instead of pretending to run.
* `unsquashfs` is absent, so an AppImage cannot be extracted here either — the documented
  FUSE/AppImage limitation.

**Labelled fallback actually run** (`evidence/03-local-fallback-verdict.json`): an archive
rebuilt from this branch's own `new ui/dist` plus the packaged markers, with its own ledger. It
exercises extraction, the manifest comparison, the embedded build id and the served-tree digest
— and the package gate passes on it — but it is **not** the downloaded artifact and no receipt
may cite it. The remaining gates stay `unavailable`, so the verdict is still `incomplete`.

## Skill and source decisions

* **Skill** `szm-feature-reconstruction` plus `reverse-engineer-anything`: inventory only the
  owned artifact, compare bytes/type/manifest with an independent reader, record the
  unsupported formats and the fallback that actually ran (above). Byte-level readers are the
  10.023 verifier, `tarfile`, `hashlib` and the JSON codec — nothing from the package is
  executed.
* **Reuse — appimagetool `main (int argc` (MIT, GPL-compatible reference)**: studied for the
  type-2 AppImage layout (`offset`/`unsquashfs -o`) that the 10.023 extractor models. Not
  vendored; no code copied. Rejected re-implementing squashfs here.
* **Reuse — Playwright `tracing.ts start` (Apache-2.0)**: the spec already traces into
  `SZM_STARTER_EVIDENCE_DIR`; this job consumes those files and never re-implements tracing.
  Rejected a second runner that would duplicate the 10.010 spec.
* **Rejected**: deriving expected values from the artifact under test (the failure mode F28
  names), trusting the branch label instead of the embedded build id, and treating a blocked
  step as a skip. All three are now failing controls.

## Remaining work and exact next steps

1. **Replay on a machine with normal egress** (owner: independent verifier with a laptop, or
   whoever holds a copy of the pinned bytes). From a product checkout at the resolved SHA:
   ```sh
   gh run download 50378905011 -n szm-forge-linux-x86_64 -D ~/szm-replay
   printf '%s  %s\n' b4e4c1a6b27f3aee1590c71d85a8c5e57729e683e6362904b38ebd4e322003bd \
     ~/szm-replay/szm-forge-linux-x86_64.tar.gz | sha256sum -c -
   (cd "new ui" && npm ci && npx playwright install chromium)
   python3 -B -m uvicorn cad_service.main:app --host 127.0.0.1 --port 8010 &
   python3 -B scripts/verify_starter_package.py \
     --build-ledger docs/reports/11.003/build-ledger.json \
     --job-code set10B/linux-x86_64/tar.gz \
     --package ~/szm-replay/szm-forge-linux-x86_64.tar.gz \
     --extract-dir ~/szm-replay/extracted \
     --run-replay --ui-root "new ui" --replay-evidence-dir ~/szm-replay/evidence \
     --assembly <the edited bolted-plate .szm-project.json saved by the run> \
     --observations docs/reports/11.003/observations.template.json \
     --reviewer "<independent reviewer>" \
     --receipts-dir docs/reports/11.003/evidence/receipts-replayed
   ```
   Stop the service and repeat with `SZM_STARTER_SERVICE_OFF=1` (or the second half of
   `docs/development/ENGINEERING_STARTER.md`). A strict connected run must be four passes with
   zero failures and zero skips; the degradation run one pass.
2. **Fill `observations.template.json`** from the tracks that own the non-starter checks
   (`R18-*`, `R20-unit`, `R21-*`, `R22-*`, `R23-offset`, `R24-*`, `R25-*`, `R26-*`). Empty rows
   leave their receipt withheld by design.
3. **Reviewer** replays the exact `tested` revision from clean state, re-runs the reserved suite
   and checks the recorded numbers/units; the release owner alone promotes.
4. Nothing to integrate: the scope is two new files plus this report folder, and no shared
   registration, CMake, schema or workflow file was touched. `.github/workflows/agent-return.yml`
   needs no change.

## Defects and limits

* No new product defect is claimed or closed. F18 and F20–F28 stay open until the replay above
  runs on the downloaded bytes; this report only supplies the gate that can decide them.
* The receipt set intentionally has no `accepted` state. Ten candidates, zero promotions.
* The assembly reader judges what the document carries: it does not evaluate contact, clamping
  or fatigue, and it treats `plate` as a box extent (recorded in `volume_basis`).
* Rollback: delete `scripts/verify_starter_package.py`, `tests/test_starter_package.py` and
  `docs/reports/11.003/`; nothing else references them.
