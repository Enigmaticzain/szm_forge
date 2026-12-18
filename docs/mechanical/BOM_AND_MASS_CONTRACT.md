# BOM, Mass Properties and Assembly Persistence Contract

**Status:** shipped in Plan 03 batch 03C · **Owner:** `src/Mechanical/`
**Consumers:** 03D acceptance (gearbox + second machine), Plan 10, BOM UI, AI service

This document is the contract for derived assembly data. It exists because the
plan's acceptance gate ("recalculates BOM/mass/inertia, saves/reopens with stable
IDs") is only meaningful if the *honesty rules* for missing data are written down.

---

## 1. Why this is not `Assembly/AssemblyGraph.hpp`

An earlier `AssemblyGraphManager` already computes quantity, total mass and a
centre of mass. It is **not** reused, for four specific reasons:

| Requirement | `AssemblyGraphManager` | This module |
|---|---|---|
| Provenance per BOM line | absent | `sourceKey`, `massProvenance`, `massMethod` |
| Distinguish "no mass" from "0 kg" | impossible (`float Mass = 0`) | `massAvailable` + `Provenance::Unavailable` |
| Inertia tensor aggregation | **not implemented at all** | rotated + parallel-axis transported, `inertiaComplete` |
| Stable output order | `unordered_map` iteration → nondeterministic | sorted by `partId`, instances sorted |

The legacy class is left untouched so existing callers keep working. The overlap is
recorded here rather than silently forked.

---

## 2. Honesty rules (non-negotiable)

1. **A missing mass is never treated as zero.** The occurrence is excluded from
   totals, counted in `unavailableMassCount`, and explained in `totals.notes`.
2. **A missing inertia tensor is never estimated.** `inertiaComplete` stays false
   and `inertia` is zeroed rather than filled with a plausible guess.
3. **Every derived number carries the weakest provenance it depends on.**
   Mixing `Catalogue` and `Estimated` masses yields `Estimated` totals.
4. **An unresolvable part invalidates the whole BOM.** Dropping a line silently is
   worse than refusing, because a BOM that is quietly short is indistinguishable
   from a correct one.
5. **No default efficiency.** `MeshEfficiency` is value-initialised to
   `available = false`, so an unfilled efficiency cannot contribute 1.0.

---

## 3. `BuildBom`

```cpp
struct AssemblyOccurrence {
    std::string instanceName;   // stable id, unique in the document
    std::string partId;         // must resolve via FindPart()
    Transform3  placement;      // part-local -> assembly
    int         quantity = 1;
    std::string materialOverride;  // recorded, NOT applied to mass
    std::string notes;
};

BomResult BuildBom(const std::vector<AssemblyOccurrence>&);
```

### 3.1 Mass and centre of mass

```
m_total = sum(m_i * q_i)
COM     = sum(m_i * q_i * T_i(com_i)) / m_total
```

`T_i` is the occurrence's `Transform3`; `com_i` is the part-local centre of mass
from the 03A `MassProperty`.

### 3.2 Inertia

Each part tensor is (a) rotated into the assembly frame, (b) shifted to the
assembly centre of mass:

```
I'  = R I Rᵀ
I'' = I' + m (|d|² E − d dᵀ)
```

where `d` is the vector from the part's own centre of mass to the assembly centre
of mass. This is the full parallel-axis theorem, including the off-diagonal terms —
not just the diagonal shortcut, which is wrong for any non-centrally-placed part.

`TransportInertia()` exposes this step directly so it can be tested against
hand-computed values (the fixture does exactly that with a solid cylinder:
`Izz = m r²/2`, `Ixx = Iyy = m(3r² + h²)/12`).

### 3.3 Tensor packing

Six independent components, row-major: `Ixx Iyy Izz Ixy Iyz Ixz`.

`PrincipalMoments()` returns sorted eigenvalues (Jacobi iteration, no dependency);
`TensorDeterminant()` equals the product of the principal moments.

---

## 4. Persistence: `SaveAssembly` / `LoadAssembly`

### 4.1 Format

```json
{
  "format": "szm.assembly",
  "version": 1,
  "name": "...",
  "description": "...",
  "createdWith": "...",
  "occurrences": [
    {
      "instanceId": "INST-0",
      "partId": "BRG-6202",
      "quantity": 1,
      "placement": {
        "rotation": [ ... 9 doubles ... ],
        "translation": [x, y, z]
      },
      "materialOverride": "...",
      "notes": "..."
    }
  ],
  "gearStages": ["GEAR-Z12", "GEAR-Z24", "GEAR-Z16", "GEAR-Z48"],
  "notes": "..."
}
```

### 4.2 Stable identifiers

- `instanceId` is **stored and preserved verbatim**. It is never regenerated.
- A document that omits `instanceId` is **rejected**. Inventing one would silently
  break every reference keyed on the original (undo records, BOM diffs, kinematics).
- Duplicate ids are rejected at load.
- `InstanceIdAllocator` exists for incremental authoring; `Reserve()` seeds it from
  a loaded document, and `Next()` skips any id already present, including ids that
  do not follow the allocator's own `PREFIX-n` scheme.

### 4.3 Round-trip guarantee

`Save → Load → Save` is **byte-identical**, including transforms whose components
are not exactly representable in decimal (`0.123456789012345`, `1e-7` are asserted
in the fixture). This is what makes saved assemblies diffable and reviewable.

### 4.4 Rejections

| Condition | Result |
|---|---|
| not JSON / root not an object | rejected |
| `format` ≠ `szm.assembly` | rejected |
| `version` missing, non-integer, `< 1`, or `> 1` | rejected with the version named |
| missing `instanceId` | rejected ("refusing to invent one") |
| unknown `partId` | rejected, part named |
| duplicate `instanceId` | rejected |
| missing / malformed placement | rejected |
| non-finite rotation or translation | rejected |

Loading never throws and never returns a partially-populated document.

---

## 5. Kinematics: `Kinematics.hpp`

### 5.1 Convention (recorded because the inverse is common in industry)

```
ratio = omega_output / omega_input          (magnitude)
reduction = 1 / ratio
```

A "6:1 reducer" has `ratio = 1/6` and `*ReductionRatio` returns `6.0`.

For one mesh: `omega_driven / omega_driver = z_driver / z_driven`.
A 48-tooth driver turning a 24-tooth gear speeds it up: ratio 2.0.

Direction: rotation is signed about the gear's own +Z. Two **external** gears in
mesh turn in opposite directions, so each external mesh multiplies the direction by
−1. An **internal** (ring) mesh multiplies by +1.

### 5.2 Efficiency

`MeshEfficiency` carries `available`, `value`, `basis` (free text: where the number
came from) and `notes`. Values outside `0 < η ≤ 1` are rejected as unusable rather
than clamped. When any mesh efficiency is missing:

- `efficiencyComplete = false`
- `overallEfficiency = 0`
- `torqueRatioWithEfficiency = 0` (not silently equal to the ideal ratio)

The ideal ratio and ideal torque ratio are still reported, because they are exact
geometry and do not depend on the missing data.

### 5.3 The 03D acceptance gate, and a real constraint found

The gate states: *"48→32 teeth changes 6:1→4:1"*.

**A three-gear chain cannot express this.** In `A → B → C` the ratio is exactly
`A/C`; the middle gear cancels. For an output-gear change the gate would require
`A/48 = 6` and `A/32 = 4`, i.e. `A = 288` **and** `A = 128` simultaneously.

A real two-shaft train does satisfy it:

```
A(12) → B(24)   on the input shaft
C(16) → D(48)   on the output shaft
ratio = (A/B) · (C/D) = 0.5 · 0.3333 = 1/6      → 6:1

D → 32:
ratio = (A/B) · (C/D) = 0.5 · 0.5    = 1/4      → 4:1   ✔
```

`EvaluateTwoStageReduction(A, B, C, D)` encodes this, and the fixture asserts both
the gate and the cancellation property of a three-gear chain so the limitation is
captured in code, not just in prose. **03D should use the four-gear form.**

---

## 6. What is deliberately not modelled

- **Gear geometry in the catalogue.** No gear parts ship yet; `GearReferenceDiameter`
  and friends exist in 03A, but tooth tables need a gear-calculator review (ISO 6336
  rating data must not be invented). 03D will need real gear records.
- **Gear rating** (allowable torque, bending/contact stress) — out of scope.
- **Material overrides do not change mass.** There is no density model in this
  batch; the override is recorded and flagged in the BOM line notes.
- **Centre distances are not re-validated after a tooth change.** 03D must check,
  because a real 48→32 change moves the centre distance.
- **Belt/chain relations** use the no-slip pitch-diameter ratio only; no belt length
  or tension calculation.
- **No file I/O.** The caller reads and writes the string; policy stays outside the
  mechanical layer.

---

## 7. Verification

`tests/test_mechanical_kinematics_bom.cpp` — **121 checks, 0 failures** at
`-Werror -O1`. Coverage:

| Area | Checks |
|---|---|
| 6:1 → 4:1 gate, direction, torque | §1 |
| three-gear cancellation (why four gears are needed) | §1b |
| direction convention, internal vs external | §2 |
| invalid trains, belt guards | §3 |
| efficiency completeness and rejection | §4 |
| BOM with unavailable mass | §5 |
| parallel-axis, rotation, principal moments, determinant | §6 |
| ordering, duplicate/unknown/zero-quantity rejection | §7 |
| byte-identical round-trip, exact doubles | §8 |
| malformed documents, missing ids, version gate | §9 |
| id allocator collisions | §10 |
| loaded document → BOM → kinematics | §11 |

**Mutation check:** inverting the mesh ratio turns the suite from 0 to 12 failures.
