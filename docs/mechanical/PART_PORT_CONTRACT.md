# Mechanical Part & Port Contract (Plan 03 · batch 03A)

**Status:** implemented and unit/contract-tested on `arena/b8bfc406-szm-forge`
(base `369402bb5`, committed implementation: see `docs/reports/ROADMAP_2026-12-07_PLAN_03_03A.md`).
**Scope:** reusable part definition, mating ports/datums, compatibility rules,
standards-based library records and their provenance. **Not in scope:** snapping,
joint solving, kinematics, BOM — those are 03B/03C and are explicitly not claimed here.

---

## 1. Why a contract

Plan 03 requires that a mechanism be assembled from *parts with interfaces*, not
from hand-positioned meshes. That only works if every part can answer:

1. What am I? (stable id, standard, data revision, source)
2. What are my mating interfaces? (ports: type, size, tolerance, frame, limits)
3. What is physically known about me? (mass/inertia **with provenance**, or "unavailable")
4. What is *not* modelled? (an explicit list the UI must display)

The contract lives in `src/Mechanical/` with **no CAD-kernel, ECS or solver
dependency**, so it can be tested independently and consumed later by the
assembly layer.

## 2. Units, frames and identifiers

| Concern | Rule |
|---|---|
| Length | **metres** everywhere in the model. Catalogue tables are authored in mm and converted exactly once in the loader. |
| Mass / inertia | kg, kg·m² about the centre of mass |
| Angle | radians (pressure angle, helix angle) |
| Torque / force | N·m, N |
| Frame | part-local, right-handed. `origin` + unit `axis` (outward normal / rotation axis) + `refDir` |
| Identity | `partId` is stable (`BRG-6202`, `FST-ISO4017-M8x30`); ports have ids unique within the part |

A port **never** carries a world transform. Placement is an assembly-layer
concern; putting a world pose on a catalogue record is how "visual placement"
gets confused with "solved assembly".

## 3. Port taxonomy

| Kind | `size` means | Required attributes |
|---|---|---|
| `shaft` / `bore` | journal / bore diameter | `width_m` |
| `keyway` / `key` | key width *b* | `height_m` (`keyway_depth_m`+`hub_depth_m` for depth checks) |
| `gear_mesh` | reference diameter *d = m·z / cos β* | `module`, `count` (teeth), `pressureAngleRad`, `face_width_m` |
| `sprocket` | pitch diameter | `count`, `chain_pitch_m`, `roller_diameter_m` |
| `chain` | chain pitch | `roller_diameter_m`, `inner_width_m` |
| `bolt_pattern` | nominal thread diameter | `count`, `clearance_hole_m`, `pitch_m` |
| `thread` | nominal thread diameter | `pitch_m` |
| `mounting_face` | face width | `face_height_m` |
| `timing_pulley` | belt pitch | `count`, `belt_width_m` *(belt parts not catalogued yet)* |
| `spring_seat`, `fluid_port`, `signal_port` | metadata | — |

Validation (`ValidatePort`) returns stable issue codes (`E_PORT_*`, `W_PORT_*`).
A missing required attribute is an issue, not a defaulted zero.

## 4. Tolerances and fits

`Tolerance{nominal, upper, lower}` holds **signed deviations in metres**.
`upper == lower == 0` means *limits not declared* — deliberately distinguishable
from "exact size".

`ClassifyCylindricalFit(hole, shaft)` returns:

| Result | Condition |
|---|---|
| `clearance` | hole min − shaft max ≥ 0 |
| `transition` | ranges overlap (H7/k6) |
| `interference` | hole max − shaft min ≤ 0 |
| `undetermined` | either side has no declared limits |

## 5. Compatibility verdicts

`CheckCompatibility(portA, portB, options) → {verdict, fitClass, issues, notes, …}`

| Verdict | Meaning | UI expectation |
|---|---|---|
| `compatible` | every declared condition holds | allow snap |
| `marginal` | holds only under a declared policy (e.g. H7/k6 transition accepted) | warn + require confirmation |
| `incompatible` | a declared condition fails | block, show `issues[].detail` |
| `undetermined` | not enough declared data | block, ask for data — **never** guess |

Implemented rules and their stable codes:

| Pair | Rule | Failure codes |
|---|---|---|
| shaft ↔ bore | ISO 286 clearance classification | `E_FIT_INTERFERENCE`, `W_FIT_TRANSITION`, `E_FIT_LIMITS_UNDECLARED`, `W_SEAT_WIDTH_MISMATCH` |
| key ↔ keyway | width fit + key height vs `t1 + t2` | `E_KEY_CONFLICT`, `W_SEAT_WIDTH_MISMATCH` |
| gear ↔ gear | module, pressure angle, helix compatibility | `E_GEAR_MODULE_MISMATCH`, `E_GEAR_PRESSURE_ANGLE_MISMATCH`, `E_GEAR_HELIX_MISMATCH`, `E_GEAR_HELIX_ANGLE_MISMATCH` |
| sprocket ↔ chain | pitch family + roller diameter | `E_CHAIN_PITCH_MISMATCH`, `E_CHAIN_ROLLER_MISMATCH`, `E_UNSUPPORTED_PAIR` |
| bolt_pattern ↔ thread | nominal size, pitch, clearance hole > nominal | `E_FASTENER_SIZE_MISMATCH`, `E_THREAD_PITCH_MISMATCH`, `E_CLEARANCE_HOLE_TOO_SMALL` |
| mounting_face ↔ mounting_face | face size equality | `E_FACE_SIZE_MISMATCH` |
| anything else | refused | `E_PORT_KIND_MISMATCH`, `E_COMPAT_RULE_MISSING` |

**Deliberate design decision:** a nominal oversize shaft (17 mm into a 15 mm
bore) is reported as `incompatible / E_FIT_INTERFERENCE` **even when tolerances
are undeclared**, because the conflict is physical, not statistical. Everything
else with undeclared limits stays `undetermined`.

## 6. Provenance

| Label | Meaning | Allowed in BOM mass total? |
|---|---|---|
| `catalogue` | transcribed from a named standard/vendor table | yes |
| `derived` | computed exactly from catalogued dimensions | yes, labelled |
| `estimated` | idealised envelope — **not** a verified mass | no, must be flagged |
| `unavailable` | deliberately absent | no |

Every part cites a `sourceKey` that must exist in the source table; an uncited
part fails `ValidatePart` with `E_PART_SOURCE_EMPTY`. Every part also lists
`unsupported` fields so a UI cannot pretend the model is complete.

Bearing and fastener **masses are intentionally `null`**: they are vendor
specific (product class, seals, coating). Estimating them would contaminate a
BOM, which Plan 03 explicitly forbids.

## 7. Library shipped in 03A

| Category | Records | Standard | Notes |
|---|---|---|---|
| bearing | 15 | ISO 15:2017 | 6000/6200/6300, d = 10–20 mm; H7 bore + k6 recommended shaft fit attributes |
| fastener | 63 | ISO 4017:2022 / ISO 4762:2004 / ISO 273 | M6–M20 hex, M6–M12 SHCS, lengths 16–60 mm |
| key | up to 24 | DIN 6885-1 | 8 sections, lengths inside the recommended range |
| chain | 4 | ISO 606:2015 | 06B / 08B / 10B / 12B |
| gear, spring, belt | **0** | — | not catalogued: tooth geometry and vendor spring/belt tables must not be invented |

Gears are supported as a *port kind* (mesh rules, derived diameters, centre
distance are tested), but no gear parts are shipped until a gear calculator
review lands. This is intentional: a wrong gear table is worse than none.

## 8. Consumption rules for 03B (snapping/joints)

1. Snap candidates are generated from **ports**, never from picked mesh faces.
2. `undetermined` must present as "cannot verify" with the missing field named.
3. `marginal` requires an explicit user acknowledgement before commit.
4. Every committed mate records: part ids, port ids, verdict, applied options
   (`acceptTransitionFit`, `axialSeatSlack`), and the library schema version.
5. Mass/BOM rollups must propagate each part's `mass.provenance`; `unavailable`
   rows are visible gaps, not zeros.

## 9. Verified numeric anchors

| Anchor | Value | Source |
|---|---|---|
| H7/k6 at ⌀15 | −12 µm … +17 µm | ISO 286-2 |
| H7/h6 at ⌀15 | 0 … +29 µm | ISO 286-2 |
| H7/p6 at ⌀15 | interference | ISO 286-2 |
| 6202 | 15 × 35 × 11 mm | ISO 15 |
| ISO 4017 M10 | P 1.5, s 16, k 6.4 | ISO 4017 |
| ISO 4762 M8 | dk 13, k 8, socket 6 | ISO 4762 |
| ISO 273 medium M8 / M10 / M20 | 9.0 / 11.0 / 22.0 mm | ISO 273 |
| DIN 6885 8×7 key | t1 4.0, t2 3.3 | DIN 6885-1 |
| 08B chain | p 12.700, d1 8.51, b1 7.75 | ISO 606 |
| m2 z24/z48 centre distance | 72.000 mm | arithmetic |

Tolerances: catalogue transcription is asserted exactly in SI (`1e-12` m);
derived geometry uses `1e-12` m absolute. This is **arithmetic regression only**
and does not certify physical gear accuracy (see `VALIDATION_FRAMEWORK.md`).
