# SZM Forge Architecture Contract

**Status:** Proposed contract; decisions must be recorded before consolidation or public APIs ship.

## System boundaries and ownership

| Boundary | Owns | Must not own |
|---|---|---|
| User interface/workspaces | Presentation, interaction, local view state, accessible error/loading/progress | Authoritative engineering values, hidden solver assumptions, duplicate project state |
| Project core | Stable entity IDs, schema/version, typed domain values, units, revision, commands/transactions and derived-data validity | Kernel-specific topology algorithms or solver internals |
| CAD/geometry adapter | Kernel B-rep, feature history, validation and tessellation requests | Independent copy of material/assembly truth |
| Assembly/mechanism layer | Component instances, ports/datums, joints, constraints and solved configuration | Invented physical properties or visual-only motion as solved motion |
| Solver adapters | Input mapping, job execution, solver version, logs, quality/convergence and result extraction | Silent mutation of source geometry/project |
| Persistence | Versioned serialization, atomic save, migration and recovery | Runtime-only caches presented as authored truth |
| AI orchestration | Read project context, cite evidence, propose plans and invoke permissioned commands | Bypassing validation, inventing values or executing unreviewed code |
| External/plugin API | Versioned capability discovery, permissions, typed data, compatibility | Access to unrestricted filesystem, secrets or private internals by default |

## Canonical project model

Every persistent object has a stable ID, schema version, type, units/frame, authored parameters, provenance, validity state and revision. Domain records include:

- Geometry: kernel/format/version, parametric feature references, B-rep entity and derived tessellation cache.
- Materials: property values, units, source/standard, temperature range, uncertainty and measured/calculated/predicted label.
- Assembly: part instance, ports/datums, joint type, transform, constraint status and solver provenance.
- Simulation: immutable input snapshot, boundary conditions, material/geometry revision, solver/version, settings, progress, result, quality/convergence and limitations.
- External assets/data: origin, hash/version, license/terms and missing/unknown properties.

Derived geometry, mass, BOM and simulation values carry dependency revisions; changes invalidate them. A cached result cannot appear current when its source revision differs.

## Commands, events and service APIs

All mutations pass through typed project commands with validation, transaction/error behavior and an auditable result. Read operations use typed queries. Events may notify views/services but are not an implicit authorization path. Use the simplest state architecture that supports transactions, undo/redo, persistence and reproducibility.

Service APIs declare schema/version, units, bounds, synchronous/asynchronous behavior, cancellation, errors, resource needs and security permissions. Required capability absence returns explicit unsupported/unavailable errors.

## Units, time and coordinate frames

Use explicit unit-bearing domain values; conversions occur at typed boundaries and are tested. Each geometry/robot/sensor record declares coordinate frame and handedness. Time-series records include timestamp, clock/source, sample interval, unit and quality. No implicit unit/frame/time conversions at UI boundaries.

## Solver job lifecycle

Submit an immutable input snapshot → validate → capability/resource gate → run isolated job → expose progress/cancel → validate output schema/quality → attach results to matching project revision → mark stale if inputs changed. Record failures and solver logs without leaking secrets. Heavy solvers must not block UI/render threads.

## AI tool contract

AI receives bounded read/query tools first. Mutating tools require typed arguments, permission, preview/dry-run, revision match, validation and confirmation as applicable. Tool results include operation ID and committed project revision. Imported user content is untrusted; it cannot grant permissions or rewrite tool policy.

## Extension/compatibility policy

The platform may expose plugins and its SDK only after APIs have stable versioning, capability discovery, permission scopes, package provenance/signing, compatibility checks, deprecation window and conformance fixtures. Design extension boundaries early; do not ship unstable public ABI prematurely.

## Decision records required

Before major consolidation or dependency adoption, record alternatives, constraints, evidence, license/security/resource implications, migration/rollback and owner. Kernel, persistence, front-end shell, solver orchestration, event model and plugin boundary decisions require explicit records.

## Related documents

See [PRODUCT_VISION.md](PRODUCT_VISION.md), [FEATURE_REGISTRY.md](FEATURE_REGISTRY.md), [VALIDATION_FRAMEWORK.md](VALIDATION_FRAMEWORK.md) and [RESOURCE_BUDGET.md](RESOURCE_BUDGET.md).
