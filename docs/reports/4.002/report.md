# 4.002 handoff · local assistant part-mass answer

**Status: implementation returned for independent review; not release-accepted.**

## Task and tested scope

- Task: 4.002, “Ask the assistant about a real part without changing it.”
- Current branch: `arena/099ca3c3-szm-forge` (active).
- Branch base / initial checkout HEAD: `2bb0fecd9decb22cb71b92cb85730fd5831b569f`.
- The dispatcher reports issued product `86967f4b900bfefca1635a841a4810d6dd13e23f`, but `git cat-file -t 86967f4b900bfefca1635a841a4810d6dd13e23f` failed because that object is unavailable in this checkout. `git fetch origin main` resolved `origin/main` to the branch base above. The code and tests were therefore run against the available branch base, not the unavailable issued product SHA.
- Product changes are confined to the four reserved paths. This handoff is recorded separately here.

## Skill actions and caller/data trace

Applied `szm-feature-reconstruction`: traced the actual entry path and existing data owner, then implemented and tested the smallest local adapter. The graph tool required by `explore-codebase` was not installed, so I followed its recommended repository-grep fallback instead.

Trace observed in source:

`ModernApp` workspace `ai-assistant` → `AIWorkspace` → `AIChatBot` → existing `handleSend` / `createLocalResponse` and GraphRAG request. `ProjectContext` owns `bodyParts`, `customMaterials`, and the debounced persisted project snapshot. `SceneObject` dimensions are represented in the mesh editor in millimetres; material density records are in kg/m³. `ComponentDesignView` holds its selected ID locally and does not expose it as shared selection state, so the chatbot uses an explicit occurrence-ID picker rather than pretending it knows that local selection.

For targeted part mass questions, the new local resolver runs before canned guidance and before the remote GraphRAG request. It is read-only and derives mass from dimensions and an explicit project material density. The custom-density follow-up is transient component state; it is never sent to `setBodyParts` or `addMaterial`. Non-targeted prompts such as “Recommend a weight-saving optimization” continue through the existing local/remote guidance path.

## Reuse and source decision

- Inspected the pinned Pydantic `TypeAdapter.validate_python` at `pydantic/pydantic@42b926def1c5980216035d0144c5f365fbd8791b`, `pydantic/type_adapter.py`, and its linked MIT terms. That API validates Python values against a declared schema and delegates to the validator. It is not a TypeScript/browser adapter and is not bundled or copied here.
- Inspected the pinned Playwright `Page.locator` API at `microsoft/playwright@bc164873ac80976fdef1f27fa9ca05a376ab712b`, `packages/playwright-core/src/client/page.ts`, under Apache-2.0 terms. This feature does not need a browser automation runtime; its UI checks use the existing Vitest and Testing Library stack instead. No Playwright code is bundled or copied.
- No new dependency or upstream implementation code was adopted. The calculation is a small independent adapter over the existing project model. The equation is `mass[g] = volume[mm³] × density[kg/m³] / 1,000,000`; unsupported, bent, and custom-geometry parts are rejected rather than assigned a bounding-box mass.
- The accepted 3.003 `partEvidence` resolver and the 3.002 sample are absent from this checkout. This implementation therefore does **not** claim to reuse or match the accepted 3.003 resolver; integration and inspector parity remain independent-review items.

## Changed paths

1. `new ui/src/components/AIChatBot.tsx` — store-backed picker, targeted offline resolution, one density clarification, inspect route, explicit local evidence, and historical/recalculate behavior.
2. `new ui/src/ai/partAnswer.ts` — typed conservative resolver, explicit-unit follow-up parser, input fingerprints, and targeted intent matching.
3. `new ui/src/ai/partAnswer.test.ts` — analytic calculation, invalid/unsupported controls, fingerprints, density parsing, and intent checks.
4. `new ui/src/components/AIChatBot.part.test.tsx` — actual `ProjectProvider`/`ForgeStoreProvider` flow, mocked fetch (no external network), occurrence disambiguation, missing density, no persistence write, historical/removal behavior, unsupported geometry, navigation, and guard against hijacking weight-optimization prompts.

## Replay evidence

Independent arithmetic control for the provider-backed test fixture:

- Before: 10 × 10 × 10 mm box = 1,000 mm³ = 1×10⁻⁶ m³. With the project catalogue's **AISI 1020 Steel, 7,870 kg/m³**, expected mass is 7,870 × 1×10⁻⁶ kg = 0.00787 kg = **7.87 g**. UI output: **7.87 g**, 1,000 mm³, 7,870 kg/m³.
- After resizing X to 20 mm: 2,000 mm³ = 2×10⁻⁶ m³. Expected mass is 0.01574 kg = **15.74 g**. UI output: **15.74 g**, 2,000 mm³, 7,870 kg/m³.
- The test asserts the evidence revisions change from `part-d924d2de` to `part-74a64d0f`. These are stable non-cryptographic UI fingerprints of the identified part inputs, not cryptographic integrity claims.
- Negative controls: missing density prompts for explicit kg/m³; invalid dimension, unsupported shape, custom geometry, bent box, and removed occurrence do not return a mass. Equal-named occurrences are distinguishable by ID. A user-entered density leaves the saved project snapshot unchanged. Feature requests do not call `fetch`; unrelated optimization prompts still use the existing GraphRAG/fallback route.
- Network behavior was tested with `fetch` replaced by a local stub. No external service was contacted by the targeted part-answer test.

Commands run from `new ui/`:

```text
npm ci --ignore-scripts --no-audit --no-fund                       exit 0
npm test -- --reporter=dot src/ai/partAnswer.test.ts src/components/AIChatBot.part.test.tsx  exit 0 (13 checks)
npm test -- --reporter=dot                                          exit 0 (24 files, 153 tests)
npx tsc --noEmit                                                    exit 0
npm run build                                                       exit 0
```

The full test run printed existing jsdom canvas “getContext” notices and STEP-reader diagnostics; all tests passed. Build succeeded with Vite warnings for unresolved `/grid-pattern.svg` and Node `path`/`crypto` imports externalized by the existing STEP-import package. `git diff --check` passed. The local `repo_guard.py --scope-only` comparison against the branch base returned exit 1 with one finding: `unreviewed new top-level path: 'handoff/4.002/report.md'`. The product-source changes are in the issued scope; this report is placed at the plan-mandated handoff location, but `handoff` is not among the guard's approved new roots and was not present in the base tree. I did not change or bypass the guard. Dependencies installed with `npm ci` are local-only and not part of this handoff.

## Limits and reviewer follow-up

1. Re-run on the actual issued product SHA or a confirmed integrated base containing 3.002 and accepted 3.003; verify both input plans and inspect the incoming implementation before integration.
2. Replay the user workflow from a clean application profile, with network access to external services disabled, using the actual sample solid. Compare its answer and citation with the inspector's live 3.003 mass and input revision. The current analytic fixture proves arithmetic but is not the sample or independent inspector API.
3. Independently review the changed-part/remove/recalculate behavior and verify persisted project bytes remain unchanged across the actual UI flow. The current tests cover provider data and the density no-write path, not an end-to-end CAD interaction.
4. The new resolver intentionally supports only unmodified `box`/`plate` occurrences whose stored dimensions are millimetres. It does not resolve cylinders, STEP/custom meshes, bent/deformed solids, or use imported geometry volume. These return unavailable; do not expand claims until those forms use the accepted resolver.
5. No reviewer other than the author has replayed this handoff. Leave 4.002 pending review; this report is not an acceptance or release decision.
