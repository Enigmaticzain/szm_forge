# Agent handoff (LOCAL; review before sharing)

Task: "007"
Branch: "arena/43769201-szm-forge"
HEAD: e1523bf069ac510f6f8e83e016272f9bcf939f8d

Changed paths (metadata only):
    ?? docs/reports/ASSIGNMENT_007_HANDOFF.md

## Objective and acceptance criteria
- Assignment 007: selection, distance, placement and editing agree with
  exported dimensions for mixed imported and manual parts.
- [x] 1. Viewport width ratio 10:1 at two zoom levels and matches the USD export.
- [x] 2. A metre-tagged part moved 50 mm in the inspector stores 0.05; a failed
      mixed-unit operation preserves both sources.

## Completed work and relevant file ownership
- new ui/src/offline/viewportUnits.ts (NEW): the single display-frame boundary
  (metres), unit resolution, geometry baking, picking, edit round-trip,
  mixed-unit boolean gate, projected-width measurement.
- InteractivePartEditor.tsx: renders display geometry, metre-scale camera,
  unit-aware gizmo/deform/CSN/snip/bake, measurement hook.
- ComponentDesignView.tsx: mm inspector for every unit, tagging, legacy banner,
  boolean refusal.
- InteractiveAssemblyEditor.tsx, ViewportThree.tsx, InteractivePhysicsViewport.tsx:
  replaced ad-hoc 0.01 scaling with the shared boundary.
- usdExport.ts, projectPersistence.ts: per-part authored-unit export and
  persisted/validated lengthUnit (untagged stays untagged).
- ModernApp.tsx, SketchEditor.tsx: tag import/creation paths.
- UnifiedGeometryWorkspace.tsx: MEASURED EXTENTS readout.
- Tests: viewportUnits.test.ts (23), ComponentDesignView.units.test.tsx (7),
  projectPersistence.test.ts (+3).
- Demo: scripts/assignment007-browser-demo.mjs; artifacts/assignment-007/.
- Report: docs/reports/ASSIGNMENT_007_MIXED_UNITS.md.

## Decisions and evidence
- Prerequisites 003 (PR #40) and 005 (PR #43) are accepted but NOT merged;
  their semantics were integrated by adaptation (003) and mirrored constants
  (005's LengthUnit/legacy-metre assumption). Main has no commits after the
  planning baseline, so base == planning baseline.
- Verified (browser, evidence.json): manual block readout 100.0 mm vs imported
  STEP cube 10.0 mm -> ratio 10.000; USD extents 0.1 m / 0.01 m -> 10.000;
  projected widths 110.47/11.07 px (9.98:1) and 943.35/88.84 px (10.62:1) at
  two zooms. Inspector: typed 50 mm on an m-tagged part -> stored 0.05
  (delta 0.05 exactly).
- Verified (jsdom): boolean with a legacy operand refuses with a named message
  and leaves the scene byte-identical; known-unit mixed boolean re-authors the
  result into the target unit.
- Assumption recorded: untagged historical rows are interpreted as metres
  (project codec's historical SI meaning) but are never tagged or rewritten.

## Tests run (commands, exit status, evidence references)
- cd "new ui" && npx tsc --noEmit -p tsconfig.json -> exit 0
- cd "new ui" && npm test -> exit 0, 24 files / 173 tests
- cd "new ui" && npx vite build -> exit 0 (pre-existing warnings only)
- node scripts/assignment007-browser-demo.mjs -> exit 0 (dev server :3000);
  artifacts in artifacts/assignment-007/ (evidence.json, 8 screenshots,
  scene.usda, historical project fixture).
- python3 scripts/forge_dev.py doctor -> python/git/node/npm/g++ present;
  cmake/ctest/code-review-graph/ccx/ngspice absent.

## Remaining steps, blockers, and exact next action
- Independent reviewer: rerun the three commands above on
  e1523bf069ac510f6f8e83e016272f9bcf939f8d and compare with evidence.json.
- When 003 lands, reconcile the duplicated unit-tag additions (this branch's
  ModernApp/SketchEditor/persistence lines are the same intent).
- When 005 lands, change viewportUnits to import LengthUnit and
  LEGACY_PERSISTED_UNIT from partContract.ts (no behaviour change).
- Limit: browser demo needs Chromium+Sparticuz AL2023 libs in this sandbox;
  see script header. No commit/push restrictions violated; no force push.

## Cloud jobs / quota state
- None. All work ran locally in the sandbox; no paid compute or uploads.

## Next agent
Recheck HEAD and status, preserve existing changes, inspect affected paths only,
and independently verify.
