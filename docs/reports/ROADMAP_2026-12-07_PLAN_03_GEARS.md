# Plan 03 — Gear Catalogue (03D prerequisite)

**Date:** 2026-12-07
**Base:** `main` @ `369402bb5` — branch `arena/b8bfc406-szm-forge`
**Predecessors:** 03A `23598dd8c` · 03B `c69644bdb` · 03C `66922109d`
**Guardrails:** no fabricated engineering values · provenance and units · audit before reuse

---

## 1. Why this batch exists

03C ended with a blocker: the catalogue had **no gear records**, so 03D could not
assemble the two-stage gearbox without inventing tooth data. `Library.hpp` had
recorded the omission deliberately:

> gear tooth geometry tables and gear rating (needs a gear calculator review;
> AGMA/ISO 6336 data must not be invented)

This batch resolves the *geometry* half of that and leaves the *rating* half
explicitly unmodelled.

---

## 2. Sources consulted (recorded in the library source table)

| Key | Standard | Values used | How verified |
|---|---|---|---|
| `ISO54-1996` | ISO 54:1996 — Cylindrical gears, **modules** | Series 1 preferred modules | Module series cross-checked across four independent references (see below) |
| `ISO53-1998` | ISO 53:1998 — **Standard basic rack tooth profile** | Table 2: `aP` 20°, `haP` 1 m, `cP` 0.25 m, `hfP` 1.25 m, `rfP` 0.38 m | Read from the published standard preview text, plus the JIS B 1701-1 rendering of the same table |

**ISO 54 Series 1** (used): `0.5, 0.8, 1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10 …`

Two discrepancies were found in secondary sources and resolved by preferring the
standard text:

- One summary listed Series 1 as including `1.125, 1.375, 1.75 …`; those are
  **Series 2**. The standard is explicit that Series 1 is preferred and Series 2 is
  the fallback. Only Series 1 is used here.
- One source quoted the avoided module as `6.5`, another as `6.75` (a
  preview-rendering artefact); `6.5` is correct. **Neither is used**, so the
  discrepancy does not affect any shipped record.

**ISO 53 Table 2** is unambiguous across the ISO preview and the JIS translation:
`aP = 20°`, `haP = 1m`, `cP = 0.25m`, `hfP = 1.25m`, `rfP = 0.38m`.

---

## 3. What shipped

13 gear records — geometry only:

| Module | Teeth | Face width |
|---|---|---|
| 1.5 mm | 20, 40 | 15 mm |
| 2 mm | 20, 24, 32, 48, 50, 60 | 20 mm |
| 3 mm | 20, 24, 32, 48, 50 | 30 mm |

### 3.1 Geometry (exact arithmetic on the standard values)

```
d  = m z            reference diameter    → port.size
da = d + 2 m        tip diameter
df = d − 2.5 m      root diameter
h  = 2.25 m         whole depth
c  = 0.25 m         bottom clearance
rf = 0.38 m         basic rack fillet radius
p  = π m            circular pitch
α  = 20°            pressure angle
x  = 0              standard (unshifted) gear
```

`port.size` holds the **reference diameter** because the 03A mesh rule computes
`a = (d_A + d_B)/2`. Verified: m2 z20 ↔ m2 z50 reports a 70 mm centre distance.

### 3.2 Mass properties — `Derived`, with the formula on the record

```
A_root  = π/4 · df²
A_teeth = ½ · π/4 · (da² − df²)        # mean-area estimate for the tooth band
m       = (A_root + A_teeth) · b · ρ   # ρ = 7850 kg/m³ (plain carbon steel)
Izz     = ½ m r²,  Ixx = Iyy = ¼ m r²  # r = df/2
```

`MassProperty::provenance = Derived` and `method` names both the geometry basis and
the density assumption, so no consumer can mistake it for catalogue data. The
fixture recomputes the formula independently and compares to 1e-12 kg.

### 3.3 Mesh compatibility uses the existing 03A rules unchanged

- same module + same pressure angle → `Compatible`, centre distance reported
- different module → `Incompatible` with `E_GEAR_MODULE_MISMATCH`
- gear ↔ bearing bore → not compatible

---

## 4. The 03D acceptance train, now built from catalogue parts

Using the four-gear form established in 03C:

```
A  GEAR-M2-Z20  →  B  GEAR-M2-Z50      stage 1, a = 70 mm
C  GEAR-M2-Z20  →  D  GEAR-M2-Z48      stage 2, a = 68 mm
ratio = (20/50)·(20/48) = 0.4 · 0.4167 = 1/6   → 6:1 ✔

D 48 → 32 teeth (GEAR-M2-Z32), a = 52 mm
ratio = (20/50)·(20/32) = 0.4 · 0.625  = 1/4   → 4:1 ✔
```

**Why these tooth counts:** an earlier candidate train used a 12-tooth input gear,
which at 20° pressure angle is below the undercut limit `z_min = 2/sin²α ≈ 17.1`
and would be a poor design even though the ratio was exact. The shipped train keeps
**every gear at z ≥ 17**, so the 6:1 → 4:1 gate is met by a train that is actually
manufacturable with standard unshifted cutters.

**03D caution:** the 48 → 32 change moves the stage-2 centre distance from 68 mm to
52 mm. The train does **not** fit the same housing. 03D must re-lay-out the gearbox
rather than treat the swap as drop-in. This is asserted in the fixture as a 16 mm
delta.

---

## 5. Verification (commands actually run)

```bash
g++ -std=c++20 -Wall -Wextra -Wpedantic -Werror -O1 -Isrc \
    -isystem build2/_deps/nlohmann_json-src/include \
    src/Mechanical/{Ports,Compatibility,Library,Json,Snap,Kinematics,Bom,Persistence}.cpp \
    tests/test_mechanical_gears.cpp -o /tmp/test_gears
/tmp/test_gears
```

```
=== Plan 03 — gear catalogue (03D prerequisite) ===
[1] every gear satisfies the ISO 53 geometry
[2] mass properties are Derived, reproducible and honest
[3] mesh compatibility uses the 03A gear rules
[4] 03D gate from real catalogue records: 6:1 -> 4:1, no undercut
[5] the gear train produces a real BOM with derived mass
[6] undercut limit is recorded, not silently ignored
=== 234 checks, 0 failures ===
```

| Check | Result |
|---|---|
| Gear fixture, `-Werror -O1` | **234 checks, 0 failures** |
| 03A fixture (now 105 parts) | **409 checks, 0 failures** |
| 03B fixture | 93 checks, 0 failures |
| 03C fixture | 121 checks, 0 failures |
| CTest, 3 targets | **100% passed** |
| Python parity suite | **33 passed** (gears mirrored) |
| Mutation: `da = d + 1m` instead of `+2m` | suite turns red — **16 failures** |
| Catalogue size | **105 parts** (92 + 13 gears) |

---

## 6. A test defect this batch exposed

The 03A fixture checked source traceability with a **hardcoded allow-list** of the
seven source keys that existed at the time:

```cpp
Check(part.sourceKey == "ISO15-2017" || ... || part.sourceKey == "ISO606-2015",
      part.partId + " cites a known source");
```

Every new standard therefore failed as "cites a known source" even though the
source was correctly registered — a false negative that would have punished exactly
the behaviour the guard was meant to encourage. Replaced with a lookup into the real
source table:

```cpp
Check(LibrarySources().count(part.sourceKey) == 1, ...);
```

The Python parity test caught the same gap from the other side: it failed with
`Extra items in the left set: {'gear'}` until the mirror was updated. That is the
parity test working as intended.

---

## 7. Deliberate gaps (not claimed as done)

1. **Gear rating is not modelled.** No allowable torque, bending or contact stress.
   ISO 6336 / DIN 3990 calculations are out of scope and were explicitly avoided.
2. **No involute flank geometry.** The records carry diameters, not tooth profiles.
   A mesh preview that draws teeth needs a separate generator.
3. **No bore/hub/keyway.** A gear's shaft interface is a design decision; 03D must
   specify it. `Shaft`/`Bore`/`Keyway` ports exist in the contract for that.
4. **No profile shift.** All records are `x = 0`. Sub-17-tooth designs would need it.
5. **Helical gears not catalogued.** The port carries `helixAngleRad` and the
   compatibility rules already handle it, but no records are shipped.
6. **Density is a named assumption**, not a material selection. A material-aware mass
   needs the `src/Materials` integration that this batch does not attempt.
7. **Internal (ring) gears not catalogued.**

---

## 8. Files

```
src/Mechanical/Library.cpp          + gear table, MakeGear, ISO 54/53 sources
tests/test_mechanical_gears.cpp     new (234 checks)
ai_service/mechanical_library.py    + gear mirror and sources
docs/mechanical/PART_PORT_CONTRACT.md  + §7b spur gear section
CMakeLists.txt                      + CTest entry for the gear fixture
```

`SZM_Mechanical_Library` remains Eigen-free; the gear records are pure data.
