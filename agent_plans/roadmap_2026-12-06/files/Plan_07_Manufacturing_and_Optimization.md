# Plan 07 — Manufacturing and Optimization

**Priority:** P3 · **Status:** Proposed · **Depends on:** Plans 00–06.

## Outcome

The user can move from a validated design to a traceable manufacturing plan, with CAM output explicitly limited to supported machines and verified toolchains.

## Work packages

1. Audit current DFM checks, G-code generation, drawing/BOM support and CAD-to-manufacturing path. Mark demo output and unsupported machine assumptions.
2. Define manufacturing process and machine profiles: stock, tools, fixtures/workholding, coordinate systems, feeds/speeds, machine travel, controller dialect and safety limits.
3. Prioritize documentation and process planning: drawings, tolerances, material/stock list, setup sheets, revision/provenance and cost assumptions.
4. Develop CAM in constrained increments: 2D profiles, drilling, then verified 2.5D milling; add toolpath preview and collision/stock simulation before post-processing.
5. Implement separate post-processors with golden fixtures and machine-specific simulation/verification. Never send generated G-code to hardware without deliberate operator review.
6. Add additive manufacturing and sheet metal as distinct workflows with material/process constraints and documented unsupported cases.
7. Add cost/weight optimization only using real solver results, explicit objectives and constraints, manufacturability checks and reproducible comparisons.

## Acceptance criteria

- Every manufacturing result is tied to design revision, process, machine profile, tool, stock, units and postprocessor version.
- Toolpath simulation detects declared stock/fixture/collision cases; unsupported setups block export.
- Generated G-code passes parser/golden-file tests and independent simulation for each claimed machine profile.
- Optimization returns a feasible candidate with objective, constraints, solver inputs, comparison baseline and validation status; otherwise reports infeasibility.
- No UI claims a part is production-ready solely because a file was generated.

## Risks

Machine damage and injury from invalid paths, incorrect units or controller assumptions; require fail-closed validation and clear warnings. DFM/cost results are advisory until validated with real process data. Preserve supplier/catalog provenance.

## References / evidence

- Local: `src/CAD/`, `src/Geometry/`, `src/Materials/` and manufacturing-related directories should be mapped during implementation; user assessment reports an early G-code path that remains to be reproduced.
- CadQuery docs: https://cadquery.readthedocs.io/
- FreeCAD docs: https://wiki.freecad.org/
- Open CASCADE overview: https://dev.opencascade.org/doc/overview/html/
- License and exact-version review: master [reference table](../plan.md#open-source-reference-and-license-notes).
