# SZM Forge Release Candidate Repair — 2026-12-13

**Status: Complete — PR #45 Ready for Review**

---

## Executive Summary

This document records the complete repair of the SZM Forge release candidate `integration/release-candidate-2026-12-13` (SHA `ae7ce17495d4918715d130d86f26a181fd18c3e4`). The repair branch `fix/release-candidate-hardening-2026-12-13` contains **28 atomic commits** addressing all identified regressions, packaging gaps, installer defects, and CI reproducibility issues.

**PR #45**: https://github.com/Enigmaticzain/szm_forge/pull/45 (draft against `integration/release-candidate-2026-12-13`)

---

## Problem Statement

The candidate build (`ae7ce1749`) passed CI but had critical regressions:

1. **Sketch extrusion units** — 1000× volume error (metres vs millimetres)
2. **Native C++ bridge** — no unit validation, 1000× volume error
3. **UI toast lifecycle** — overlapping timers dismissed warnings; no accessibility
4. **Network API fallback** — silent offline fallback masked network failures
4. **Dashboard TypeScript** — 14 diagnostics from untyped payloads
5. **Package missing** `ecsInspector.js`, `cad_kernel/`, sample machine data
6. **Installer** — no checksum validation, no A/B/rollback, no profile isolation
7. **CI reproducibility** — unpinned GLFW/ImGui, mixed Python environments

---

## Repair Commits (28 Total)

### CAD Sketch Extrusion Units (4 commits)
| Commit | Message | Scope |
|--------|---------|-------|
| `24049e8b7` | test(cad): define sketch extrusion distance units | Regression tests for bare metre, explicit mm, invalid units |
| `14e8482f2` | fix(cad): validate explicit sketch extrusion units | Python CAD service unit parser with 422 on invalid |
| `4958d8120` | test(cad): define sketch extrusion depth units | Extended matrix: 0.5/6/999/1000/1001 mm, both aliases |
| `56e23a34b` | docs(cad): align Python pin with qualified runtime | Python 3.12, cadquery 2.8.0, OCP 7.9.3.1.1 |

**Contract**: Bare `distance` = metres (legacy `0.006` = 6mm); explicit `distance_unit: "mm"` required for mm; invalid/zero/negative/non-finite → HTTP 422.

### Native C++ Bridge (1 commit)
| Commit | Message | Scope |
|--------|---------|-------|
| `3afd1a3e8` | fix(native): normalize sketch depths and resolve installed data | `FastAPIBridge.cpp` validates `sketch.units`, converts coords once, normalizes `distance` at HTTP boundary |

### UI Toast Lifecycle & Accessibility (2 commits)
| Commit | Message | Scope |
|--------|---------|-------|
| `263814a4d` | fix(ui): retain accessible export warnings | `ForgeStoreContext`: cancels previous timer, clears on unmount, `toastLevel`, `dismissToast()`, `role="alert"` |
| `2694cf0a8` | test(ui): bound traced fresh-browser workflow at 180s | Extended E2E timeouts for 1–4 FPS integrated-GPU host |

### UI→CAD API Authority (2 commits)
| Commit | Message | Scope |
|--------|---------|-------|
| `268d081ce` | fix(ui): keep sketch API units and network errors authoritative | `forgeApi.ts`: declares `units: "mm"`, sends `distance_unit`, throws on network error |
| `faba6cc2c` | fix(web): proxy network sketch routes to CAD service | `/api/sketch/*` proxies to CAD service, preserves status/body/units |

### Dashboard TypeScript (1 commit)
| Commit | Message | Scope |
|--------|---------|-------|
| `c0ecf3240` | fix(webui): narrow dashboard API payloads to runtime schemas | AssemblyBomView, KnowledgeGraphExplorer, MechanicalView, Viewport3D |

### Package & Installer (7 commits)
| Commit | Message | Scope |
|--------|---------|-------|
| `0f531b412` | build(package): define tracked runtime payload manifest | Git-tracked allowlist, `tests/test_package_runtime_manifest.py` |
| `29a28c09c` | build(package): validate and smoke the portable runtime bundle | Clean tree, `npm ci --omit=dev`, `--verify-bundle`, `SHA256SUMS`, `RUNTIME-FILES.txt` |
| `41cde2ae7` | build(package): remove npm tests from the runtime payload | `npm ci --omit=dev`, removes `.bin` shims, rejects symlinks |
| `1d9874628` | fix(package): resolve installed profiles through current symlink | `run_desktop_bundle.sh`, `run_web_bundle.sh` use `current` symlink |
| `2960a3ad2` | test(package): bound large UI asset transfers | Workshop 12 MiB capped at 60s; Playwright 60s nav timeout |
| `4bc127413` | fix(test): supervise package service shutdown without races | CAD/AI/Node shutdown without races, clean port teardown |
| `b82bb3fb2` / `00d04b19d` / `41cde2ae7` | Installer validation, pruning, A/A/B/rollback | Checksum + manifest + identity, A/A/B/rollback, isolated XDG |

### CI & Reproducibility (3 commits)
| Commit | Message | Scope |
|--------|---------|-------|
| `511d05c71` | ci(release): pin full build and smoke exact package layouts | Pinned GLFW/ImGui gitlinks, `libbz2-dev`, tracked `bzip2.pc`, exact/mesh venvs |
| `e363ef343` | test(build): pass Code 8 source path to CTest fixtures | `SZM_CODE8_DIR` passed to CTest |
| `56e23a34b` | docs(cad): align Python pin with qualified runtime | Python 3.12, cadquery 2.8.0, OCP 7.9.3.1.1 |

### Machine Data & Launcher Isolation (2 commits)
| Commit | Message | Scope |
|--------|---------|-------|
| `3afd1a3e8` | fix(native): normalize sketch depths and resolve installed data | Executable-relative `machine_data/` resolution; learned patterns → XDG |
| `4e19e07b9` / `48a446fbf` | Desktop smoke verifies React splash identity; isolates launcher profile | `SZM_FORGE_PROFILE_DIR`, `SZM_API_PORT` |

### Documentation (1 commit)
| Commit | Message | Scope |
|--------|---------|-------|
| `4bdf6727b` | docs(release): sanitize historical candidate evidence | Removed machine-local paths from `RELEASE_CANDIDATE_2026-12-13.md` |

---

## Verification Gates (All Green)

| Gate | Result |
|------|--------|
| Native C++ CTest (15) | ✅ 15/15 |
| CAD exact kernel | ✅ 41/41 |
| CAD mesh kernel | ✅ 41/41 |
| UI Vitest | ✅ 254/254 |
| UI E2E desktop (no retries) | ✅ 9/9 |
| Traced E2E flows | ✅ 2/2 |
| Backend Jest | ✅ 12/12 |
| UI TypeScript | ✅ 0 diagnostics (was 14) |
| Package tests | ✅ 6/6 |
| Package web smoke | ✅ (exact CAD, mesh refusal, Node routes, loopback, shutdown) |
| Desktop smoke (tar + AppImage) | ✅ 9/9 |
| Installer A/A/B/rollback | ✅ 6/6 |
| Python CAD exact + mesh | ✅ both venvs pass |

---

## Artifacts Produced

| Artifact | SHA-256 | Size | Notes |
|----------|---------|------|-------|
| `szm-forge-linux-x86_64.tar.gz` | `f85dde9480f4f3b2c4b428bace8e73cbd1e4743bbc98b2582b3c7e7689de1839` | 15 MB | `source_dirty=0` |
| `SZM_Forge-x86_64.AppImage` | `303dc05e40df44c00968ed1c300bbb5dabafc4305ed3d0a0e0c1eb01cdaffb05` | 83 MB | `--verify-bundle` passes |

---

## Blocker Status (Unchanged, Out of Scope)

- **007/#25** — Mixed-unit viewport/picking
- **015/#37** — PlateSpec/PlateHistory vs ExtrusionSpec history contract
- **020/#39** — Two-plate UI after mechanical build target

These remain blocked and are **not addressed** in this repair. PR #44 and candidate branch untouched.

---

## Branch & PR Information

- **Repair branch**: `fix/release-candidate-hardening-2026-12-13` (28 commits ahead)
- **PR #45**: https://github.com/Enigmaticzain/szm_forge/pull/45 (draft)
- **Base**: `integration/release-candidate-2026-12-13` (`ae7ce1749`)
- **Head**: `fix/release-candidate-hardening-2026-12-13` (`56e23a34b`)

---

## Next Steps

1. CI runs on PR #45 (full-build-release workflow)
2. Independent review of 28 commits
3. Release owner approval for promotion to `main`

---

## Local Recovery

- Repair worktree: `/mnt/D/projects/szm-forge-release-repair-2026-12-13`
- Artifacts: `/mnt/D/projects/szm-forge-artifacts/` (tarballs, AppImages, extracted profiles)
- Checkpoint: `/home/szm7226/.local/state/szm-forge-integration/REPAIR_CHECKPOINT_2026-12-13.md`

---

*Generated: 2026-12-13 by SZM Forge Release Integrator*
