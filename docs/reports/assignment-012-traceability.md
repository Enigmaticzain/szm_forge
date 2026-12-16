# Assignment 012 — M8 data dictionary and verification

Base: `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. Prerequisite plans: [002](https://github.com/Enigmaticzain/szm_forge/blob/348d560d3f4a54a01407f6afa309eeafca1a8ba9/agent_plans/75-day-plan/assignments/002-build-a-metrology-fixture-other-agents-can-run.md) and 005 in plan commit `348d560d3f4a54a01407f6afa309eeafca1a8ba9`. The 002 fixture and 005 canonical contract were not merged at this base. [PR 19](https://github.com/Enigmaticzain/szm_forge/pull/19), head `94dedc1a7`, was inspected: its `Ports.hpp` distinguishes catalogue, derived, estimated and unavailable, and `Library.cpp` records M8 8/1.25/13/5.3 mm. It is unmerged, uses SI metres and does not supply nut/washer or material density. We adapt its separation of unavailable from nominal to the existing CAD mm catalogue instead of importing its separate library.

## Data dictionary

`GET /cad/standard-parts` includes `m8_trace_records`; building an M8 bolt, nut or washer returns its `computed.trace`. Values are the **existing model inputs**, not a certification to a standard. Each dimension has `nominal`, `unit`, `limits`, `measured`, `derived`, `source`. Null means unknown/not supplied, not zero. Source pins the actual repository table; stated ISO/DIN references are unverified edition references, not redistributable copies of standards. Rights of the original source are unknown; do not treat this data as released for redistribution without review.

| Part | Nominal parameters (mm) | Source |
|---|---|---|
| Fixture plate | length 100, width 60, thickness 6, hole diameter 9 | assignment 002 design input |
| Hex bolt | diameter 8, pitch 1.25, flats 13, height 5.3 | existing table, ISO 4017/DIN 933 reference |
| Hex nut | diameter 8, pitch 1.25, flats 13, height 6.5 | existing typical table, ISO 4032/DIN 934 reference |
| Washer | bore 8.4, outer 16, thickness 1.6 | existing DIN 125A table |

No measured values, tolerances, source editions, grade or temperature ranges are asserted. Bolt property class is the selected modelling parameter, not a certificate. The sample plate isn't a new runnable fixture or 005 occurrence contract. A nominal drilled-plate mathematical reference is `36000 − π × 4.5² × 6 = 35618.2963 mm³`; actual kernel verification is out of scope here.

## Material and mass

The 48-entry register at the base SHA has density but gives only “Machine Creation KB Part 1” as a source: no edition, temperature, value range or redistribution rights are established. The material-library inspector displays these unknowns; the offline mapping preserves missing density as null. CAD document creation records the selected ID and a density snapshot; explicit numeric inputs differing from the register are labelled assumptions. An unrecognised ID with no density remains unknown. Updating an unrelated field keeps the snapshot; updating the material/density records a new current snapshot. This store overwrites previous revisions and is not a revision-history archive. Legacy documents do not acquire a historical snapshot automatically.

Assembly report no longer substitutes 7850 for missing density. It groups separate densities separately and marks mass and COM incomplete when any density is missing. A numeric BOM density is explicitly an assumption; it is not connected to material IDs or document snapshots. This is an API behavior change for callers relying on implicit steel. The separate desktop material/BOM workflows still use their own older material model; the library display is not a part inspector.

## Verification and limitations

`tests/test_traceable_materials.py` uses the independent identity `1000 mm³ = 10⁻⁶ m³`, so densities 1000 and 9000 kg/m³ imply 0.001 and 0.009 kg. It covers missing density, explicit assumption, stale update, unequal density BOM grouping, and invalid density. See PR checks for command results. CAD tests here use the mesh fallback, not OCP/B-Rep. No independent source or licence review, temperature-range validation, released specifications, full UI assignment/persistence workflow, formal 005 integration, or independently run reviewer validation has been completed. The existing register and other material stores remain unchanged; this work does not certify the accuracy of their data.
