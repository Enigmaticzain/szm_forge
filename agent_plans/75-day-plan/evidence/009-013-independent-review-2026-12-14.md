# Independent review · assignments 009, 010, 011, 012, 013, 014, 017

**14 December 2026 · Reviewer role: independent QA.** Approved base
`86967f4b900bfefca1635a841a4810d6dd13e23f`, tree `a47ff477…`. Exact kernel:
CadQuery 2.8.0 / OCP 7.9.3.1.1. All checks were driven through the real service
routes, not through author tests.

## Amendment to earlier evidence — a probe defect of mine

The first 011 sweep reported "51/51 advertised hex-bolt sizes build". **That
result was meaningless.** `/cad/standard-part` takes a nested `params` object; I
sent `size` at the top level, so every request silently fell back to the M8
defaults and I measured M8 fifty-one times. The same mistake produced a
false "silent substitution" finding for five part families.

Corrected: the route validates against the catalogue and rejects bad values.

```text
{"part":"hex_bolt","params":{"size":"NOPE","length":40}}  -> 422 unsupported_option
  "'NOPE' is not an offered thread size for hex_bolt; offered values include M3, M4, ..."
```

This is recorded because the first version of this report would have been wrong.
All results below use the corrected request shape.

## 009 · Standard-part export representation

| Check | Expected | Observed |
| --- | --- | --- |
| M8 rod STL is a closed mesh at 8 mm | watertight, 8.000 mm | **watertight**, winding-consistent, 7,324 triangles, major dia **8.000 mm**, span **20.000 mm** |
| OCP-enabled box still exports STEP | valid STEP | **200**, 15,426 bytes, starts `ISO-10303-21;` |
| Exact STEP for mesh-native rod refused | named capability response | **501**, `reason_code: mesh_native_definition`, `required_representation: exact_brep`, part named in the message |

**Verdict: accept.** Both checks pass.

## 010 · Document persistence and revision conflicts

Using a real sketch document and the extrusion command:

```text
create plate (100 x 60)                         -> 201, revision 1
editor1 commits 6 mm                            -> 200, revision 2, thickness 6.0
editor2 still holds revision 1, writes 8 mm     -> 409 "stale document revision 1; current revision is 2"
reopen                                          -> revision 2, thickness 6.0   (6 mm persisted)
invalid thickness -5 mm                         -> 422, revision 2, thickness 6.0 intact
```

**Verdict: accept.** The first editor's change survives, the stale write is
refused with both revisions named, and a failed build preserves the last valid
definition with its revision visible.

## 011 · Buildable catalogue combinations (F08)

Corrected sweep of every advertised hex-bolt size:

| Measure | Result |
| --- | --- |
| Advertised sizes | 51 |
| Built successfully | **51 / 51** |
| Distinct partIds | **51 of 51** — no collisions, so no silent substitution |
| Invalid designations `NOPE`, `M7x99` | **422 `unsupported_option`** with the offered values listed |

**F08 closed.** `1/4-20` — the original defect, which returned 422 — now builds
with real inch head data:

| Size | pitch mm | head s mm | head k mm |
| --- | ---: | ---: | ---: |
| M8 | 1.25 | 13.0 | 5.3 |
| 1/4-20 | 1.27 | 11.113 | 4.14 |
| 5/16-18 | 1.4111 | 12.7 | 5.359 |
| 1-8 | 3.175 | 38.1 | 15.926 |

The 1/4-20 pitch of 1.27 mm is 25.4/20 exactly. A valid `1/4-20` threaded rod
and an `M8` hex bolt both still build.

**Verdict: accept.**

## 012 · Traceable dimensions and material properties

Same 1,000 mm³ body, exact kernel:

| Density | Volume | Mass | Expected |
| --- | ---: | ---: | ---: |
| 1,000 kg/m³ | 1,000.0 mm³ | **0.001 kg** | 0.001 kg |
| 9,000 kg/m³ | 1,000.0 mm³ | **0.009 kg** | 0.009 kg |
| not supplied | 1,000.0 mm³ | `null` | must stay unknown |

With no density the response carries `density_kg_m3: null` and `mass_kg: null`
rather than inventing a figure.

**Verdict: accept.**

## 013 · Constrain the plate sketch in real units (F11, F12)

The plan's own probe against the source path:

```text
check_sketch.py --source  ->  22 cases, 22 passed, 0 failed
  11 on /api/sketch/extrude  ·  11 on /cad/sketch/extrude
```

Editing check, exact kernel:

| Plate | Expected | Observed |
| --- | ---: | ---: |
| 100 × 60 × 6 mm | 36,000 mm³ | **36,000.0 mm³** |
| 120 × 60 × 6 mm (width 100 → 120) | 43,200 mm³ | **43,200.0 mm³**, height 60 held |
| degenerate 0-width sketch | rejected | **422**, and the valid 100 mm sketch still measured 36,000.0 mm³ |

**F11 and F12 close on these checks. Verdict: accept.**

## 014 · Editable plate extrusion on the exact kernel

```text
sketch 100 x 60, extrude 6 mm  -> 200, revision 2, exact_brep, 36000.0 mm3
edit thickness 6 -> 8 mm       -> 200, 48000.0 mm3
zero thickness                 -> 422 "Input should be greater than 0"
negative thickness             -> 422 "Input should be greater than 0"
stale revision                 -> 422 "Input should be greater than or equal to 1"
after all failures            -> revision 2, thickness 6.0   (valid solid kept)
open perimeter via extrusion   -> 422 "open sketch perimeter: close the profile before extrusion"
```

**Verdict: accept.** Both checks pass on the document/editor path.

## 017 · Thread geometry and mating limits

| Case | Result |
| --- | --- |
| M8 × 1.25 bolt + M8 nut, tolerance classes 6g/6H declared | `compatible`, `nominalMatch: true`, no issues |
| Same pair with **no** tolerance class | `undetermined`, `verifiedFit: false`, `E_THREAD_CLASS_UNVERIFIED` |
| M8 × 1.0 nut against an M8 × 1.25 bolt | `incompatible`, `E_THREAD_PITCH_MISMATCH` |
| Left-hand nut against a right-hand bolt | `incompatible`, `E_THREAD_HAND_MISMATCH` |

Thread record on the built part:

```text
designation "M8 × 1.25" | family iso_metric | profile iso
pitch {value 0.00125, unit m, provenance catalogue, source "Forge ISO 261 coarse/fine tables"}
lead  {value 0.00125, unit m, provenance derived,  source "pitch × starts"}
starts 1 | hand right
```

The lead is derived from pitch × starts and carries its own provenance, and the
absent tolerance class never claims a verified fit.

**Verdict: accept.**

## New defect found — F15

`/cad/mass-properties` **ignores `SketchSpec.closed`**:

```text
points [[0,0],[100,0],[100,60]]  closed=false -> 200, 18000.0 mm3
points [[0,0],[100,0],[100,60]]  closed=true  -> 200, 18000.0 mm3
```

`closed=false` and `closed=true` return the identical signed volume, so the flag
is not read on this route while the extrusion route does honour it. This is the
same class of error as F12 — a solid is produced for a profile that was declared
open — but on the measurement entry point rather than the editor.

It does **not** fail 014, whose checks are about the editable extrusion path,
which rejects open perimeters correctly. Filed against **016** (mass properties
and units against analytic shapes), where measurement-route validation belongs.
Recorded in [MISTAKES.md](../MISTAKES.md) as F15. No accepted card is reopened.

## Route forward

With 009, 010, 011, 012, 013, 014 and 017 accepted the plate chain opens:

| Card | Prerequisites | State |
| --- | --- | --- |
| 015 | 013, 014 | **both now accepted — free to assign** |
| 016 | 012, 014 | **free to assign, with F15 attached** |
| 018 | 007, 010 | waiting on 007 |
| 019 | 012, 016 | waiting on 016 |
| 020 | 015, 017, 018 | waiting on 015 and 018 |
