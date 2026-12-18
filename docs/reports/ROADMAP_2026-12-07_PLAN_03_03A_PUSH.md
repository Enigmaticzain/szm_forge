# Push Report — Plan 03A mechanical component library & attachment contracts

**Date:** 2026-12-07
**Branch:** `arena/b8bfc406-szm-forge` (Arena session branch)
**Base:** `369402bb52d03288d541f0abe6dcf7fc0cbc72bc` (`main`, Plan 00 stabilized baseline)
**Commit:** `23598dd8c20c7cda95b743495ed33a1876ff0bef`
**Subject:** `feat(mechanical): Plan 03A part/port contract and standards component library`

---

## 1. Push status

| Check | Result |
|---|---|
| Branch on GitHub | `refs/heads/arena/b8bfc406-szm-forge` |
| Remote commit | `23598dd8c20c7cda95b743495ed33a1876ff0bef` |
| Local `HEAD` | `23598dd8c20c7cda95b743495ed33a1876ff0bef` |
| Ahead / behind `origin` | **0 / 0** — exactly in sync |
| Working tree | clean; `git diff HEAD` empty |
| Commit parent | `369402bb5` (single commit on top of the pinned base) |

### Recovery note (transparency)

During the session the sandbox reset rolled the local branch pointer back to
`369402bb5` while the commit was already on GitHub and the changed files were
left untracked in the working tree. Before realigning, every one of the 18
changed paths was compared by Git object hash against the pushed commit — all
byte-identical — and the local ref was then moved to the pushed commit with
`git reset --soft` followed by an index refresh, so **no content was rewritten
and no force-push was used.**

## 2. Commit contents (18 paths)

| Area | Path | Change |
|---|---|---|
| C++ contract | `src/Mechanical/Ports.hpp` / `.cpp` | +736 |
| C++ contract | `src/Mechanical/Compatibility.hpp` / `.cpp` | +581 |
| C++ library | `src/Mechanical/Library.hpp` / `.cpp` | +575 |
| C++ JSON | `src/Mechanical/Json.hpp` / `.cpp` | +232 |
| Build | `src/Mechanical/CMakeLists.txt` | +20 |
| C++ fixture | `tests/test_mechanical_library.cpp` | +551 |
| Python mirror | `ai_service/mechanical_library.py` | +777 |
| Python API | `ai_service/mechanical_library_endpoints.py` | +90 |
| Python tests | `ai_service/tests/test_mechanical_library.py` | +391 |
| Wiring | `CMakeLists.txt` | +8 (2 subdirectory adds, 1 CTest target) |
| Wiring | `ai_service/main.py` | +7 (guarded router mount) |
| Docs | `docs/mechanical/PART_PORT_CONTRACT.md` | +159 |
| Docs | `docs/reports/ROADMAP_2026-12-07_PLAN_03_03A.md` | +142 |
| Housekeeping | `.gitignore` | +1 (`.venv-tools/`) |

Total: **4,254 insertions, 0 deletions** — purely additive; no existing file was
restructured, no dependency replaced, no foreign branch merged.

## 3. Verification re-run after the reset (fresh, this session)

Environment: g++ 12.2.0 (C++20), Python 3.11.2, FastAPI 0.165.2, pytest 9.2.0.
The repository's whole-tree `cmake` configure needs X11, which this container
lacks (pre-existing); the module was therefore compiled with the same sources
and flags the CMake target uses (`-Wall -Wextra -Wpedantic`).

### 3.1 C++ contract suite

```
g++ -std=c++20 -Wall -Wextra -Wpedantic -O2 -Isrc \
    -Ibuild2/_deps/nlohmann_json-src/include \
    src/Mechanical/{Ports,Compatibility,Library,Json}.cpp \
    tests/test_mechanical_library.cpp -o test_mechanical_library
```

| Metric | Result |
|---|---|
| Compile exit code | **0** |
| Compiler warnings | **0** |
| `./test_mechanical_library` exit | **0** |
| Checks | **381 checks, 0 failures** (11 groups) |

Group coverage: ISO 15 boundary dimensions · ISO 4017/4762/273 fasteners ·
DIN 6885 keys · ISO 606 chains · ISO 286 fits · shaft/bore compatibility ·
gear mesh rules · key/keyway + chain/sprocket · bolt-pattern/thread ·
derived geometry · library integrity & traceability.

### 3.2 Python mirror, API and parity

| Command | Result |
|---|---|
| `pytest tests/test_mechanical_library.py` with `SZM_MECHANICAL_CPP_BIN` set | **33 passed** |
| `pytest tests/test_mechanical_library.py` without the binary | **32 passed, 1 skipped** (skip states the exact env var needed) |
| `pytest tests/ --ignore=tests/test_mechanical_library.py` (existing suite) | **70 passed, 5 skipped** — identical to the recorded baseline |

The parity test is not vacuous: mutating one bearing width in the Python mirror
made both the catalogue fixture and the parity test fail, and both passed again
after revert.

### 3.3 Live API check (real `ai_service.main:app`)

```
GET  /api/mechanical-library/catalogue        -> 200  schema 1.0.0, SI,
                                                       92 parts, 7 sources,
                                                       categories bearing/chain/fastener/key
GET  /api/mechanical-library/parts/BRG-6202   -> 200  bore_d_m = 0.015
POST /api/mechanical-library/compatibility    -> 200  M8 in 9 mm hole  -> compatible
     (BRG-6202 bore vs BRG-6202 outer)        -> 200  incompatible, E_FIT_INTERFERENCE
GET  /api/mechanical-library/parts/BRG-9999   -> 404
```

OpenAPI schema confirms **4 registered routes** under `/api/mechanical-library`.

## 4. What the batch guarantees — and what it does not

**Guaranteed (tested):**
- SI-only part/port contract with declared tolerances and provenance.
- ISO 286 fit classification; undeclared limits answer `undetermined`, a
  nominal oversize answers `incompatible / E_FIT_INTERFERENCE`.
- Traceable library: 92 records, 7 cited sources; an uncited part fails validation.
- Bearing/fastener masses stay `null` rather than fabricated; every record lists
  what is not modelled.
- C++ and Python agree record-for-record.

**Not claimed:**
- No snapping, preview, undo, joints or overconstraint diagnosis (batch 03B).
- No kinematics, power transmission, BOM rollup (batch 03C).
- No gear/spring/belt catalogue entries — deliberately withheld until a reviewed
  gear calculator and licensed vendor tables exist.
- No UI consumption of the catalogue yet.
- No gearbox acceptance (03D / Plan 10).

## 5. Files to read next

- [`docs/mechanical/PART_PORT_CONTRACT.md`](../mechanical/PART_PORT_CONTRACT.md) — the contract itself.
- [`docs/reports/ROADMAP_2026-12-07_PLAN_03_03A.md`](ROADMAP_2026-12-07_PLAN_03_03A.md) — batch report, base deviation, audit of prior attachment work.
- `src/Mechanical/Compatibility.cpp` — the rules and their issue codes.
