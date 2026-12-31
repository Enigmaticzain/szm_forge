# Architecture and qualification audit · first pass

Scope is the source at `d460619d3b59452c34334a6e7846a3cb313b80fb`. Paths below are relative to the repository root. M2 means prototype, M3 implemented, M4 integrated, M5 independently verified and M6 qualified in a stated envelope. Ratings are conservative estimates for the specific path examined. Targets are proposals for December 2027. For **all rows**, packaged inclusion, physical validation, independent reproduction and redistribution clearance remain unverified in this pass. Test names identify replay candidates. Only the fingerprint probe below was exercised successfully here.

| Path and maturity → target | Evidence at this revision | Remaining proof and failure boundary |
|---|---|---|
| Standard components and bolt inspection M3 → M5 | `new ui/src/components/BodyDesign/ThreadSection.tsx:279` defaults to `/api/cad/standard-part`. Development proxy `new ui/vite.config.ts:21–26` strips /api to port 8010. `cad_service/main.py:1411,1509` advertises choices and serves builds using standard_parts. | Run `tests/test_thread_section.py` and the sibling TSX test, then inspect a packaged M8 change from 1.25 to 1.0 mm. Independently measure four-turn travel of 5 and 4 mm respectively for a single start. Require an incompatibility warning for an unchanged mate. No preload inference. |
| CAD storage and selective recomputation M3 → M5 | `AssemblyView.tsx:129` under the same component directory requests documents. `cad_service/main.py:799,1838–1920` connects DocumentStore and derived routes. `cad_service/result_validity.py:23–38,278–312` splits geometry, pose and material. | Run `tests/test_result_validity.py` with delayed completions, restart storage and compare saved results. Moving a rigid occurrence should invalidate bounds and preserve volume. A density edit must invalidate mass. Verify migration against historical fixtures before changing the projection. |
| Mixed-unit editing M3 → M5 | [F23](../../engineering/DEFECTS.md#f23--mixed-unit-example-loses-its-coordinate-frame) describes absent units in an older snapshot. `new ui/src/offline/mixedUnitExample.ts:117,167` now declares mm and m. | Retain F23 and its 10.003/10.010 linkage until `new ui/tests/e2e/open-example.spec.ts` and packaged reopen show the 200 mm initial offset, a +150 mm edit persisted as +0.150 m, stable IDs and cancellation safety. |
| Native assembly scene M3 → M5 | `src/Workshop3D/WorkshopSceneSync.cpp:16–50` removes orphan entries, copies mesh buffers on insertion and refreshes transforms each sync. `tests/test_workshop_scene_sync.cpp` constructs a mutable triangle. | Extend the triangle experiment by changing vertices without replacing the part pointer. Check scene bounds against source after sync. If production editing always replaces parts, prove that invariant. Stale mesh is a hypothesis pending replay. |
| Structural analysis M3 → M6 for one static benchmark | `src/Simulation/SimulationEngine.cpp:23–30,162,615` carries generation and a six-scalar signature through the result gate and supports Tet4 submission. The signature alone cannot distinguish two meshes with equal scalar inputs. | Replay `tests/test_simulation_tet4_job.cpp` with reordered completions across remeshing. Confirm generation changes. Run `tests/test_fea_static_benchmark.cpp`, retain deck and solver version, compare axial displacement to FL/(AE) for a uniform linear bar, predeclare tolerance, check reaction balance and refinement. Exclude contact and plasticity. |
| Prompt to CAD and manufacturing preview M2 → M5 | `ai_service/main.py:981` calls `ai_service/design_workflow.py:168–225`. A UUID identifies the output directory. The workflow checks STEP location and blocks downstream work on CAD failure. | Replay `ai_service/tests/test_design_workflow.py`. Require explicit mapping to an editable document revision, independent STEP readback, rejected stale proposals and undo. Keep previews isolated from machine control. |
| Training M2 → M5 for evaluation reproducibility | Standalone `training/colab_finetune_workflow.py:36–77` checks column names. A small corpus triggers a warning. Fewer than three rows yields empty validation. | Refuse performance claims with empty holdout. Group splits by machine lineage before augmentation. Record model revision, corpus permission per use and contamination checks. Replay `tests/test_asset_permissions.py` separately from training. |
| Twin ingestion M2 → M5 | `src/DigitalTwin/SensorTelemetry.cpp:27–48,326–356` associates streams with assets and provides load, pruning and callback paths. | Replay a calibrated stream with clock drift, dropped samples and an asset revision change. Require explicit gaps and rejection of cross-revision joins. Physical sensor calibration remains a separate gate. |

## Reproducible local probe

From repository root with Python 3.12, the following mutations changed only the indicated domains. This measures projection behavior. Revision guards and physical units in exported files require separate tests.

```sh
python3 -B - <<'PY'
from cad_service.result_validity import document_fingerprints as fp
d = dict(spec={'width': 10}, unit='mm', revision=1)
for change, expected in [(dict(unit='m'), {'geometry'}), (dict(revision=2), set()),
                         (dict(spec={'width': 11}), {'geometry'}), (dict(material='steel'), {'material'})]:
    observed = {k for k,v in fp(d).items() if fp(d | change)[k] != v}
    assert observed == expected, (change, observed)
PY
```

Initial `python3 -B -m unittest discover -s tests -p test_result_validity.py` stopped at import of trimesh in cad_service/main.py. Zero assertions ran in that attempt. See the coordinating progress record for subsequent environment checks.

## Integration decision for review

Preserve the document fingerprint contract. Carry occurrence ID, declared frame, length unit, revision, mesh digest and solver configuration through adapters. Gate publication on matching the original request and relevant dependencies. Use one saved bolted plate for the Python service, browser, native scene and solver replays. Compare the same hole centers and volumes before accepting any bridge. Keep UUIDs for AI artifacts distinct from durable project IDs.

Remaining inventory includes exact exchange and drawings, joints, material traceability, thermal/fluid/electrical solvers, XR, distribution manifests and rights. Reconcile with [qualification criteria](../../engineering/QUALIFICATION.md) and the selected product SHA before promotion.
