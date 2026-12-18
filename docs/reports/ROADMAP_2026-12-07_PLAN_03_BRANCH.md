# Plan 03 — Branch Report: 03A, 03B, 03C and the Gear Catalogue

**Date:** 2026-12-07
**Branch:** `arena/b8bfc406-szm-forge` (base: `main` @ `369402bb5`)
**Pull request:** #19 (draft, `main` ← `arena/b8bfc406-szm-forge`)

This is the consolidated record for the branch. Per-batch detail lives in the
individual reports referenced below; this file exists so a reviewer can see the
whole state, the exact SHAs, and every claim's evidence in one place.

---

## 1. SHA map

| Stage | Commit | Notes |
|---|---|---|
| `main` base | `369402bb5` | branch point |
| 03A — contract + standards library | `23598dd8c` | 18 paths, +4254 |
| 03A — push/post-reset report | `c4fdaeffa` | docs only |
| 03B — snapping, joints, DOF | `c69644bdb` | 12 paths, +2330 |
| 03C — kinematics, BOM, persistence | `66922109d` | 11 paths, +2206 |
| Gear catalogue (03D prerequisite) | `42004814b` | 7 paths, +931 |

Branch tip at the time of writing: **`42004814b`**, local == remote, working tree clean.

**Sandbox resets:** the local pointer rolled back to `369402bb5` four times during
this work while the remote kept the commits. Each time, recovery was: `git fetch`,
compare every file with `git hash-object` against `git rev-parse <tip>:<path>`,
confirm byte-identical, then `git reset --soft <tip>` + `git reset --mixed HEAD`.
**No force-push and no content was ever rewritten.** See §7.

---

## 2. Deliverables by batch

### 03A — part/port contract and standards library

- `src/Mechanical/`: `Ports`, `Compatibility`, `Library`, `Json`
- Static library **`SZM_Mechanical_Library`**, Eigen-free by design
- 92 catalogue parts across 7 sources, SI units, schema 1.0.0, provenance on every record
- `docs/mechanical/PART_PORT_CONTRACT.md`
- Python mirror + `/api/mechanical-library` router + C++/Python parity test

### 03B — snapping, placement, joints

- `Snap.*` — `Transform3`, `ComputeSnap`, `PreviewSnap` with reported residuals
- `PlacementHistory.*` — preview → commit → undo/redo, bounded, acknowledgement gate
- `Joints.*` — `MakeJointMates` + `DiagnoseJoints` (SVD rank)
- `PortMates.*` — full-rank `AxialMate` / `PlanarMate`
- `SZM_Mechanical_Assembly` target (Eigen-gated)

### 03C — kinematics, BOM, persistence

- `Kinematics.*` — ratio, direction, power transmission with explicit efficiency
- `Bom.*` — canonical BOM, mass, COM, parallel-axis inertia
- `Persistence.*` — versioned save/reopen with stable IDs
- `docs/mechanical/BOM_AND_MASS_CONTRACT.md`

### Gear catalogue — 03D prerequisite

- 13 geometry-only gear records (ISO 54 modules, ISO 53 basic rack)
- Derived mass/inertia with the formula and density assumption recorded
- The 03D acceptance train now expressible from real catalogue parts

**Catalogue total: 105 parts** (92 + 13 gears).

---

## 3. Verification reproduced at branch tip

All commands below were run at `42004814b`. Every fixture is a plain
`int main()` binary, built with `-Wall -Wextra -Wpedantic -Werror -O1`.

| Fixture | Command (abbreviated) | Result |
|---|---|---|
| 03A | `src/Mechanical/{Ports,Compatibility,Library,Json}.cpp` + `tests/test_mechanical_library.cpp` | **409 checks, 0 failures** |
| 03B | `…,Snap,Joints,PlacementHistory,PortMates…` + `tests/test_mechanical_snap_joints.cpp` + `src/Assembly/KinematicSolver.cpp` | **93 checks, 0 failures** |
| 03C | `…,Snap,Kinematics,Bom,Persistence…` + `tests/test_mechanical_kinematics_bom.cpp` | **121 checks, 0 failures** |
| Gears | same + `tests/test_mechanical_gears.cpp` | **234 checks, 0 failures** |
| **Total** | | **857 checks, 0 failures** |

| Other evidence | Result |
|---|---|
| CTest (standalone project pulling `src/Mechanical` verbatim) | **3/3 passed** |
| CTest with Eigen removed | **2/2 passed**; assembly target correctly absent |
| Python parity suite | **33 passed** |
| All modules at `-O2 -Werror` | clean |
| Mutation: 03B anti-parallel predicate | red — 20 failures |
| Mutation: 03C mesh ratio | red — 12 failures |
| Mutation: gear `da = d + 1m` | red — 16 failures |

**Numerical tolerance statement:** every fixture tolerance (1e-12 m, 1e-9 rad,
1e-12 kg) is a *floating-point regression* tolerance for checking arithmetic
against hand-computable formulas. None of them is an engineering accuracy claim.

---

## 4. Engineering findings that changed the design

Three findings are worth a reviewer's attention because they invalidated a
"reasonable-looking" approach.

### 4.1 The legacy mate layer is numerically unsound (03B)

`ConcentricMate` declares 4 rows but has **rank 3 at every pose**; its
cross-product orientation residual vanishes together with its derivative. As a
consequence `KinematicSolver::GetSystemDOF()` reports **0 DOF where the truth is
3** for duplicated planar mates — silently, with no error. New full-rank mates were
written; the legacy class was left untouched (§6).

### 4.2 The 03D gate cannot be a three-gear chain (03C)

In `A → B → C` the ratio is exactly `A/C`; the middle gear cancels. The gate
("48→32 changes 6:1→4:1") would need `A = 288` and `A = 128` simultaneously. A
real two-shaft train satisfies it exactly.

### 4.3 The gate train must avoid undercut (gears)

The first working train used a 12-tooth input gear. The ratio was exact but
`z_min = 2/sin²α ≈ 17.1` at 20° pressure angle, so it would undercut. Re-solved to
keep **every gear at z ≥ 17** while preserving the exact 6:1 → 4:1 behaviour.

---

## 5. Acceptance-gate status

Plan 03 acceptance: *"Actual UI configures/attaches parts, rejects incompatibility,
solves motion, recalculates BOM/mass/inertia, saves/reopens stable IDs. G4 48→32
teeth changes 6:1→4:1; direction verified."*

| Gate element | Status |
|---|---|
| configure/attach parts | model layer done (03A/03B); **no UI** |
| reject incompatibility | done (03A rules, 03B commit gate) |
| solve motion | legacy solver works; **DOF reporting is unsound** (§4.1) |
| recalculate BOM/mass/inertia | done (03C) |
| save/reopen stable IDs | done (03C) |
| 48→32 teeth: 6:1 → 4:1 | **done**, with teeth ≥ 17 |
| direction verified | done (external/internal mesh convention) |

**G3/G4/G6 remain open** — they belong to 03D.

---

## 6. Known gaps and deviations (not claimed as done)

1. **No UI integration.** Every gate element above is a model-layer capability;
   nothing has been wired to the desktop or web UI.
2. **`src/Assembly/Mates.hpp` not migrated.** Its Jacobian defect is documented and
   worked around, not fixed — the fix needs its own review because other code
   depends on it.
3. **`GetSystemDOF()` is advisory only.** Use `DiagnoseJoints` instead.
4. **Gear rating is not modelled** (ISO 6336 / DIN 3990). No load-capacity claims.
5. **Gears have no bore/hub/keyway interface.** 03D must define it.
6. **Exploded view not implemented.**
7. **Material overrides do not change mass** — no density model.
8. **03B/03C have no Python mirror**; only the 03A catalogue is mirrored.
9. **CI does not run on this branch.** `full-build-release.yml` triggers on `main`
   and `integration/forge-*` only, so all evidence here is local and reproducible
   with the commands in §3.

---

## 7. Process notes

### 7.1 Reset recovery

Four times the sandbox rolled the local pointer back to `369402bb5` with the work
present but untracked. Recovery was always verification-first: fetch, hash-compare
every file against the remote tip, and only then re-align the pointer. Nothing was
re-committed from memory and no content was rewritten, so the remote history is
linear and reviewable.

### 7.2 Test defects found and fixed

- **03A source traceability** used a hardcoded allow-list of the seven original
  source keys, so every newly registered standard failed as "cites a known source".
  Replaced with `LibrarySources().count(part.sourceKey) == 1`.
- **03B `CanCommit()`** borrowed `IsCompatible()`, which accepts *marginal*
  (transition) fits — a press-fit part could commit silently. Split into
  `CanCommit()` / `NeedsAcknowledgement()` / `CanCommitWithAcknowledgement()`.
- **03C ratio convention** was briefly "corrected" in the wrong direction: the
  documentation was changed to match buggy code instead of the code being fixed.
  The fixture caught it; the convention is now anchored to the physics
  (`omega_driven/omega_driver = z_driver/z_driven`).

### 7.3 A build break caught by the Eigen-free guard

`Bom.cpp` uses `Transform3` from `Snap.cpp`, but `Snap.cpp` had been placed in the
Eigen-gated target during 03B, so the Eigen-less configuration failed to link.
`Snap.cpp` is pure vector geometry and has no Eigen dependency; moving it into the
base library fixed the break and the guard now proves the configuration works.

---

## 8. Reports in this set

| Report | Scope |
|---|---|
| `ROADMAP_2026-12-07_PLAN_03_03A.md` | contract, library, compatibility |
| `ROADMAP_2026-12-07_PLAN_03_03A_PUSH.md` | 03A push + post-reset verification |
| `ROADMAP_2026-12-07_PLAN_03_03B.md` | snapping, joints, DOF diagnosis |
| `ROADMAP_2026-12-07_PLAN_03_03C.md` | kinematics, BOM, persistence |
| `ROADMAP_2026-12-07_PLAN_03_GEARS.md` | gear catalogue |
| `ROADMAP_2026-12-07_PLAN_03_BRANCH.md` | this consolidated record |

Contracts: `docs/mechanical/PART_PORT_CONTRACT.md`,
`docs/mechanical/BOM_AND_MASS_CONTRACT.md`.
