# Plan 09 — Platform Expansion

**Priority:** P4 · **Status:** Proposed · **Depends on:** stable core and Plans 00–08.

## Outcome

Optional platform capabilities expand reach without destabilizing the verified engineering core or forcing expensive hardware/cloud requirements.

## Work packages

1. Define product and support boundaries from real user workflows before selecting features; prioritize one independently testable capability at a time.
2. **Collaboration:** project permissions, revision/conflict model, audit history, offline reconciliation and privacy/security review before multi-user editing.
3. **Cloud/distributed computing:** optional job submission, resource/cost limits, queue status, cancellation, data residency and reproducible solver environment; local use remains supported.
4. **AR/VR:** prototype only after scene/project data is stable; evaluate OpenXR/WebXR hardware support, interaction accessibility, CAD precision and safety. Keep optional.
5. **Marketplace:** signed/provenanced packages, dependency/license manifests, sandboxed import, vulnerability reporting, versioning and removal policy.
6. **Education/research/industrial modes:** derive role-specific workflows from core capabilities rather than forked product logic; document where methods are educational, research-grade or safety-critical.
7. **Ecosystem integrations:** use versioned APIs and stable interchange formats; do not hard-couple project persistence to one vendor or asset library.
8. Measure startup, memory, storage, rendering and solver performance on supported low-resource hardware after each expansion.

## Acceptance criteria

- Every expansion is opt-in and can be disabled without breaking local CAD/project workflows.
- Collaboration handles concurrent edits and offline conflict cases without silent data loss.
- Remote jobs are reproducible, observable, cancellable and cost-bounded.
- Asset/plugin imports are verified, permission-scoped and removable.
- Feature has real hardware/user acceptance evidence before public maturity claims.

## Risks

Scope creep, cloud costs, attack surface, license incompatibility, fragmented UX and unsupported hardware. No platform expansion should precede the relevant core milestone.

## References / evidence

- User-supplied assessment proposes AR/VR, marketplace, cloud, collaboration and distributed simulation as later work; these are strategic ideas, not existing verified requirements.
- OpenXR official project: https://registry.khronos.org/OpenXR/
- OpenUSD references and current license caveat: https://openusd.org/release/ ; https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/dev/LICENSE.txt
- Verify current OpenXR/WebXR runtime, SDK, platform and asset licenses before adoption; see master [license notes](../plan.md#open-source-reference-and-license-notes).
