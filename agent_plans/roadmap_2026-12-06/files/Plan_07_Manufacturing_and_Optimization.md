# Plan 07 — Manufacturing and Optimization

**Priority:** P3 · **Status:** Proposed · **Depends on:** CAD, assembly, material/provenance and validation contracts in Plans 01–04; does not depend on AI.

## Outcome

The user can move from a validated design to a traceable manufacturing plan, with CAM output explicitly limited to supported machines and verified toolchains.

## Work packages

1. Audit current DFM checks, G-code generation, drawing/BOM support and CAD-to-manufacturing path. Mark demo output and unsupported machine assumptions.
2. Build process selection from material, geometry, quantity, tolerances, finish, equipment, lead time and cost; explain trade-offs across CNC, additive, forming and standard parts.
3. Define machine/process profiles: stock, tools, fixtures/workholding, coordinate systems, feeds/speeds, machine travel, controller dialect and safety limits.
4. Add tolerance stack-up and fit analysis linked to drawing dimensions, process capability and assembly interfaces, with explicit limit/statistical assumptions.
5. Add BOM/material utilization and supplier/catalog data with source, region, last-updated date, license and quote/availability uncertainty; never treat scraped values as guaranteed.
6. Prioritize drawings and process planning: tolerances, material/stock list, setup sheets, assembly sequence, revision/provenance and cost assumptions.
7. Develop CAM in increments: 2D profiles, drilling, then verified 2.5D milling; preview and collision/stock simulation precede post-processing.
8. Implement separate post-processors with golden fixtures and machine-specific verification. Never send generated G-code to hardware without operator review.
9. Add additive manufacturing separately: orientation, support, build volume, process/material profile, slicing and measured constraints. Slicers remain optional adapters.
10. Add sheet-metal cutting/forming, bends and flat patterns as a distinct capability tied to CAD history.
11. Add assembly planning/work instructions with tooling, fixture, sequence constraints and part traceability.
12. Add multi-objective optimization using real solver evaluations, hard constraints and manufacturability; AI may suggest candidates but is not required.

## Acceptance criteria

- Every manufacturing result is tied to design revision, process, machine profile, tool, stock, units and postprocessor version.
- Toolpath simulation detects declared stock/fixture/collision cases; unsupported setups block export.
- Generated G-code passes parser/golden-file tests and independent simulation for each claimed machine profile.
- Optimization returns a feasible candidate with objective, constraints, solver inputs, comparison baseline and validation status; otherwise reports infeasibility.
- No UI claims a part is production-ready solely because a file was generated.
- Process selection, tolerance, additive manufacturing, supplier data, assembly planning and optimization have separate fixtures/provenance; missing data remains unknown.

## Risks

Machine damage and injury from invalid paths, incorrect units or controller assumptions; require fail-closed validation and clear warnings. DFM/cost results are advisory until validated with real process data. Preserve supplier/catalog provenance.

## References / evidence

- Local: `src/CAD/`, `src/Geometry/`, `src/Materials/` and manufacturing-related directories should be mapped during implementation; user assessment reports an early G-code path that remains to be reproduced.
- CadQuery docs: https://cadquery.readthedocs.io/
- FreeCAD docs: https://wiki.freecad.org/
- Open CASCADE overview: https://dev.opencascade.org/doc/overview/html/
- License and exact-version review: master [reference table](../plan.md#open-source-reference-and-license-notes).
- Accuracy and acceptance evidence: [VALIDATION_FRAMEWORK.md](../VALIDATION_FRAMEWORK.md).
