# Isolated CAD history contract (not integrated)

This is a standalone, kernel-neutral contract/test added while the shared CAD integration baseline is unavailable. It is intentionally outside the application build and does not modify shared CAD, importer, UI, or geometry files.

It verifies only value-model semantics:

- stable feature IDs, parameter values, explicit input dependencies, and face/edge/vertex references owned by a feature;
- parameter edits invalidate the edited feature and every dependent feature through its dependency/reference graph;
- derived mesh stamps are revision-scoped; a rendering surface is never accepted as a finite-element volume mesh;
- feature kinds reserve names for sketch, extrusion, revolve, hole, fillet, chamfer, shell, sweep, loft, and Boolean operations.

It does **not** contain a B-Rep, invoke a geometry kernel, solve a sketch, perform feature recomputation, persist a document, import/export CAD, or integrate with the application. A future kernel adapter must provide authoritative B-Rep results and persistent topology naming; this contract alone cannot guarantee those properties.

Run from the repository root:

```sh
g++ -std=c++20 -Wall -Wextra -Werror -pedantic \
  experimental/cad_contract/test_feature_graph.cpp \
  -o /tmp/szm_cad_contract_test
/tmp/szm_cad_contract_test
```
