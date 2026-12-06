# Plan 09 — Platform Expansion

**Priority:** P4 · **Status:** Proposed · **Depends on:** stable public contracts for each extension point. Compatibility policy/plugin boundaries begin in Plan 01; implementation waits for stable interfaces, not completion of every discipline.

## Outcome

Optional platform capabilities expand reach without destabilizing the verified engineering core or forcing expensive hardware/cloud requirements.

## Work packages

1. Define user/support boundaries and version/API compatibility policy before choosing features.
2. **Plugin architecture and SDK:** specify capability declaration, typed API, permissions, lifecycle, version negotiation, sandbox, UI contributions, packaging/signing, diagnostics and deprecation before external plugins ship.
3. **Engineering asset standards:** schemas for parts, materials, mechanisms, solvers and training data must carry provenance, units, license and compatibility metadata.
4. **Collaboration:** project permissions, revision/conflict model, audit history, offline reconciliation and privacy/security review before multi-user editing.
5. **Cloud/distributed computing:** optional job submission, resource/cost limits, queue status, cancellation, data residency and reproducible environments; local use remains supported.
6. **AR/VR:** prototype after scene/project data stabilizes; evaluate runtime/hardware support, accessibility, precision and safety. Keep optional.
7. **Marketplace:** signed/provenanced packages, dependency/license manifests, sandboxed import, vulnerability reporting, versioning and removal policy.
8. **Education/research/industrial modes:** derive role-specific workflows from core capabilities; distinguish educational, research-grade and safety-critical methods.
9. **Ecosystem integrations:** use versioned APIs and stable exchange; do not couple persistence to one vendor or asset library.
10. Measure startup, memory, storage, rendering and solver performance on supported low-resource hardware after each expansion.

## Acceptance criteria

- Every expansion is opt-in and can be disabled without breaking local CAD/project workflows.
- Collaboration handles concurrent edits and offline conflict cases without silent data loss.
- Remote jobs are reproducible, observable, cancellable and cost-bounded.
- Asset/plugin imports are verified, permission-scoped and removable.
- Feature has real hardware/user acceptance evidence before public maturity claims.
- SDK documentation states compatibility window and migration/deprecation policy; a reference plugin passes API conformance tests.

## Risks

Scope creep, cloud costs, attack surface, license incompatibility, fragmented UX and unsupported hardware. No platform expansion should precede the relevant core milestone.

## References / evidence

- User-supplied assessment proposes AR/VR, marketplace, cloud, collaboration and distributed simulation as later work; these are strategic ideas, not existing verified requirements.
- OpenXR official project: https://registry.khronos.org/OpenXR/
- OpenUSD references and current license caveat: https://openusd.org/release/ ; https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/dev/LICENSE.txt
- Verify current OpenXR/WebXR runtime, SDK, platform and asset licenses before adoption; see master [license notes](../plan.md#open-source-reference-and-license-notes).
- Start extension-point design in [ARCHITECTURE_CONTRACT.md](../ARCHITECTURE_CONTRACT.md), but do not publish an unstable plugin ABI.
