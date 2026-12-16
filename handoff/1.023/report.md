# 1.023 — Bolted-joint case preparation

**Disposition: evidence/fixture return only; no joint implementation or acceptance.**

Eight cases are supplied in [`joint_cases.json`](joint_cases.json), with a small
[`replay.py`](replay.py) diagnostic runner. The existing persistence and nominal
thread checks pass within the scope below. A wrong-hand pair produces a real
incompatibility and a nonzero diagnostic exit. **Inverted-direction mate
refusal, hardware installation and an atomic mate commit remain unverified.**
No work on 5.002 was started and no owner decision was recorded.

## Identity, authorization and drift

| Item | Recorded value |
| --- | --- |
| Job / role | 1.023 / Joint verification engineer |
| Delivery branch | `arena/a9802f68-szm-forge` |
| Clean control checkout at start | `3d753bb174c902f7de9cc3dc02c317d8dab2e944`, equal to fetched `origin/main` |
| Issuing command | `python3 -B scripts/plan.py --prompt 1.023` — exit **0**, Set 1 open |
| Approved and tested product SHA | `86967f4b900bfefca1635a841a4810d6dd13e23f` |
| Product tree | `a47ff477d175814a097c3e418a10571e999038ce` |
| Experiment worktree | `/tmp/szm-forge-1.023-product`, **detached** at that SHA |
| PR #48 head, checked initially and refreshed | `86967f4b900bfefca1635a841a4810d6dd13e23f` |
| Last remote observation | **2026-12-16 06:33:40 UTC** |
| Pin-to-head drift | **None**; `git diff --name-status PIN FETCH_HEAD --` produced no paths, exit **0** |
| Independent reviewer | Not assigned; release owner must appoint someone other than the author |

Local status, full HEAD and `git worktree list --porcelain` were recorded before
experiments. The control checkout began clean. Product tracked files remain
unchanged. Only `handoff/1.023/` is delivered; no shared-path patch is proposed.
The current plan was reissued successfully after the final remote refresh.
Conclusions apply to the product SHA above, not to main's different product
files, another PR, or an eventual merged tree.

### Accepted inputs only

- **005**, `agent_plans/record.json#/baseline/005`: canonical definitions,
  occurrence IDs/revisions, explicit units and independent placements.
- **008**, `agent_plans/record.json#/baseline/008`: dangling legacy joint
  endpoints refused without replacing valid recovery data; valid IDs reopen.
  [Recorded approval](https://github.com/Enigmaticzain/szm_forge/pull/48#issuecomment-7684420178).
- **017**, `agent_plans/record.json#/baseline/017`: nominal 6g/6H compatibility,
  hand/pitch mismatch and undeclared-class behavior.
  [Recorded approval](https://github.com/Enigmaticzain/szm_forge/pull/48#issuecomment-7684479913).
  Detailed prior report: `agent_plans/75-day-plan/evidence/009-013-independent-review-2026-12-14.md`
  in evidence snapshot **`6cc26c449ba58fa3313b8d367e790d21e7272c4b`**.

The evidence snapshot was fetched and inspected read-only. Its
`003-004-006-independent-review-2026-12-14.md` does not contain detailed 005/008
sections; their approvals above come from the current owner record and the PR
comment, and their relevant behavior was rerun here. No peer Set 1 return or
unaccepted #39/#19 mating implementation was used as fixture authority.

## Exact inputs and their limits

`joint_cases.json` contains every input, expected outcome, identity mapping,
preservation requirement and reference observation. It is a **test manifest**,
not an extension to the product schema.

- Two centred **100 × 60 × 6 mm** box descriptors, explicitly stored in metres:
  sizes `(0.1, 0.06, 0.006) m`, centres `(0,0,-0.003) m` and
  `(0,0,+0.003) m`. Their derived z intervals are `[-6,0] mm` and `[0,6] mm`.
- Authored seating origins `(0,0,0) m`; lower/upper outward normals `+Z/-Z`.
  Both proposed clearance axes are the world Z line. **The 9 mm clearance
  diameter is an authored future-case datum, not a cut or measured hole.**
- Legacy scene IDs `plate-lower`, `plate-upper` map explicitly to canonical
  instances `occ-plate-lower`, `occ-plate-upper`. They are **not interchangeable**.
  The contract was made with the accepted `contractFromSceneShapes` adapter;
  authored fixture shape revisions are 2, material revisions 3, occurrence
  revisions 3 and 7. Both material IDs are null and results are empty.
- Control joint: `joint-1.023-control`, legacy endpoints
  `plate-lower → plate-upper`, type `bolt`, position `(0,0,0)`, size `0.008`.
  This is a persistence record, **not proof of a fastener being placed**. The
  legacy Joint has no unit field; its fixture size is an authored SI value,
  not a verified conversion of the UI's fastener-size control.
- Thread route: `POST /cad/thread-compatibility`, with `a`/`b` **specs**, not
  client-authored port limits. Bolt: `kind=fastener`, `part=hex_bolt`, `size=M8`,
  `length=25 mm`, `thread=full`, right-hand, one start, helical display, class
  `6g`. Nut: `part=hex_nut`, `size=M8`, right-hand, one start, helical display,
  class `6H`; its effective 6.5 mm length comes from the existing part table.
  Variants change only nut hand to left, class to null, or size to `M8x1`.

No bolt, washer or nut occurrence is installed in this project. No new material,
mass, solid, hole topology or physical engagement result is invented.

## Expected versus measured

All measurements in the first three rows are explicitly separated into
**descriptor/spec arithmetic** and actual product API behavior. They are not
CAD metrology or joint-solver measurements.

| Case | Expected | Observed on the tested product |
| --- | --- | --- |
| `aligned_6mm_plates` — passing control | 6 mm each, 12 mm stack, coincident seats, coaxial datums; matching nominal threads; stable save/reopen | Descriptor arithmetic: **[6,6] mm**, stack **12 mm**, seat gap **0 mm**, axis offset **0 mm**, axis angle **0°**, normal dot **−1** / angle **180°**. Thread HTTP **200**, `compatible`, `nominalMatch=true`, no issues. Valid joint and complete authored state survive file round trip and fresh jsdom Storage reopen. Actual mate/installed hardware **not run**. |
| `wrong_hand_nut` — meaningful incompatible input | Nominal comparison incompatible; future mate must refuse before commit without silently changing the nut | HTTP **200**, `incompatible`, `nominalMatch=false`, `E_THREAD_HAND_MISMATCH`, detail **`hand: right vs left`**. Read-only compatibility-gate command exits **1**. Actual failed mate transaction **not run**. |
| `inverted_mate_direction` | With no auto-flip, selected seating normals must oppose; future mate must refuse an inverted proposal | Proposed upper normal **+Z** gives dot **+1**, angle **0°**, **180°** error from opposed normals. Matching thread-spec query remains `compatible`; it has no placement input. Product direction refusal **unavailable**, not counted as a passing refusal. |
| `missing_occurrence_id` | Unknown canonical instance refused without changing input or recovery | `updateOccurrencePlacement` throws **`Unknown part occurrence "occ-plate-missing".`** Input and unmated recovery bytes unchanged. Passing the existing body ID `plate-upper` as an instance ID also throws, rather than silently aliasing it. This helper is not a mate command. |
| `missing_legacy_endpoint` — F03 A and B separately | Decode/import, normal save and export refuse a named dangling endpoint; preserve valid recovery | Both variants refused on **all four** paths: decode, restore, encode, persist. Exact joint/part/field diagnostic; saved bytes identical before/after. Tests of B use a valid A so the B diagnostic is not masked. |
| `original_F03` | Empty parts plus historical `j: A→B` must not replace valid recovery | All four paths refuse **`Joint "j" references missing part "A" at partAId.`** Recovery remains identical. Original raw size **10** retained without guessing its physical unit. |
| `undeclared_nut_class` | Do not accept merely because nominal sizes match | HTTP **200**, `undetermined`, `nominalMatch=true`, **`E_THREAD_CLASS_UNVERIFIED`**; no verified fit. |
| `wrong_pitch_nut` | Refuse M8 × 1.0 nut against M8 × 1.25 bolt | HTTP **200**, `incompatible`, **`E_THREAD_PITCH_MISMATCH`**; actual SI pitches **0.00125 m / 0.001 m** (**1.25 mm / 1 mm**). |

In every comparison, **`verifiedFit=false` and `fitClass=undetermined`**, including
the matching pair. Bolt anchors measured from the authoritative spec-derived
record are diameter **0.008 m**, pitch/lead **0.00125 m**, threaded length
**0.025 m**, one start and **60°** nominal included angle. These agree with the
independent input anchors within **1e-12 m** for the tested quantities.
The matching response's raw maximum nominal overlap is
**`0.006500000000000001 m`** (approximately **6.5 mm**), not verified engagement.

For descriptor arithmetic, absolute tolerance is **1e-9 m** (= **1e-6 mm**),
angle tolerance **1e-6°**, and unit-vector tolerance **1e-12**. These are small
arithmetic regression tolerances, **not** approved CAD-placement or machining
tolerances. All aligned zero-error quantities are exact for the supplied data.

The RH and LH nut share nominal part ID
`CAD-hex_nut-44c715fad11e1a110e70625c`, but carry different revisions:
`forge-cad-thread-data-v1:0a47920b474a14d3dc902680` (RH) and
`forge-cad-thread-data-v1:932936afbb04f09abc2230af` (LH).
The fixture retains that distinction; a nominal ID alone cannot authorize a mate.
All measured pair IDs/revisions are recorded in the manifest.

## Exact state preserved, including F03

At fixed fixture clock **1797400800000 ms**, the real codec produces:

| Seeded recovery snapshot | UTF-8 bytes | SHA-256 before **and** after relevant refusals |
| --- | ---: | --- |
| `unmated` | 1568 | `2ea93395d4397955cf00a733a539230eac122c3fd0757655527c5755e86ec11c` |
| `known_good_joint` | 1702 | `9fa72b563d5b037c4505ef00e068fe63b983f352eb8cb07b7ad2bcce5f708578` |

The manifest gives the complete project and both snapshot recipes. The runner
compares **raw recovery strings**, not only hashes, and also checks:

- body IDs, sizes, unit tags and positions; the full canonical definitions,
  placements and revisions; null materials and empty results;
- the control joint's original ID, both endpoints, type, position and size;
- no changes to the candidate input JSON, partial joint, revision bump or
  replacement of the last valid project on rejected persistence operations;
- valid-state reopen after refusal and valid joint round trip through fresh
  jsdom Storage, not only reuse of the previous decoded object;
- an **already-invalid** autosave returns null data with the named warning and
  is not rewritten. This separate startup check does not overwrite a user's
  valid recovery copy; all storage is isolated test storage.

Original F03 plus independently missing A and B give **12 refused persistence
calls** and three malformed-autosave checks. For example:

```text
Joint "joint-1.023-missing-B" references missing part "plate-missing" at partBId.
```

For wrong hand, pitch, undeclared class and inverted direction, the required
future state to preserve is the complete **unmated** snapshot: no joint added,
no automatic hand correction, transform/revision edit or result change. The
thread route leaves its request inputs and temporary document directory
unchanged. **The codec's seed/read-only hash checks are not evidence that an
unimplemented assembly transaction preserves state atomically.**

Successful real saves may update `savedAt`; only the deterministic probe freezes
it. Rejected persistence operations must preserve even the old timestamp bytes.

## Reproduction and exit codes

All product checks ran in the detached product worktree. Dependencies and raw
JSON outputs were kept outside the delivery checkout. On a fresh workspace:

```sh
# Control checkout: use the current main plan; stop if issuance refuses.
CONTROL=/home/user/szm_forge
PRODUCT=/tmp/szm-forge-1.023-product
PY=/tmp/szm-forge-1.023-venv/bin/python
PIN=86967f4b900bfefca1635a841a4810d6dd13e23f

git -C "$CONTROL" fetch origin main
(cd "$CONTROL" && python3 -B scripts/plan.py --prompt 1.023)
gh pr view 48 --json headRefOid,url
git -C "$CONTROL" fetch origin refs/pull/48/head
git -C "$CONTROL" rev-parse FETCH_HEAD 'FETCH_HEAD^{tree}'
git -C "$CONTROL" diff --name-status "$PIN" FETCH_HEAD --
# This return has no drift. If the head changed, report changed paths and
# rerun on the new head before any recommendation; do not reuse these results.

# Only create this detached worktree if the path does not already exist.
git -C "$CONTROL" worktree add --detach "$PRODUCT" "$PIN"
git -C "$PRODUCT" status --porcelain=v1

(cd "$PRODUCT/new ui" && PUPPETEER_SKIP_DOWNLOAD=1 \
 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm ci --no-audit --no-fund)
python3 -m venv /tmp/szm-forge-1.023-venv

# Attempted pinned test environment: exit 1 on this Python 3.11 host.
(cd "$PRODUCT" && "$PY" -m pip install \
 -r cad_service/requirements-mesh-test.txt pytest)
# scipy==1.18.1 requires Python >=3.12. Do not label this environment qualified.

# Explicitly narrower diagnostic environment actually used: exit 0.
(cd "$PRODUCT" && "$PY" -m pip install \
 -r cad_service/requirements-mesh.txt httpx2==2.18.1 pytest==9.2.0)

(cd "$PRODUCT/new ui" && npm test -- \
 src/offline/projectPersistence.test.ts src/offline/partContract.test.ts)

(cd "$PRODUCT" && OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
 PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -q tests/test_part_contract.py \
 tests/test_cad_thread_contract.py::ThreadContractTests::test_m8_nominal_and_revision_bound_records \
 tests/test_cad_thread_contract.py::ThreadContractTests::test_mismatch_and_unsupported_class_fixtures)

(cd "$PRODUCT" && PYTHONDONTWRITEBYTECODE=1 "$PY" \
 "$CONTROL/handoff/1.023/replay.py" --product "$PRODUCT")
(cd "$PRODUCT" && PYTHONDONTWRITEBYTECODE=1 "$PY" \
 "$CONTROL/handoff/1.023/replay.py" --product "$PRODUCT" --require-compatible matching)
(cd "$PRODUCT" && PYTHONDONTWRITEBYTECODE=1 "$PY" \
 "$CONTROL/handoff/1.023/replay.py" --product "$PRODUCT" --require-compatible wrong_hand_nut)
# The last command MUST exit 1: an actual incompatible result, not a crash.
# Default fixture verification returns 0; probe/setup/assertion errors return 2.
```

| Executed check | Exit | Result |
| --- | ---: | --- |
| Git identity/fetch/drift checks and plan issuance | 0 | Exact pin/head/tree equality; current job issued |
| `npm ci` with both browser-download skips | 0 | 264 packages; no browser binary download |
| Full pinned mesh-test dependency install on Python 3.11 | **1** | SciPy 1.18.1 needs Python ≥3.12; full qualified environment unavailable |
| Explicit mesh-runtime + HTTP transport + pytest install | 0 | Scoped diagnostic environment installed |
| Two existing UI test files | 0 | **31 passed**: 20 persistence, 11 part-contract tests |
| Existing Python part-contract + two selected thread tests | 0 | **14 passed, 5 subtests passed** |
| `replay.py --product …` | 0 | All scoped fixture expectations matched; unavailable mate checks explicitly listed |
| `replay.py … --require-compatible matching` | 0 | Passing nominal-compatibility control |
| `replay.py … --require-compatible wrong_hand_nut` | **1** | Meaningful incompatible-hand refusal; `fixture_checks_passed=true` |
| JSON parse/reference checks and replay Python AST parse | 0 | Eight unique case IDs, valid snapshot/pair references, valid source syntax |

**Probe correction, not a product defect:** the first new replay exited **2**
because its assertion incorrectly required floating-point equality between
`0.0065` and `0.006500000000000001`. The expected value was not changed. The
runner now uses the declared **1e-12 m** absolute tolerance, and all checks were
rerun. Preliminary metadata lookup also rejected this installed gh version's
unsupported `baseRefOid` field (exit 1); the successful identity commands above
use `headRefOid` and Git tree IDs. An exploratory esbuild lookup from the
control checkout failed because dependencies exist only in the experiment
worktree; the replay resolves all modules explicitly from that worktree.

### Environment and bounded resources

Linux `6.1.158+`, x86_64; **Python 3.11.2**, Node **22.22.3**, npm **10.9.8**.
The Python **3.12** qualified profile was **not** reproduced. Mesh kernel only
(`manifold`); CadQuery/OCP was not installed. No GL stub, solver, model, dataset,
release artifact or browser binary was downloaded. Vitest uses one worker;
BLAS/OpenMP are restricted to one thread for Python checks. Final verification
ran three small check groups concurrently; no native or application build was
run. No cloud job or paid API was used.

Npm lockfile versions used: esbuild **0.27.7**, Vitest **4.1.10**, jsdom **30.0.0**,
Three.js **0.185.1**, TypeScript **5.9.3**. Resolved Python packages (recorded for
reproduction; no requirements or lockfile in the product was edited):

```text
annotated-doc==0.0.7       annotated-types==0.8.0   anyio==4.16.0
click==8.5.1              fastapi==0.165.2         h11==0.16.0
httpcore2==2.18.1         httpx2==2.18.1           idna==3.22
iniconfig==2.3.1          manifold3d==3.5.5        mapbox_earcut==2.1.0
numpy==2.4.6              opentelemetry-api==1.46.1 packaging==26.4
pluggy==1.7.0             pydantic==2.14.4         pydantic_core==2.50.5
Pygments==2.21.0          pytest==9.2.0            shapely==2.2.0
starlette==1.10.0         trimesh==5.2.2           truststore==0.10.5
typing-inspection==0.4.5  typing_extensions==4.16.0 uvicorn==0.55.0
```

Source reuse is limited to existing product code, its published tables, and
locked/pinned development dependencies. No third-party content is vendored and
no product dependency, license notice or ownership record is changed.

## Unavailable checks and next safe action

1. **Direction/placement:** the accepted `ThreadCompatibilityRequest` accepts
   specs only (`cad_service/main.py`); the existing desktop `Joint` interface
   has IDs, type, size and position but no mate-direction/port references
   (`new ui/src/components/BodyDesign/BodyDesignLayout.tsx`). This package
   deliberately does not invent a mate API or treat an extra JSON field as one.
2. **Actual assembly:** no hole selection, reusable mating command, bolt/washer/
   nut installation, constrained/free DOF measurement, undo or rejected
   assembly-transaction recovery was performed. Legacy body-joint validation
   does not establish a canonical occurrence-to-joint adapter.
3. **Geometry and shipping:** no exact hole/face metrology, manufacturing fit,
   interference, strength, native configure/link, GUI restart, cold install or
   packaged application acceptance was performed. jsdom is not a real browser.
4. **Environment:** rerun relevant Python checks on the qualified Python 3.12
   host before using them for that environment's qualification.

The release owner should assign an independent reviewer to rerun this return
against the exact product SHA and confirm all unavailable items remain visible.
Only after the plan unlocks 5.002 may its owner use these inputs, establish the
real hole/port adapter and placement tolerance, and prove correct preview,
commit, refusal, undo and reopen in the desktop workflow. **This return neither
unlocks that set nor accepts the bolted-joint feature.**
