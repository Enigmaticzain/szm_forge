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

## 7b. Spur gears (added for 03D)

Gears are **geometry-only catalogue records**. Every dimension is exact arithmetic
on published standard values; nothing is measured or vendor-supplied.

**Sources**

| Key | Standard | What was used |
|---|---|---|
| `ISO54-1996` | ISO 54:1996 — Modules | Series 1 preferred modules only (Series 2 deliberately unused) |
| `ISO53-1998` | ISO 53:1998 — Standard basic rack tooth profile | Table 2: `aP` 20°, `haP` 1m, `cP` 0.25m, `hfP` 1.25m, `rfP` 0.38m |

**Geometry** (all in SI, `m` is the module)

```
d  = m z            reference (pitch) diameter   ← port.size
da = d + 2 m        tip diameter
df = d - 2.5 m      root diameter
h  = 2.25 m         whole depth
c  = 0.25 m         bottom clearance
rf = 0.38 m         basic rack fillet radius
p  = π m            circular pitch
alpha = 20 deg      pressure angle
x = 0               standard (unshifted) gear
```

`port.size` carries the **reference diameter**, not the tip diameter, because the
03A mesh rule computes the centre distance as `a = (d_A + d_B)/2`.

**Mass and inertia are `Provenance::Derived`**, with the formula recorded in
`MassProperty::method`:

```
A_root  = π/4 · df²
A_teeth = ½ · π/4 · (da² − df²)          # mean-area estimate for the tooth band
m       = (A_root + A_teeth) · b · ρ     # ρ = 7850 kg/m³, plain carbon steel
Izz     = ½ m r²,  Ixx = Iyy = ¼ m r²    # r = df/2 (bounding radius of the body)
```

The density is an **explicit assumption**, named in `method` and therefore visible
to any consumer that reports provenance. It is not a material claim.

**Explicitly NOT modelled** (listed in `unsupported` on every gear):

- involute tooth flank geometry
- allowable torque, bending and contact stress (ISO 6336 / DIN 3990)
- accuracy grade (ISO 1328), material, heat treatment
- profile shift (all records are `x = 0`)

**Undercut:** at `alpha = 20°` a standard unshifted gear undercuts below
`z_min = 2/sin²(alpha) ≈ 17.1`. Every shipped record has `z ≥ 17`; the builder
emits a note automatically if a future record falls below the limit.

**Shipped series** (13 records): m2 z20/24/32/48/50/60, m3 z20/24/32/48/50,
m1.5 z20/40. The m2 series carries the 03D acceptance train
`A20 → B50 | C20 → D48` (6:1) with `D 48→32` (4:1).

### 7c Gear bore and keyway interface (added in 03D)

A gear bore is **not** a standard value: the designer chooses it. The catalogue now
carries one bore and one hub keyway per gear so the gearbox can be assembled, and
records why each diameter was chosen:

| Port | Kind | Size | Reference |
|---|---|---|---|
| `bore` | `bore` (female) | nominal + H7 upper deviation | designer-selected H7 seat |
| `keyway` | `keyway` (female) | key width h9, `height_m`, `hub_depth_m` | DIN 6885-1 hub keyway |

Bore selection for the shipped records: `bore = 20 mm` for the small gears
(z20/z24), `25 mm` for the wheels (z32/z48/z50/z60), so the two-stage 03D train
uses just two bore sizes. Keyway width follows the bore band (20 → b6, 25 → b8).

**Hub keyways must not declare `keyway_depth_m`.** That attribute is the *shaft*
slot depth t1; the hub contributes t2 via `hub_depth_m`. Setting both on one part
makes the matcher add a doubled allowance against the key height and raise a false
`E_KEY_CONFLICT`.

**Keyway tolerance modelling caveat.** DIN 6885-1 specifies the shaft slot as N9
and the hub slot as JS9. Both sides are modelled as N9 here because the hub side
is not separately catalogued. The consequence is that an h9 key in an N9 slot
classifies as a *transition* fit rather than clearance. Dimensional errors are
still caught — a b5 slot against a b6 key reports a 1 mm size mismatch — but the
clearance/transition verdict on keys is pessimistic, not authoritative.

### 7d Shafts (added in 03D)

Three `category = "shaft"` records exist for the gearbox: `SHAFT-03D-INPUT`,
`SHAFT-03D-INTERMEDIATE`, `SHAFT-03D-OUTPUT`. They are not standard parts. Each
journal is an `h6` seat whose diameter is set by the part it carries (a gear bore
or an ISO 15 bearing bore), and the record says so in `notes`. Mass is deliberately
**not** modelled: a stepped shaft's mass needs the full profile, and estimating it
from journal diameters alone would be wrong. The BOM therefore reports `massComplete
= false` for the gearbox rather than a fabricated total.

### 7e Fit validity requires a shared nominal size

A cylindrical fit is only meaningful when both members share a nominal size; in
ISO 286 an `H7` hole and an `h6` shaft on 20 mm are both 20.000 mm and the
deviations carry the play. `ClassifyCylindricalFit` therefore returns
`SizeMismatch` (→ `E_FIT_SIZE_MISMATCH`) when nominals differ by more than 0.5 mm.

This guard was added in 03D after the gearbox fixture exposed the defect: a d20 h6
shaft in a d25 H7 bore computed 5 mm of "clearance" and was reported as a valid
clearance fit. Both limit sets were individually well formed, so no tolerance
check could catch it.

**03D caution:** changing the output gear from 48 to 32 teeth moves the stage-2
centre distance from 68 mm to 52 mm. The train does not fit the same housing; 03D
must re-check the layout rather than assume the swap is drop-in.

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
