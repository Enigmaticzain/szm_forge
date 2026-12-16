# SZM Forge · Release evidence

Use the [single execution plan](../../agent_plans/README.md) for work order. The 75-day target is conditional on integration, review, real data and hardware access. The criteria below describe a supported engineering envelope.

A designer can describe a machine, choose sourced components, inspect geometry down to thread form, assemble and constrain it, ask the AI to propose a design change, run a real engineering experiment, compare alternatives and reopen the same project. Desktop is the primary workspace. AR and VR use the same parts, dimensions, revisions and results. The default design and reference experiments must have a free, locally runnable path.

Use a bolted plate, a two-stage gearbox, a motor-driven fan and duct, and advanced benchmarks for a motorsport suspension corner, a cooling duct and a civil aerospace instrument mount to judge the product. The final reviewer also changes a requirement that the builders did not see. The AI must adapt the actual project or correctly explain the missing information. A narrated demo, catalogue count or language-model score alone cannot close the release.

The 75 days target a usable release with a stated engineering envelope. Expert-equivalent design of an entire Formula 1 car or flight vehicle would require many additional disciplines, experimental data and qualification. Record precisely which loads, models, materials, boundary conditions, accuracy limits and devices passed. Expand from that evidence one engineering decision at a time.

| Capability | What the reviewer must hand back |
| --- | --- |
| Detailed catalogue | A target of at least 1,000 unique buildable choices across eight or more families, with a coverage manifest per family with supported sizes, materials, standards/editions, provenance and missing fields; a stratified dimensional audit of independently measured instances. For bolts, inspect diameter, pitch, lead, starts, hand, included angle, crest/root flats or radii, tolerance class, threaded length, drive/head, body material and derived mass where applicable. |
| Geometry, assemblies and persistence | A clean-install screen recording and saved projects. Compare true lengths, joint endpoints, world bounds and mass/BOM before and after edits, save/reopen and exchange. Files with ambiguous units require a visible decision or warning. |
| Engineering physics | Versioned mesh/deck, solver binary/version, material source/range, BCs, reference result, tolerance chosen before running, measured error and limitations. Check refinement, equilibrium or an appropriate independent invariant. An unsupported solver must fail visibly. |
| Engineering AI | A held-out prompt/fixture set, model/provider and dataset revisions, structured tool traces, valid proposed edits, evidence citations, numerical accuracy, refusal/ambiguity cases, stale-input rejection and undo. Record failure rates by task; any critical wrong action blocks that action class. |
| Scale and access | Desktop works on a documented machine and opens reference projects without a paid account. VR and AR claims require actual supported device measurements for scale, tracking loss, input and return to desktop. Record RAM, response times, storage and compute costs per profile. |
| Advanced engineering | A reproducible suspension or duct case and an aerospace instrument-bracket case with an independent reference, operating limits and a reviewer qualified to assess the comparison. Identify which predictions are analytic, simulated, empirically correlated or still exploratory. |
| Promotion | Immutable release SHA, build and packaged binary hashes, independent rerun, supported-feature matrix, license notices, known issues and rollback to the prior release. Replay every applicable entry in the [live defect register](DEFECTS.md), including the Set 1 findings. Record unresolved items and the affected claims. |

## Evidence provenance

The [owner record](../../agent_plans/record.json) retains 14 prior approvals. Their evidence paths are relative to the [reviewed evidence snapshot](https://github.com/Enigmaticzain/szm_forge/tree/6cc26c449ba58fa3313b8d367e790d21e7272c4b/agent_plans/75-day-plan/evidence). The [reviewed Linux build](https://github.com/Enigmaticzain/szm_forge/actions/runs/49174704825) identifies the software baseline. Device reservations, independent physical measurements and domain review remain separate.

The accepted software, the combined planning record and the current default branch can have different commit IDs. Inspect the product revision stated by the [single plan](../../agent_plans/README.md) before making any new claim.
