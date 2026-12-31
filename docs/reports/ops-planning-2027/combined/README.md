# Combined CAD and research replay

The [recorded run](observed.json) reproduced four conflicts in `cad_service/main.py` when combining main `ff73ca645` directly with [#160](https://github.com/Enigmaticzain/szm_forge/pull/160) `18867c4ae`. [#157](https://github.com/Enigmaticzain/szm_forge/pull/157) `0b025df5b` applied cleanly. The architecture owner already reconciled both changes in [#234 at 20c50ff75](https://github.com/Enigmaticzain/szm_forge/blob/20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98/docs/reports/ops-core-integration-2027/README.md). Use this candidate once. Reapplying #157 or #160 would duplicate work.

The owner resolution combines imports, resolved mate references, allowed classification pairs and diagnostic and publication handling. We checked its source inventory, 38 dispositions, 100 archived research observations and migration hold with the owner's verifier. [Research #158 at 801bf36b8](https://github.com/Enigmaticzain/szm_forge/tree/801bf36b86515243906c2b69841bfa2b20013f2d/docs/engineering/research) and the independently reviewed planning basis `3d7129215` applied cleanly over #234. The resulting Git tree was `79e3cf5faf8ce8ce3b4d33909f5c84ba5302bc34`. Full hashes and intermediate tree IDs are in the record.

This is an isolated compatibility result. The planning branch keeps its existing IDs, historical reviews and approval rules. This test cannot accept any PR, qualify a physical machine, authorize a migration, dispatch work or substitute for a real 13B.001 receiving revision. [#216](https://github.com/Enigmaticzain/szm_forge/pull/216) remains a separate operational review and was excluded from this candidate.

See [six new working comparisons](SUPPLEMENT.md) for their input assumptions, expected values and remaining permission checks. They carry no assignment or implementation credit.

## Observations

* Using the same `cad_service/standard_parts.py`, the prior research revision `d5606278c` failed EXP-0231 with `scalar-only center check missed interference`. The old selector relied on a wider file fingerprint. A catalogue change invalidated it even though the gear placement code was unchanged. The current research owner checks reachable functions, module context and dependencies in `profiles.py`. Its `fixed-placement` variant calls `trials/products/mesh.py`. Changing only the unsupported clearance claim to true in a private copy returned `unqualified`.
* The Forge `build_gear_pair` check used module 2 mm, a 20° pressure angle, 10 mm width, zero backlash and 20/60 and 20/59 tooth pairs. Their installed centers were 80 and 79 mm along x within 10⁻⁸ mm. At 128 phases about the individual centers, all sampled intersection peaks and the even-pair 64-to-128 refinement delta were zero within 10⁻¹⁰ mm². Displacing the driven center using the prior rotation fault gave over 10 mm² of overlap. These samples cannot establish continuous clearance, fatigue or load rating.
* The 108 fresh research observations passed with controls. Relative to `58975eff2`, tracked changes in `cad_service/main.py` and `cad_service/measurement_validation.py` required 19 replays and allowed 89 observations to carry forward. The complete and incremental values agree after removing only runtime and peak memory measurements. The result digest is shared with the research owner's reviewed product receipt. Reuse here covers controlled experiments only. It conveys no review authority.
* Both CAD runtimes tested the same 17 files. The exact run required CadQuery and OCP. The mesh run excluded both. These are overlapping suites.

| Backend | Passed | Conditional skips | Passing subtests |
| --- | ---: | ---: | ---: |
| Mesh | 575 | 12 | 302 |
| Exact | 586 | 1 | 307 |

Both backends calculated 72,000 mm³, 0.54 kg, zero center and diagonal inertia (0.00016362, 0.00239562, 0.002556) kg m² for two 100 × 60 × 6 mm plates at ±60 mm and 7,500 kg/m³. Each injected bad local observation (center x = 1,100 mm, volume = 1 mm³ or mass = 80 kg) returned HTTP 422 before reuse. See the recorded per-field reasons. No UI, native installer or hardware qualification is inferred from these runs.

For W10-01, W10-05, W10-09, W10-16 and W11-09, use this comparison with the owner's [coverage file](https://github.com/Enigmaticzain/szm_forge/blob/801bf36b86515243906c2b69841bfa2b20013f2d/docs/engineering/research/planning-interface/coverage.csv). [SRC-0102](https://github.com/meadiode/cq_gears/blob/e73874cf17a25447a99b1e7c22a4d5af38560e9c/cq_gears/spur_gear.py#L53) is an advisory equation reference. We exercised Forge's implementation. Reusing the external code requires its Apache-2.0 license, copyright and applicable notices, attribution of modifications and separate review of dependencies and examples.

## Reproduce from a full clone

Run from the repository root. For a quick offline consistency and mutation test use `python3 -B docs/reports/ops-planning-2027/combined/test_replay.py`. It checks the saved record only.

For the actual replay use a disposable Linux x86-64 runner with CPython 3.12.14, Git supporting `merge-tree --write-tree` (tested with 2.56.1), a C++ compiler, libGL.so.1 and several GB of scratch space. Use reviewed source revisions and a trusted package index. The program executes test code from these Git objects. A temporary directory isolates files, not untrusted code. Keep the research environment separate because its 46 pinned package manifests include different OCP bindings.

```bash
set -eu
C=docs/reports/ops-planning-2027/combined
D=$(mktemp -d)
git fetch --no-tags origin refs/heads/main refs/pull/156/head refs/pull/157/head \
  refs/pull/158/head refs/pull/160/head refs/pull/234/head
product=20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98
research=801bf36b86515243906c2b69841bfa2b20013f2d
git archive "$product" cad_service/requirements{,-mesh,-test,-mesh-test}.txt | tar -x -C "$D"
git show "$research":docs/engineering/research/trials/environment.json | \
  python3 -c 'import json,sys
for name,info in json.load(sys.stdin)["packages"].items():
    print(name+"=="+info["version"])' > "$D/research.txt"
for name in research mesh exact
do
  python3 -m venv "$D/$name"
done
"$D/research/bin/python" -m pip install --only-binary=:all: -r "$D/research.txt"
"$D/mesh/bin/python" -m pip install -r "$D/cad_service/requirements-mesh-test.txt" \
  pytest==9.2.0 networkx==3.2
"$D/exact/bin/python" -m pip install -r "$D/cad_service/requirements-test.txt" \
  pytest==9.2.0 httpx==0.27.2 networkx==3.2
python3 -B "$C/replay.py" --live --check \
  --research-python "$D/research/bin/python" --mesh-python "$D/mesh/bin/python" \
  --cad-python "$D/exact/bin/python" > "$D/replay.json"
```

`--live` compares main, #157, #158, #160 and #234 at both ends. Planning uses a separate explicit revision so that a later report commit can reproduce the original evidence. To challenge a reviewed planning descendant add `--planning "$(git rev-parse HEAD)"` after checking HEAD against the intended #156 revision. This checks ancestry and all the usual conditions, allowing only the planning revision and two derived tree IDs to differ in the comparison. A live ref comparison does not inspect approvals or prove uninterrupted stability between reads.

The replay creates a private object store with read access to the source objects, a disposable parent for merge-base calculation and archived test inputs. No branch updates or checkout changes are needed. On mismatch preserve the command, output and errors in scratch. Recheck changed upstream files with the corresponding owner, obtain reviewed pins and rerun both backends before replacing observations. If historical objects are unavailable, recover them from a trusted full clone. Omitting `--live` reproduces only the historical comparison. A missing object, a failed check or a moved upstream head leaves current compatibility open.
