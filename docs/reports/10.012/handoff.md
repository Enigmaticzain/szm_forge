# 10.012 — result validity handoff (not approved)

The session branch is based on `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5`. The combined replay below used the candidate files over the Set 9 working revision `5b1f7992c0324054ddebbedf292a5506ab6217ec`. These are different trees. See `scope.md` for ownership and the unchanged approval boundary, and `baseline.md` for the failing controls.

## What changed and why

The first divergence in #80 was an empty dependency check that passed; in #84 it was a migration that retained “current” without verifiable inputs. Five fixtures keep both schema-2 shapes distinct. Migration copies the source, retains historical measurements for inspection, does not change the document schema or mesh cache, and never infers missing provenance from today's inputs. A running computation must still belong to the active session, request and revision at publish time. Once published, a result can survive a later revision only when its declared input fingerprints still match.

The service's Pydantic `TypeAdapter(Spec).validate_python` caller and its `TranslateSpec`, `AssemblyItem`, `ItemPattern`, and Boolean shapes informed the split between rigid occurrence motion and changes to an operand's geometry. Pydantic's pinned `type_adapter.py` at `42b926def1c5980216035d0144c5f365fbd8791b` was consulted as an API reference (MIT); no upstream implementation copied. FreeCAD's `Document::undo` was a comparison only: the ledger-pinned file could not be resolved, and the available workspace copy identified LGPL-2.1-or-later. No FreeCAD code was imported. This helper does not roll back source state to make a result current.

## Reproduce

From the session branch with the project Python environment:

```sh
python -B -m pytest -q tests/test_result_validity.py tests/test_cad_service_contract.py
```

For the exact handoff service and its drawing tests, from the branch root:

```sh
T=$(mktemp -d)
git archive 5b1f7992c0324054ddebbedf292a5506ab6217ec cad_service tests | tar -C "$T" -xf -
mkdir -p "$T/docs/reports/10.012" "$T/tests/fixtures"
cp cad_service/result_validity.py "$T/cad_service/"
cp tests/test_result_validity.py "$T/tests/"
cp -R tests/fixtures/document_revisions "$T/tests/fixtures/"
cp docs/reports/10.012/{replay_overlay.py,proposed_hook.patch} "$T/docs/reports/10.012/"
(cd "$T" && python -B -m pytest -qs tests/test_result_validity.py tests/test_cad_service_contract.py tests/test_cad_drawing_9001.py)
```

Branch: **27 passed, 5 subtests passed**. Handoff service: **32 passed, 5 subtests passed** (19 focused, 8 service contract, 5 drawing; zero skips). Exit 0 on both. Python 3.11, fallback CAD kernel, httpx/Starlette and Shapely deprecation warnings. Python 3.12, OpenCascade, full integrated CI and independent review have not been qualified here.

The focused suite applies `proposed_hook.patch` to a temporary package with zero fuzz. Its replay calls the real document API and mass-properties calculator and persists only the scalar mass, not the pose-dependent centroid or bounding box under a mass key. Measured: 36,000 mm³ × 7,850 kg/m³ = **0.2826 kg**; after changing only density to 9,000 kg/m³, the old result was stale (`input_fingerprint_changed:material`) and revision 2 measured **0.324 kg**. A +25 mm X translation preserved mass; recalculation moved both X extrema by 25 mm. A newly spawned process reopened the completed record and rejected the outstanding request (`request_session_closed`) without changing the file. Helper checks independently exercise BOM, supersession, future-version rejection and migration idempotence.

## Shared owner action

On the combined tree, rerun the suite above, inspect `git apply --check docs/reports/10.012/proposed_hook.patch`, and review the patch before registration. Capture a request **before** computing from its source snapshot; publish each measured field under a kind covering all of its inputs. Read via `get_derived_results` rather than treating a cached value as current. The patch proposes store methods only, not a new public endpoint. The handoff store's existing schema reader supports through v1; the helper handles fixtures through v3 but does not authorize the store to open newer schemas. Multi-process concurrent writers would require transactional shared request state, not just process-local locks. The shared document owner and an independent reviewer must decide integration; no approval or protected file was changed.
