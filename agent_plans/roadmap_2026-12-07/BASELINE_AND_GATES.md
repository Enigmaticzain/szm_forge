# Evidence snapshot and dependency gates — updated 2026-12-08

**G0 release baseline promoted.** [PR #16](https://github.com/Enigmaticzain/szm_forge/pull/16) merged on 2026-12-08 at `97e8582ef59e7df5b28eca50b4ed73f0a7828182`. Its Git tree is identical to validated candidate `4e63a8acadf881d2f556aff6be06f7390061c907` (`44003ba37b040391a24510a6a750abf5120ffbd1`). Use current `origin/main` as the default starting point; record the exact fetched SHA. G1+ contracts and individual capabilities are not automatically approved.

| Ref | Exact SHA | Evidence and disposition |
|---|---|---|
| Previous main | 369402bb52d03288d541f0abe6dcf7fc0cbc72bc | Historical Plan00-only baseline |
| Approved unified main | 97e8582ef59e7df5b28eca50b4ed73f0a7828182 | PR16 merged, candidate tree verified identical |
| Unified code | 6dda44467a73a20e77f694b7effb57846d25f8eb | Full [47790496548](https://github.com/Enigmaticzain/szm_forge/actions/runs/47790496548), integration [47790496693](https://github.com/Enigmaticzain/szm_forge/actions/runs/47790496693), stack [47790496841](https://github.com/Enigmaticzain/szm_forge/actions/runs/47790496841), physics [47792379534](https://github.com/Enigmaticzain/szm_forge/actions/runs/47792379534) succeeded |
| Unified docs tip | f21e91cdcd4846c5a18fe7a67ecc9f3314d30ec0 | [PR11](https://github.com/Enigmaticzain/szm_forge/pull/11), full [47794576869](https://github.com/Enigmaticzain/szm_forge/actions/runs/47794576869), integration [47794576938](https://github.com/Enigmaticzain/szm_forge/actions/runs/47794576938) succeeded |
| Hardening | 8e99873d950ef6d43c9265ea677e35c75b4faf65 | [PR12](https://github.com/Enigmaticzain/szm_forge/pull/12), legacy [47795490638](https://github.com/Enigmaticzain/szm_forge/actions/runs/47795490638), integration [47795490647](https://github.com/Enigmaticzain/szm_forge/actions/runs/47795490647), full [47795490520](https://github.com/Enigmaticzain/szm_forge/actions/runs/47795490520) passed; provisional base for independent work |
| AI safety | 4e63a8acadf881d2f556aff6be06f7390061c907 | [PR13](https://github.com/Enigmaticzain/szm_forge/pull/13), stack [47795983651](https://github.com/Enigmaticzain/szm_forge/actions/runs/47795983651), legacy [47795983630](https://github.com/Enigmaticzain/szm_forge/actions/runs/47795983630), integration [47795983661](https://github.com/Enigmaticzain/szm_forge/actions/runs/47795983661) passed; full [47795983840](https://github.com/Enigmaticzain/szm_forge/actions/runs/47795983840) passed; physics [47879519061](https://github.com/Enigmaticzain/szm_forge/actions/runs/47879519061) passed |

Read [integrated report](https://github.com/Enigmaticzain/szm_forge/blob/f21e91cdcd4846c5a18fe7a67ecc9f3314d30ec0/docs/reports/INTEGRATED_BASELINE_REPORT.md) and [integrated feature registry](https://github.com/Enigmaticzain/szm_forge/blob/f21e91cdcd4846c5a18fe7a67ecc9f3314d30ec0/agent_plans/roadmap_2026-12-06/FEATURE_REGISTRY.md). CI conclusions checked remotely; counts and numeric results reported by agents, not newly executed. Unified code: 140 UI, 179 Python passed/18 skipped, 13 desktop CTest, 8 backend, 5 E2E, 21 benchmarks, 118 Plan04 C++ checks and 106 main checks. Overlapping suites, not additive. Subsequent release candidates need all relevant gates at exact SHA or proven identical code. Physics timing test failed once then passed; local Snap/WebKit mitigation reported, not a blanket guarantee.

## Gates

| Gate | Owner | Evidence required | Unlocks |
|---|---|---|---|
| G0 release baseline | 00A | Ancestry/diff review, exact candidate full build, stack, physics, UI/backend/Playwright, native/AppImage smoke/package; no suppressed required failures; publish approved SHA | Dependent integration and release |
| G1 shared contracts | 01A | Reviewed ADR and versioned ID/revision/unit/frame/command/geometry/port/result fixtures | 02B,03B,04B,05B,06B,08B,09B |
| G2 editable geometry | 02B/C | Exact feature/persistence, topology and exchange/mesh mapping tests | 03B,04B,07B,10B |
| G3 assembly | 03B/C | Compatible ports/joints, motion, BOM/revision fixtures | 05C,07B,08B,10B |
| G4 solver capability | 04/05 | Domain-specific benchmark, refinement/conservation, error controls/revision; real binary for claimed external engine | 05C,06B solver tools,07C,08C,10C |
| G5 AI mutation | 06A/B | Consent, typed preview/confirmation, stale guard, audit and unsupported cases | AI writes on separately validated tools |
| G6 product acceptance | 10 | Actual gearbox and second machine create/edit/assemble/solve/save/reopen/export, resource and invalid/stale tests | Feature maturity claims, not certification |

Independent fixtures/research/domain modules/tests may start before G0/G1 if they don't change shared interfaces. Temporary test adapters must not ship as competing architecture. Status labels: implemented_unverified, tested_isolated, integrated_verified_scope, experimental, unavailable, blocked, deprecated. Include scope, SHA, commands, tolerances and limits. Missing optional runtime is explicit skip/unavailable. Never infer whole-plan completion from a single batch; retain original validation framework.
