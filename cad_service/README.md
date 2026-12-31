# CAD kernel service — parametric document persistence

`cad_service/main.py` is the local CAD kernel service (OpenCascade/OCP when the
native runtime is present, otherwise the documented manifold3d + trimesh mesh
fallback). `cad_service/documents.py` is its durable store for **authored part
definitions**. Lengths are millimetres and densities kg/m³.

This file documents the revision contract used by the CAD workbench
(`webui/src/components/CadWorkbench.tsx`, helper module
`webui/src/utils/cadDocument.ts`). The acceptance evidence is
`tests/test_cad_document_persistence.py` plus
`scripts/verify_cad_document_persistence.py`.

## What is durable, what is derived

| Stored | Meaning |
| --- | --- |
| `spec` | The authored, typed feature definition. The only geometry authority. |
| `material_id`, `density_kg_m3` | Material identity used for mass properties. |
| `name`, `revision`, `created_at`, `updated_at` | Document metadata. `revision` starts at 1 and increases by exactly one per accepted edit. |
| `write_audit` | Bounded (20) list of recent writes: `base_revision`, `applied_revision`, `strategy` (`create`/`direct`/`reapply`), and `superseded_revision` for an explicit reapply. |
| `derived_mesh` | Stamp for the display-only triangulation: `state` plus `source_revision`. Never a B-Rep, never a volumetric FEA mesh. |
| `derived_results` | Stamp and summary of the last measurement: `state`, `source_revision`, `measured_at`, `summary`. A cache, never the authority. |

An accepted edit increments `revision` and sets both derived stamps to
`invalidated_by_source_revision` with `source_revision: null`. Reading a record
from an older schema migrates it in place; migrated derived stamps read
`invalidated_by_schema_migration` so no stale output is mistaken for current.
A record whose `schema_version` is newer than the service supports is refused
(HTTP 409) and never rewritten.

## Endpoints

| Method and path | Contract |
| --- | --- |
| `GET /cad/documents` | `{documents: [...], schema_version: 2}` |
| `POST /cad/documents` | Create revision 1. Body: `name`, `spec`, optional `material_id`, `density_kg_m3`, `validate_geometry` (default `true`). |
| `GET /cad/documents/{id}` | The full record; header `X-SZM-Document-Revision`. |
| `GET /cad/documents/{id}/revision` | Cheap probe: `revision`, `updated_at` and both derived stamps. |
| `PUT /cad/documents/{id}` | Edit. Body: `expected_revision` (required), optional `name`, `spec`, `material_id`, `density_kg_m3`, `on_conflict` (`fail` default, or `reapply`), `validate_geometry`. |
| `POST /cad/documents/{id}/mesh?expected_revision=N` | Display STL for the stored revision; stamps `derived_mesh`. |
| `POST /cad/documents/{id}/mass-properties?expected_revision=N` | Measure the stored revision with its stored density; stamps `derived_results`. Returns `{document_id, source_revision, measurement, derived_results}`. |

## Transient sketch preview unit contract

`POST /api/sketch/solve` and `/cad/sketch/solve` accept the constrained
`cad_kernel` sketch DTO with point and parameter coordinates in millimetres.
An editor DTO can supply this model as `model` or `sketch.model`. In this
form the model takes precedence over cached drawing entities. Its declared
units must agree with the wrapper and be millimetres.

HTTP 200 with `ok: true` means the diagnostic request completed. Check
`solved` before using its geometry. In an inconsistent constrained sketch,
`solved` is false and the response keeps the supplied coordinates. The
reported residuals and `conflicting_constraints` describe the rejected
iteration. Use them as diagnostic leads. The IDs in `redundant_constraints`
identify subsequent copies of an equation with the same target. Duplicates
remain in the solve. A consistent sketch may still have free dimensions or
an open profile. The legacy flat sketch echo performs no constraint solve.
Malformed model envelopes return HTTP 422. A solid preview requires a
converged constrained model when supplied and a valid closed profile.

`POST /api/sketch/extrude` and `/cad/sketch/extrude` accept that DTO wrapped as
`{"sketch": ...}` and a positive finite `distance`. A bare `distance` is
interpreted as metres for backward compatibility with the desktop UI (including
the historical `0.006` six-millimetre request). Millimetre callers must send
`"distance_unit": "mm"`; otherwise `distance_unit` may be omitted or set to
`"m"`. Units are validated and converted once at the service boundary. Values
with an unsupported unit, zero/negative depths, and non-finite values return
HTTP 422. No magnitude heuristic is used.

This preview route does not persist a document. Durable `SketchSpec.points`,
`SketchSpec.height`, and `ExtrusionSpec.thickness` remain millimetres in saved
CAD document specs; their schema and existing records are not reinterpreted.
Callers that previously sent a bare millimetre number to the transient route
must migrate to `distance_unit: "mm"`.

## Gear previews

Gear and gear pair results use the sampled profile
`involute-radial-root-v2`. Recompute stored results from earlier geometry
revisions, including assemblies containing these parts. The driven wheel
is phased about its own axis and installed along +X. Each gear's
`undercut_risk` screens a standard unshifted rack with unit addendum.
The pair's `theoretical_clearance_mm` is the nominal dedendum allowance.
`clearance_verified` remains false. This preview omits cutter fillets,
generated undercut and tolerance analysis.

## Document revisions

`expected_revision` is the revision the editor opened. It is re-checked under a
per-document operating-system lock, so two service workers (or two processes on
one document directory) cannot both accept a write based on the same revision.

## Failure bodies

All failures are JSON. The editing surface branches on `detail.error`.

`409 revision_conflict` (a stale or ahead write):

```json
{"detail": {"error": "revision_conflict",
            "message": "stale document revision: expected revision 1; current revision is 2",
            "document_id": "…", "expected_revision": 1, "current_revision": 2,
            "current_updated_at": "…",
            "next_actions": {"reload": "GET …", "reapply": "PUT … on_conflict='reapply'"}}}
```

Nothing is written. The caller either reopens the stored revision or repeats
the edit with `on_conflict: "reapply"` (which records `superseded_revision` in
`write_audit` and answers with header `X-SZM-Conflict-Override: true`).

`422 geometry_build_failed` (the kernel cannot build this definition):

```json
{"detail": {"error": "geometry_build_failed", "message": "kernel rejected the definition: …",
            "document_id": "…", "expected_revision": 1, "current_revision": 1,
            "note": "The definition was rejected before writing; the last valid revision is unchanged on disk."}}
```

`500 write_failed` (the atomic write did not complete):

```json
{"detail": {"error": "write_failed", "message": "cannot write CAD document …",
            "document_id": "…", "current_revision": 1, "current_updated_at": "…",
            "note": "The write did not complete; the last valid definition is still on disk at current_revision."}}
```

In both cases the previous definition and its revision remain on disk and
readable. Geometry is validated **before** the write, and a write stages to a
temporary file, `fsync`s it and `os.replace`s it into position, so an
interrupted save leaves the previous file untouched. Staging debris older than
five minutes is purged on the next save and never appears in `GET
/cad/documents`.

## Limits

- The store is single-machine and file based: one document directory, JSON
  records, POSIX advisory locks (`fcntl`; `msvcrt` on Windows). It is not a
  multi-user database and has no merge algorithm — only reload or explicit
  reapply. Each document has a zero-byte `.cad-doc-<id>.lock` file beside its
  record; it carries no state and is excluded from document listings.
- `write_audit` keeps the last 20 writes; older entries are dropped.
- A derived stamp records *which* revision produced the output, not a hash of
  the output. Measurement summaries are the last accepted measurement only.
- When the exact kernel is unavailable, every measurement reports
  `geometry_representation: "triangulated_solid"` and
  `measurement_method: "mesh_integration"`; STEP export stays disabled.
