# Reviewed design edits and lightweight pose transactions

**Status** — Both corrections run in the existing opt-in architecture prototype. The host remains the only writer. No production route, project schema, AI grant, planning file or research branch was activated or replaced.

The baseline was PR 160 at `a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8`. The changes were committed in `eb76c23e8ae5067148940e4c6c7d58be9d22072b` (PERF-01) and `e863f6e95a31c0b14fc6f32ae0202fbacb426d75` (CORE-03). A separate source export of the latter revision passed 34 project, design and transaction tests, with six Pydantic deprecation warnings. These are implementation checks. Independent review remains open.

## CORE-03 · Design authority

**Before.** The production design workflow returned a design UUID, preliminary measurements and an optional STEP artifact. It lacked an editable project target. Its parser supplies defaults when dimensions or materials are missing. The previous adapter attached a definition after generation and checked only one bounding dimension. A same-revision project fork, conflicting geometry on unselected axes and an altered list of invalidations could escape that review.

**After.** The host captures the exact project, revision, source snapshot digest, definition, axis and permissible interval in [DesignTarget](../../../experimental/core_engineering/tools.py) **before** generation. A model can supply one finite length with an explicit unit. The host retains the typed target and proposal. The local adapter builds all three dimensions in mm and invokes the actual design workflow with toolpaths disabled. It validates the returned prompt, UUID, geometry mapping, primitive dimensions, features, validation findings, three bounds and nominal volume. The preliminary analysis rounds to four decimals. The adapter compares at that declared precision, also requires positive rounded measurements and checks the unrounded render dimensions exactly. Unsupported features, stale or divergent data and unrequested geometry changes fail closed.

Preview carries before/after dimensions and nominal volume, affected occurrence IDs, source digest, permitted range, material snapshot and graph invalidations. Approval revalidates the typed proposal, evidence and reviewed impact. The trusted reviewer must be distinct from the proposal actor, hold both `dimension` and `approve`, and have write authority. The model has no execution or history grant. The application checks revision and command identity under its writer lock. The audit records the workflow UUID, actor, reviewer, request digest, changes and new revision. A stale bound request cannot apply twice. Ordinary command retries still return the original receipt. No material hints, generated files or toolpaths enter project authority.

The [real workflow test](../../../tests/core_engineering/test_edit_design.py) applies 12 cm to the 100 × 20 × 10 mm shared block under a host limit of 80–140 mm. The ideal volume rises from 20,000 to 24,000 mm³. Both linked occurrences and the joint keep their IDs. The project retains its original material, including the unknown-material case where mass stays unavailable. An interrupted confirmation publishes nothing. Undo returns to 20,000 mm³ at a new shape revision. The saved copy reopens at the edited state and the backup retains the pre-edit state. The example limits belong to this fixture.

The host-side call sequence is shown below. The host controls the project, target, bounds, proposal retention and reviewer credentials. The final call belongs behind an explicit user review step.

```python
from experimental.core_engineering.tools import DesignTarget, approve

target = DesignTarget.bind(project.snapshot(), "block", "length",
                           minimum_mm=80, maximum_mm=140)
proposal = target.propose(project, value=12, unit="cm")
preview = proposal.preview(project)
# Display the entire preview and wait for an independent authorized decision.
receipt = approve(project, proposal, preview, reviewer=reviewer)
```

This adapter handles a single box dimension in a session. It does not authorize arbitrary prompts to mutate projects. Authenticated production session selection, durable approval records across sessions, handling externally supplied providers and deployment policy still need host-owner decisions. The legacy generation endpoint still returns preliminary design artifacts. A geometry change requires separate checks of mates, loads, strength and manufacturing suitability.

## PERF-01 · Where time went

The [original benchmark](../ops-core-architecture-2027/benchmark.json) reported a 100,000-row median move of 8,909.48 ms. A new single run at the reviewed repair revision measured 10,386.273 ms. The paired comparison below used separate Python processes from the same isolated source export, with one worker and one observation per mode per size. Every project has one shared V1 plate definition. The benchmark times `Project.commit` with a supplied command, including staging, validation, invalidation, receipt construction and publication. The [raw record](edit-benchmark.json) also separates creation, detached snapshot, serialization, parsing, graph rebuild, scan, indexed lookup, invalidation, lazy read and peak process RSS.

| Occurrences | Prior PR move, ms | Full reference move, ms | Incremental move, ms | Incremental undo, ms | Incremental redo, ms |
|---:|---:|---:|---:|---:|---:|
| 100 | 6.558 | 6.466 | 0.403 | 0.239 | 0.193 |
| 1,000 | 55.738 | 55.950 | 0.621 | 0.433 | 0.384 |
| 10,000 | 657.347 | 752.136 | 1.071 | 1.100 | 6.625 |
| 100,000 | 10,386.273 | 8,996.762 | 5.358 | 9.187 | 4.986 |

**Profile.** cProfile counted 8,883,829 calls for the 10,000-row full move. Of 2.443 seconds with instrumentation, 1.798 seconds were cumulative deep-copy time and 0.614 seconds were cumulative envelope validation time. Graph refresh included 0.280 seconds and overlaps the copying cost. The incremental profile counted 1,411 calls. Profile timings include instrument overhead and are separate from the table.

**Change.** [Project](../../../experimental/core_engineering/project.py) indexes occurrences by ID. Only a single isolated placement edit and its inverse use the fast path. All other edits still use full validation. The V1 codec validates the selected placement and revision. The frame transform and audit entry are checked before publication. Unchanged identity, geometry, materials, endpoints and properties have already passed full validation and remain private. A shallow list copy replaces one occurrence. [Graph.fork](../../../experimental/core_engineering/dependencies.py) shares fixed topology and unchanged values, copies the source and cache maps and refreshes just the pose. The dirty region consists of that occurrence's world bounds and inertia. Local volume, mass and sibling caches remain reusable. No general spatial collision index is implied.

The previous placement is sufficient for inverse history. An immutable session reference publishes state, identity index, history and graph together. A cancellation or exception before that swap discards all staged changes. [Differential controls](../../../tests/core_engineering/test_edit_transactions.py) exercise a failed graph refresh, staged cancellation, concurrent readers, mixed history, topology changes, revision exhaustion, preservation of undo on failure, detached outputs and reopen. The reference path is available through `Project(data, incremental=False)`. At every scale, all three paired snapshot digests matched after excluding only audit timestamps. The differential tests also compare every occurrence's bounds and inertia to a freshly constructed graph after each step and compare mass and volume per definition.

**Additional cold-read control.** In the isolated export, a cancelled edit targeting the last of 100,000 occurrences left the old bounds intact. A subsequent move, undo and redo invalidated only its two world properties. A 36,017,745-byte disposable sidecar reopened with a matching complete snapshot digest. All 100,000 world bounds and all 100,000 inertia tensors matched a fresh graph built from the reopened copy. The entire check took 54.17 seconds, including creation, storage and both sets of calculations.

**Limits.** These results describe a synthetic Linux workload, Python 3.12.14, one worker, four CPU quota and 32 GiB cgroup limit. Other checks could run concurrently. Repeated development trials varied. The 100,000-row incremental move ranged from 5.358 to 15.451 ms across three trials including two shared-workspace runs. The isolated paired data above is the reproducible source comparison. No percentile or device claim follows. Map and list copies still grow with size. A full snapshot took 644 ms and the rebuild after parsing took 9,487 ms on the 100,000-row incremental trial. Peak process RSS was 819,136 KiB versus 889,608 KiB in the full run. AI reviews still require full detached snapshots. Multi-edit transactions, long histories, full saves, live render buffers and real assemblies need separate performance work.

## Reproduction

Use the [repair environment](CONTINUE.md) from the repository root. The tests use disposable storage. The comparison deliberately retains the full-copy reference and will take longer than a single edit.

```bash
export PYTHONPATH=.:ai_service OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
.venv-cad/bin/python -B -m pytest -q --tb=short tests/core_engineering/test_project.py tests/core_engineering/test_edit_{design,transactions}.py
.venv-cad/bin/python -B -m experimental.core_engineering.benchmark --profile
.venv-cad/bin/python -B -m experimental.core_engineering.benchmark --compare
```

To repeat the large cold-read comparison separately, keep assertions enabled.

```bash
.venv-cad/bin/python -B - <<'PY'
from concurrent.futures import CancelledError
from pathlib import Path
from tempfile import TemporaryDirectory
from experimental.core_engineering.benchmark import Actor, Project, fixture, envelope, placement
from experimental.core_engineering.storage import save, open_copy
from ai_service.solvers.contracts import sha256_snapshot
from time import perf_counter
def command(i, op):
    return dict(id=f'c{i}', project='p', expected=i, ops=[op])
start = perf_counter()
model=Project(envelope('p',fixture(100000)))
actor=Actor('review',frozenset({'move','undo','redo'}))
changed = dict(op='move', id='i99999', placement=placement(20))
cancelled = False
before=model.read('bounds','i99999')
model.read('inertia','i99999')
try:
    model.commit(actor,command(1,changed),cancelled=lambda: True)
except CancelledError:
    cancelled=True
assert cancelled and model.read('bounds','i99999')==before
for i, action in enumerate([changed,dict(op='undo'),dict(op='redo')],1):
    receipt=model.commit(actor,command(i,action))
    assert receipt['invalidated']==[['bounds','i99999'],['inertia','i99999']]
    assert model.read('bounds','i99999')[0][0] == (before[0][0] if i==2 else -40)
print('Cancelled, moved, undone and redone at 100,000 rows', perf_counter()-start, flush=True)
with TemporaryDirectory() as directory:
    path=Path(directory)/'disposable.json'
    token=save(model,path)
    restored=open_copy(path)
    assert token==sha256_snapshot(restored.snapshot())==sha256_snapshot(model.snapshot())
    print('Saved and reopened', path.stat().st_size, 'bytes', perf_counter()-start, flush=True)
    for i in range(100000):
        for metric in ('bounds','inertia'):
            assert model.read(metric, f'i{i}')==restored.read(metric, f'i{i}')
    print('All 200,000 world bounds and inertia values matched fresh graph', perf_counter()-start, flush=True)
PY
```

For the earlier baseline run `.venv-cad/bin/python -B -m experimental.core_engineering.benchmark N` separately at the reviewed repair revision, substituting 100, 1000, 10000 and 100000. Keep the original archive or worktree unchanged.

Rollback uses owner undo in the live session or an explicitly reopened verified backup for persisted changes. Omit the optional design adapter and use the full transaction reference to compare behavior. Project storage remains version 1 and session undo stacks remain local.
