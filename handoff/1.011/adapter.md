# 1.011 · Datum hole adapter design — PlateSpec/PlateHistory → ExtrusionSpec

**Job** 1.011 · **Owner** Feature history engineer · **Scope** `handoff/1.011` · **Inputs** baseline
**Review input (source)** [#37](https://github.com/Enigmaticzain/szm_forge/pull/37) @ `a9474cdccfae583483ab2ee634cef691738fd8b6` (head matches pin, no drift — see `report.md`)
**Comparison product (target)** [#48](https://github.com/Enigmaticzain/szm_forge/pull/48) @ `86967f4b900bfefca1635a841a4810d6dd13e23f` (head matches pin, no drift)

Design only. Neither model is changed by this document. The executable form of the
adapter is [`adapter_check.py`](adapter_check.py) (pure dict transforms + evidence runner);
it lives in this handoff, not in `cad_service/`. Downstream implementation belongs to
3.001 and must not start from this brief.

---

## 1. The two models as submitted

### Source · #37 `PlateSpec` / `PlateHistory` (`cad_service/main.py`, `cad_service/plate.py`)

| Field | Type / pattern | Unit | Notes |
| --- | --- | --- | --- |
| `kind` | `"plate"` | – | member of #37 `Spec` union |
| `extrusion` | `SketchSpec {kind, points, height, holes}` | points/height in **mm** | must be undrilled (`holes == []`); must be an axis-aligned rectangle (`validate_profile`: equals its envelope, 4 corners) |
| `extrusion.height` | `float > 0` | mm | the only depth number; always builds +Z over `[0, height]` |
| `history.extrusion_id` | `FeatureId = ^[a-zA-Z0-9_:-]{1,64}$` | – | string identity of the extrusion root |
| `history.features` | ≤ 2 of `center_datum` \| `hole` | – | graph validated at model level (`check_graph`) |
| `center_datum.id` / `.inputs` | `FeatureId` / `[extrusion]` | – | resolved at recompute from the **live** solid bbox centre (`plate.py apply()`) |
| `hole.id` | `FeatureId` | – | |
| `hole.inputs` | `[extrusion, center_datum]` | – | consumer may serialize before its support |
| `hole.diameter_mm` | `float > 0`, strict, finite | **mm** | diameter, not radius |
| `hole.extent` | `"through_all"` (only value) | – | cuts the full thickness |
| `hole.suppressed` | `bool = False` | – | per-feature suppression |

Operations the source model exposes: create (`POST /cad/documents`, revision 1),
whole-spec replace with `expected_revision` (`PUT /cad/documents/{id}` — resize,
suppress, repair), recompute products (`POST …/mass-properties`, `POST …/mesh`, both
CAS-checked), read-time `feature_report` (structural `ready|needs_repair|skipped|
suppressed`), `measure_bore` (reselects the unique cylinder wall, returns
`face_ref = "{hole_id}/wall"`, `center_mm`, `diameter_mm`, `z_range_mm` with
`abs_tol = 1e-6` mm), and deferred repair (a broken graph can be persisted, products
answer `422 missing_feature_reference` until repaired).

### Target · #48 `ExtrusionSpec` (`cad_service/main.py`)

| Field | Type / pattern | Unit | Notes |
| --- | --- | --- | --- |
| `kind` | `"extrusion"` | – | member of #48 `Spec` union |
| `feature_id` | `uuid.UUID` (default `uuid4`) | – | minted once, **preserved across edits** (asserted by `tests/test_plate_extrusion.py`) |
| `sketch_ref.document_id` | `uuid.UUID` | – | document that authored the sketch |
| `sketch_ref.revision` | `int ≥ 1` | – | pre-feature revision snapshot (set by `/extrusion` command at creation) |
| `profile` | `SketchSpec {kind, points, height, holes, closed}` | mm | `closed: bool = True` exists only in #48; any closed polygon |
| `profile.holes[].center` | `[x, y]` finite | **mm** | **absolute** sketch coordinates |
| `profile.holes[].radius` | `float > 0` | **mm** | radius, not diameter; cut analytically through full depth |
| `thickness` | `PositiveMM` | mm | **authoritative depth** — `_cq_build` extrudes by `thickness`, `profile.height` is carried snapshot only |
| `direction` | `positive \| negative \| symmetric` | – | signed/both-sided extrusion |
| `suppressed` | `bool = False` | – | whole-feature suppression |

Operations the target model exposes: establish/edit through
`POST /cad/documents/{id}/extrusion` with `ExtrusionCommand{expected_revision,
thickness?, direction?, suppressed?}` (validates the candidate, commits only on
success), generic `PUT /cad/documents/{id}` with `expected_revision`,
`on_conflict = fail|reapply` (reapply recorded in bounded `write_audit`),
`GET …/revision` poll, CAS-checked `POST …/mesh` and `POST …/mass-properties`
(stamping `derived_mesh` / `derived_results`), and `X-SZM-Document-Revision` on
successful writes. There is **no feature graph**: invalid definitions are never
persisted (reject-at-write, both on `/extrusion` and on `PUT`).

---

## 2. Operation mapping (source → target)

| #37 operation | #48 counterpart | Adapter rule |
| --- | --- | --- |
| Create document with full `PlateSpec` | Create with `SketchSpec`, then `POST …/extrusion` (`ExtrusionCommand`) | Split the payload: sketch stage = rectangle only; hole stage = `profile.holes` on the extrusion |
| `PUT` whole-spec replace (`expected_revision`) | `PUT` (validated) or `/extrusion` command | Carry `expected_revision` unchanged; #48 additionally refuses invalid extrusions before writing |
| `hole.suppressed = true` via whole-spec PUT | hole absent from `profile.holes` | suppression = absence (presence/absence round-trip; flag has no product field) |
| `CenterDatum` recompute (live bbox centre) | no datum concept; absolute `HoleSpec.center` | resolve centre = profile bbox centre at conversion; **re-resolve on every profile edit** (see U2) |
| `ThroughHole` recompute (through cut) | `profile.holes` circle cut through `thickness` | `radius = diameter_mm / 2`; extent `through_all` is implicit in both |
| `recompute_order()` / `report()` (`needs_repair`, `skipped`) | no counterpart (reject-at-write) | **not representable** — refused on reverse conversion if the graph is broken (U5) |
| `measure_bore` → `face_ref "{id}/wall"` | `mass-properties` summary (no face identity) | **not representable** (U10) |
| Read-time `feature_report` on `GET` | none | document-level only in product |
| `expected_revision` CAS → 409 | same CAS → 409 (structured payload + `next_actions`) | carry through; adopt structured conflict shape |
| Derived stamp `derived_measurements` | `derived_results` (+`authority`, `measured_at`, `summary`) | key rename; `state` strings identical |
| `schema_version` 1 | 3 (migrates v1, measured) | conversion produces **payloads**, never store files (U9) |

---

## 3. Field mapping (payload level)

| #37 source | #48 target | Transform |
| --- | --- | --- |
| `kind: "plate"` | `kind: "extrusion"` | literal |
| `extrusion.points` | `profile.points` | identity (canonical 4-corner CCW rectangle) |
| `extrusion.height` (mm) | `thickness` (mm) **and** `profile.height` | identity; `thickness` is authoritative in #48 |
| *(none)* | `profile.closed: true` | added; #37 guarantees closure structurally |
| `extrusion.holes` (must be `[]`) | `profile.holes[]` | empty in source; holes come from history |
| `history.extrusion_id` (str) | `feature_id` (UUID) | **UUIDv5** under namespace `PLATE_NAMESPACE` = `uuid5(NAMESPACE_URL, "…/agent_plans/sets/1/1.011.md")`; e.g. `pad-7` → `b14c5404-6216-537c-b6c9-861310b70464` |
| `history.features[hole].diameter_mm` | `profile.holes[].radius` | `radius = diameter_mm / 2` (mm, both) |
| `center_datum` (resolved live) | `profile.holes[].center` | `[(x0+x1)/2, (y0+y1)/2]` of the rectangle, mm — frozen at conversion |
| `history.features[hole].suppressed` | presence of the hole in `profile.holes` | `true` → omitted |
| *(none)* | `sketch_ref {document_id, revision}` | `{document_id, revision_at_conversion}` — reconstruction (U6) |
| `direction` (implicit +Z) | `direction: "positive"` | fixed; `negative`/`symmetric` refused (U4) |
| extrusion always active | `suppressed: false` | #37 has no extrusion-level suppression (U3) |
| `feature_id` (UUID str) | `history.extrusion_id` | identity — UUID strings match `FeatureId` pattern |
| `profile.holes[0]` centred | `hole` + `center_datum` features | minted ids `uuid5(…, "{feature_id}/hole")`, `uuid5(…, "{feature_id}/center-datum")`; only if centre == bbox centre within `1e-6` mm |
| `sketch_ref` | *(dropped)* | sidecar note; #37 documents are self-contained |

**Units.** All lengths mm; diameter→radius stays mm; `revision` and ids are
dimensionless; mass kg, density kg/m³, volume mm³ (document level, unchanged).
Tolerances: bore-centring `1e-6` mm (mirrors `measure_bore(abs_tol=1e-6)`);
geometry control `0.5 mm³` (tessellation bound, see `report.md`).

---

## 4. Invalidation and revision semantics

| Aspect | #37 | #48 | Adapter position |
| --- | --- | --- | --- |
| Concurrency | `expected_revision` CAS, plain-string 409 | `expected_revision` CAS, structured 409 `{error, expected_revision, current_revision, next_actions}` + `on_conflict="reapply"` | pass `expected_revision` through; surface the structured payload |
| Bump | any change → `revision + 1` | same | none needed (same store lineage) |
| Mesh stamp | `derived_mesh` → `invalidated_by_source_revision`, `source_revision: null` | same + `role` field | identical state machine |
| Measurement stamp | `derived_measurements` → invalidated | `derived_results` → invalidated (+`authority`) | key rename only |
| Audit | none | bounded `write_audit` (create + one entry per change) | product-only |
| Response | no revision header | `X-SZM-Document-Revision` on success | product-only |
| Kernel gate | plate products → **503** (no OCCT) | extrusion command → **501** (no OCCT), store unchanged | both refuse; neither fabricates |
| Store files | writes `schema_version` 1 | reads/migrates 1 → 3 (`unit: mm` filled); writes 3 | **one-way**: product store can open source documents; source store refuses v3 (`UnsupportedSchema`, measured) |

---

## 5. Unresolved semantics (owner decisions needed — 3.001)

1. **U1 · Identity space.** `pad-7` / `bore-A` / `mid-4` are strings; the product key
   is one UUID `feature_id`. The adapter mints deterministic UUIDv5 ids and keeps the
   original strings in an adapter sidecar (`payloads/sidecar_plate2extrusion.json`).
   Authored string ids do **not** round-trip. 3.001 must decide where stable feature
   IDs persist (its brief says “persist its stable feature ID”).
2. **U2 · Live datum vs frozen centre (the datum-hole gap).** #37’s centre is
   recomputed from the current solid on every recompute — the hole follows a plate
   resize (measured in #37’s suite: centre `(50,30)` → `(60,30)` mm when width
   100 → 120 mm). #48’s `hole.center` is an absolute frozen coordinate. The adapter
   freezes the centre at conversion; unless the adapter (or 3.001) **re-resolves the
   centre on every profile edit**, the product payload silently loses the datum
   behaviour that 3.001 exists to keep.
3. **U3 · Suppression scope.** Per-feature hole suppression maps to hole absence;
   extrusion-level `suppressed` has no #37 representation (refused). A “suppressed
   but present” hole cannot round-trip as authored state.
4. **U4 · Direction.** Only `positive` maps (source always builds +Z over
   `[0, height]` mm). `negative`/`symmetric` refused with `unsupported_direction`.
5. **U5 · Deferred repair vs reject-at-write.** #37 persists broken graphs
   (`needs_repair`, products 422 until repaired); #48 never persists an invalid
   extrusion. A `needs_repair` state has no product field — repair workflows must be
   redesigned, not converted.
6. **U6 · `sketch_ref` provenance.** The source stores no pre-feature revision; the
   adapter sets `revision` to the document revision at conversion time. This is a
   reconstruction, not authored provenance.
7. **U7 · Profile vocabulary.** Source: axis-aligned rectangle only, one hole.
   Product: any closed polygon, any number of holes. Reverse conversion refuses
   non-rectangles and > 1 hole (`non_rectangular_profile`, `too_many_holes`).
8. **U8 · Depth duality.** Product carries `thickness` (authoritative) and
   `profile.height` (snapshot); source has one number. Mismatches are flagged, not
   silently reconciled (`height := thickness` on reverse).
9. **U9 · Store schema direction.** v1 → v3 read path is safe (measured); v3 files
   are refused by the source store. Conversion must emit payloads through the product
   API, never by copying store files backwards.
10. **U10 · Measurement identity.** `measure_bore`’s `face_ref "{id}/wall"` and
    `z_range_mm` have no product counterpart; the product summary carries no
    feature-face naming. Face identity for 3.001’s “measured wall highlight” needs a
    contract decision.

---

## 6. Example payload pair

Authored source (from #37’s acceptance fixture, `tests/test_cad_plate_hole.py`):
100 × 60 × 6 mm rectangle plate, Ø9 mm through hole, live centre datum.

**`payloads/plate_37.json`** (validates under #37 `Spec`):

```json
{
  "kind": "plate",
  "extrusion": {"kind": "sketch", "points": [[0,0],[100,0],[100,60],[0,60]], "height": 6.0},
  "history": {
    "extrusion_id": "pad-7",
    "features": [
      {"kind": "hole", "id": "bore-A", "inputs": ["pad-7", "mid-4"],
       "diameter_mm": 9.0, "extent": "through_all", "suppressed": false},
      {"kind": "center_datum", "id": "mid-4", "inputs": ["pad-7"]}
    ]
  }
}
```

**`payloads/extrusion_48.json`** (adapter output; validates under #48 `Spec`):

```json
{
  "kind": "extrusion",
  "feature_id": "b14c5404-6216-537c-b6c9-861310b70464",
  "sketch_ref": {"document_id": "6f9a1c44-0e2b-4d57-8a13-9c0f2b7e5d11", "revision": 1},
  "profile": {
    "kind": "sketch",
    "points": [[0.0,0.0],[100.0,0.0],[100.0,60.0],[0.0,60.0]],
    "height": 6.0,
    "closed": true,
    "holes": [{"center": [50.0, 30.0], "radius": 4.5}]
  },
  "thickness": 6.0,
  "direction": "positive",
  "suppressed": false
}
```

Sidecar (`payloads/sidecar_plate2extrusion.json`): `extrusion_id_str: "pad-7"`,
minted `feature_id`, dropped identities `bore-A`, `mid-4`, and the `sketch_ref`
reconstruction note. Both payloads describe the same solid: analytic volume
**35 618.296493 mm³** (= 100·60·6 − π·4.5²·6), bore Ø9.0 mm at (50, 30) mm —
measured equivalence in `report.md` control C4.

---

## 7. Adapter algorithm (executable: `adapter_check.py`)

```
plate_to_extrusion(plate, document_id, revision):
  require kind=plate, undrilled rectangle sketch, height > 0 mm
  validate history graph (≤2 features, unique ids, one of each kind)
  profile = {kind: sketch, points: canonical rectangle, height, closed: true}
  if hole present:
    require inputs == [extrusion_id, center_datum.id] (else AdapterError unresolved_datum)
    require diameter_mm > 0 and diameter < min(width, depth)
    require extent=through_all
    if not suppressed: profile.holes += {center: bbox_centre, radius: diameter/2}
  return {kind: extrusion, feature_id: uuid5(NS, extrusion_id),
          sketch_ref: {document_id, revision}, profile,
          thickness: height, direction: positive, suppressed: false},
         sidecar{original strings, dropped identities, notes}

extrusion_to_plate(extrusion):            # refuses anything unfaithful
  require kind=extrusion, direction=positive, not suppressed
  require rectangle profile, thickness > 0 mm, UUID feature_id
  if holes: require len==1 and |centre − bbox_centre| ≤ 1e-6 mm
            (else AdapterError offcenter_hole_unrepresentable, shift reported)
  features = [hole(uuid5(NS, fid+"/hole")), datum(uuid5(NS, fid+"/center-datum"))]
  return {kind: plate, extrusion: {kind: sketch, points, height: thickness},
          history: {extrusion_id: fid, features}}, sidecar
```

`AdapterError` carries a stable `code` + human message + `"adapter": "1.011"`
(`unsupported_direction`, `extrusion_suppressed_unrepresentable`,
`offcenter_hole_unrepresentable`, `too_many_holes`, `non_rectangular_profile`,
`unresolved_datum`, `bad_feature_id`, …). Refusals are the contract: the adapter
never emits a payload that changes geometry or drops state silently.

---

## 8. Proposed integration diff (for the owner — **not applied, not tested as product code**)

Implementation belongs to 3.001. The conversion functions already exist verbatim in
[`adapter_check.py`](adapter_check.py); the diff below only shows where they would
live in the product. Nothing in this brief edits `cad_service/`.

```diff
diff --git a/cad_service/plate_adapter.py b/cad_service/plate_adapter.py
new file mode 100644
--- /dev/null
+++ b/cad_service/plate_adapter.py
@@ -0,0 +1,12 @@
+"""Datum hole adapter: PlateSpec/PlateHistory <-> ExtrusionSpec payloads.
+
+Pure dict transforms; imports neither model. Promoted from
+handoff/1.011/adapter_check.py (job 1.011). Refuses every mapping that
+would change geometry or drop authored state (see adapter.md, U1-U10).
+"""
+PLATE_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL,
+    "https://github.com/Enigmaticzain/szm_forge/blob/main/agent_plans/sets/1/1.011.md")
+CENTER_TOL_MM = 1e-6
+
+def plate_to_extrusion(plate: dict, document_id: str, revision: int) -> tuple[dict, dict]: ...
+def extrusion_to_plate(extrusion: dict) -> tuple[dict, dict]: ...
diff --git a/cad_service/main.py b/cad_service/main.py
--- a/cad_service/main.py
+++ b/cad_service/main.py
@@ (proposed, 3.001 decides shape) @@
+# POST /cad/documents/{document_id}/plate-as-extrusion
+#   body: {expected_revision, plate: PlateSpec}
+#   -> plate_to_extrusion(plate, document_id, document["revision"])
+#      validate candidate via TypeAdapter(Spec) + _validate_extrusion
+#      DOCUMENT_STORE.update(..., expected_revision, spec=extrusion_payload)
+#   refusal -> 422 with AdapterError.payload() (never a silent remap)
+# Reverse route exposes extrusion_to_plate with the same refusal contract.
```

Open items the diff deliberately does **not** decide: where stable feature IDs are
persisted (U1), whether the centre is re-resolved by the adapter on each edit or by a
future product feature (U2), and face identity for bore measurement (U10).

---

## 9. Verification

Evidence, commands, exit codes, controls, the meaningful failure and unavailable
checks: [`report.md`](report.md). Deliverables: `adapter.md`, `report.md`,
`adapter_check.py`, `payloads/{plate_37,extrusion_48,sidecar_plate2extrusion}.json`,
`evidence/{control_results,store_37,store_48,roundtrip_plate_37,string_feature_id_invalid,schema_compat}`.
