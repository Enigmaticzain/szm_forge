# Independent review · assignments 001 and 002

**14 December 2026 · Reviewer role: independent QA (not the author, not the release owner).**

Reviewed revision: `86967f4b900bfefca1635a841a4810d6dd13e23f` (PR #48 head)
Git tree: `a47ff477d175814a097c3e418a10571e999038ce`
Parent line: `c4f1164e5` (= PR #47 head) → `7500c4838` (recovered plan)

## 1. Status of the owner decision — nothing is recorded

The task asked to verify the release owner's acceptance of 001 and 002. **No such
acceptance exists.** Checked:

| Location | Result |
| --- | --- |
| PR #48 reviews | 0 |
| PR #48 review comments / discussion | 0 comments |
| `release.json` on every branch carrying the plan | `approved_base: null` everywhere |
| `schedule.csv` rows 001 and 002 | both still `In review`, head SHA `1fe3f14b9` |

Branches checked for `release.json`: `fix/sketch-profile-closure-2026-12-13`,
`recovery/fix-f11-f12-2026-12-13`, `docs/assignment-readiness-2026-12-13`,
`fix/release-candidate-hardening-2026-12-13`,
`integration/release-candidate-2026-12-13`, `integration/release-2026-12-12`,
`main`. Only the two head branches carry the file, and both hold `null`.

Consequence: this is a **reviewer recommendation**, not an acceptance. Only the
release owner writes `approved_base`, `approval_evidence` and the per-card
decisions. 003, 004 and 006 remain gated because their prerequisite reads
`001, 002` and `dispatch.py` requires prerequisites to read `Accepted`.

Note that the recorded head SHA `1fe3f14b9` on both rows is **not** the reviewed
`86967f4b9`. The owner must decide which SHA is the receiving commit before any
row can be accepted.

## 2. Common base — ancestry verified

`01ec46730` (main) is **not** an ancestor of `86967f4b9`; the reviewed commit
descends from the PR #47 integration line. `c4f1164e5` (PR #47 head) **is** an
ancestor of `86967f4b9`, so PR #48 is a clean linear stack on #47 and contains
`7500c4838`. The PR #46 head was not replayed and the original assignment
branches were not merged.

Tree identity was resolved two independent ways (`git rev-parse HEAD^{tree}` and
the root `tree` record of the commit object). Both returned
`a47ff477d175814a097c3e418a10571e999038ce`, matching the reviewed tree. A new
merge commit would need its own identity check.

## 3. Assignment 001 — independent checks

| Check | Command | Observed | Verdict |
| --- | --- | --- | --- |
| Entry point runs, second checkout resolves identical tree | `python3 scripts/forge_dev.py doctor` in a detached worktree at the reviewed SHA | Clean worktree, HEAD `86967f4b9`, tree `a47ff477…`, three tools unavailable (`cmake`, `ctest`, CV/solver binaries) reported explicitly rather than silently | pass |

Acceptance check 1 ("a second checkout resolves the identical tree and starts
the same interface") is supported for the tree half by the worktree above. The
"starts the same interface" half was carried by the PR #48 build evidence on
`49174704825`; I did not rebuild the desktop UI here.

Acceptance check 2 ("a moved UI path or missing optional CAD kernel produces an
explicit entry in the manifest") — `doctor` does name missing tools explicitly.
The UI path is still `new ui/` in this tree, so the PR #22 rename is not in
effect.

**Unmet:** step 4 of the card — naming a person and a fallback for the Linux
reference machine, VR headset, AR-capable device, engineering review and
rights-cleared measured dataset. No such record exists anywhere in the reviewed
tree; the only text on the subject is an instruction in `README.md`, not a
reservation. This is the release owner's action and cannot be invented by a
reviewer.

## 4. Assignment 002 — independent checks

The fixture pack was measured with readers that do **not** import the generator
or the project oracle: `ezdxf` for DXF and a separately installed
`occt-import-js` WASM build for STEP.

| Case | Expected | Observed independently | Verdict |
| --- | --- | --- | --- |
| `square_10mm.dxf` | 10 × 10 mm, 100 mm² | 10.0000 × 10.0000 mm, 100.0000 mm² (`$INSUNITS`=4) | pass |
| `square_100mm.dxf` | 100 × 100 mm, 10,000 mm² | 100.0000 × 100.0000 mm, 10,000.0000 mm² | pass |
| `square_1inch.dxf` | 25.4 × 25.4 mm, 645.16 mm² | 25.4000 × 25.4000 mm, 645.1600 mm² (`$INSUNITS`=1) | pass |
| `cube_10mm.step` | 10 mm cube, 1,000 mm³, 1 solid | 10×10×10 mm, 999.9999999999999 mm³, 1 solid | pass |
| Fixture hash integrity | all four match `manifest.json` | 4/4 `sha256` MATCH | pass |
| Control plate volume | 36,000 mm³ | 36,000.0000000000 mm³ (recomputed) | pass |
| Drilled reference | 36,000 − π·4.5²·6 | 35,618.296492588837 mm³; manifest states 35,618.29649258884, delta **0.000e+00** | pass |
| Oracle suite | 9 tests | 9 passed | pass |
| Oracle CLI on the good pack | `ok: true` | `ok: true`, 0 discrepancies, exit 0 | pass |

**Acceptance check 2 (deliberate failure case).** Relabelling the 100 mm USD
square to `metersPerUnit = 1` produced `ok: false`, exit **1**, with three
discrepancies recorded against measured values:

```text
usd.meters_per_unit      expected 0.001  actual 1.0
usd.world_bounds_mm[1][0] expected 100   actual 100000.0
usd.world_bounds_mm[1][1] expected 100   actual 100000.0
```

This is the required 1,000× scale error, caught from measured geometry rather
than from the label.

**Scope limit.** The environment here had the mesh runtime only; `cadquery`/OCP
was not installed, so the exact B-Rep path and the native bridge were not
exercised. The exact-vs-tessellated split was covered by the PR #48 hosted run.
The plate numbers prove the fixture and oracle, not a working two-plate
assembly — that is 020 and remains on hold.

## 5. Recommendation to the release owner

- **001** — recommend accept for the tree/entry-point scope. Record the named
  human and fallback for the Linux reference machine, VR headset, AR device,
  engineering review and dataset, or record the card as accepted with those
  reservations explicitly listed as open.
- **002** — recommend accept within the stated measurement scope. Delivered
  checks pass on the exact geometry I could measure; assembly behaviour and
  physical performance stay separate.
- **003, 004, 006** — hold at existing submissions. Their prerequisites must
  read `Accepted` first; they were not relaunched and no dependent work started.
- **007, 015, 020** — stay blocked. No prerequisite has been accepted.

## 6. Reproduction

```bash
git worktree add /tmp/reviewed 86967f4b900bfefca1635a841a4810d6dd13e23f --detach
cd /tmp/reviewed
python3 scripts/forge_dev.py doctor
pip install ezdxf usd-core fastapi httpx pytest
pip install -r cad_service/requirements-mesh.txt
npm install --prefix /tmp/occt-tmp occt-import-js@0.0.23
ln -s /tmp/occt-tmp/node_modules/occt-import-js "new ui/node_modules/occt-import-js"
python3 -m pytest tests/test_metrology_oracle.py -q      # 9 passed
python3 scripts/check_metrology.py --pack-dir tests/fixtures/metrology
```
