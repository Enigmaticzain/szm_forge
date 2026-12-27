# Core engineering readiness · PR 157

**EXECUTABLE PROTOTYPE** on `work` targeting main. Current behavior **AUDITED** against `d460619d3b59452c34334a6e7846a3cb313b80fb`. The isolated adapters have scoped compatibility evidence. They are not registered in production. [Exact replay and review](CONTINUE.md) · [record](return.json) · [progress](PROGRESS.md) · [inventory and ownership](../../engineering/core-architecture/README.md) · [catalog](../../engineering/core-architecture/capabilities.json) · [decisions](../../engineering/core-architecture/decisions.md) · [migration](../../engineering/core-architecture/migration.md).

The React provider, V1 codec, CAD documents, native workshop and solver jobs each retain useful state. A CAD-only V1 file can hold two occurrences while the inspector shows none. Native cold reload can return success after losing both instances. The design keeps existing code, files, fixtures and owner records unchanged and routes edits through a tested V1 command experiment. Important defects remain in the original paths.

## Measured outcomes

| Probe | Result and boundary |
|---|---|
| [Shared component](block.json) | A real DocumentStore box and two independent placements went through the production codec, exact STEP and two package reopens. Synthetic density 7850 kg/m³ gave 0.157 kg per part. Moving one placement by 150 mm preserved volume and mass. Density 8000 changed mass to 0.16 kg. Length 120 mm invalidated a late 20000 mm³ result. Undo, redo, rollback and an approved height of 1.25 cm led to 30000 mm³ per part and 0.48 kg combined. |
| [Mechanism](gearbox.json) | A single external 20-tooth driver at 1200 RPM gave −400 RPM at 60 teeth. Changing to 80 teeth refused the 80 mm mount. At 100 mm pitch distance it gave −300 RPM. The existing two-stage study separately gave +200 → +150 RPM. Ideal pitch kinematics only. |
| [Solver](../../engineering/core-architecture/jobs.md) | The production eight-element beam calculation matched 10 µm tip displacement within 10⁻¹⁵ m absolute. Reordered completion, restart, cancellation, stale mesh and corrupt evidence exercised. Two original HTTP readers accepted altered results. |
| [Native](../../engineering/core-architecture/native.md) | Three original regressions and the cross-language stream round trip passed. Nine additional product expectations failed. Preserve those failures for independent replay. |
| [Scale](../../engineering/core-architecture/performance.md) | Three trials at each of five sizes up to 100,000 metadata occurrences. Median full move 52.10 ms at 1,000 and 8.91 s at 100,000. No claim about rendered assemblies. |
| [Integration rehearsal](CONTINUE.md) | UI-01 and JOB-02 patches applied to fresh copies only. The guarded row persisted 0.150 m with revisions 2/1. Null volume was rejected on publication and read. |

The local gate passed 305 Python tests and 55 subtests, five Node tests, type checks, both demonstrations and two isolated patches. The normal UI suite passed 485 tests against live CAD. The production UI build passed. Details, setup limits and commands are in the return. Existing CI covers its own paths. It does not replace the new manual replay.

## Delivery coverage

The numbers below refer to the requested deliverables, never annual assignment IDs.

| Deliverables | Location and status |
|---|---|
| 1–6 | Inventory, dependency map, debts, defect registers and target owners in the architecture README, domain reports and catalog. Audited, target proposed. |
| 7–13 | project.schema.json, project.py, geometry.py, properties.py, dependencies.py, ui/. Executable subset for boxes, explicit properties, designed endpoints and gear fixtures. General geometry and nonlinear constraint solving pending. |
| 14–19 | Graph, commands, Jobs and existing CAD and Plan 04 contracts. Tested locally for selected geometry, mass, world pose, beam and volume. Multiphysics and remote workers proposed. |
| 20–24 | tools.py, storage.py, extension.py and twin.py. Prototype tests cover approval, atomic sidecar recovery, read-only extension, calibrated identity and lifecycle links. General plugin isolation, incremental storage and physical qualification pending. |
| 25–30 | tests/core_engineering, block and gear evidence and benchmark.json. Tested. Native product failures reported separately. |
| 31–35 | Eighteen decision records, A–G migration, frozen manifest, planning and research requests plus validated companion catalog. Proposed for review. Both other agents must review the new PR head. |
| 36–38 | CONTINUE.md, PROGRESS.md, architecture-progress.json, return.json and this report. Independent replay, release owner decisions and production repair remain open. |
