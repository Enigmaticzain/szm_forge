# Core engineering • working checkpoint

The maintenance baseline is d460619d3b59452c34334a6e7846a3cb313b80fb on assigned branch work. Keep main, planning, research and production sources untouched. Use only experimental/core_engineering, tests/core_engineering, docs/engineering/core-architecture and this report directory.

First replay from the root with .venv-cad and locked UI dependencies installed

    .venv-cad/bin/python -m pytest -q tests/core_engineering/test_geometry.py

The V1 codec preserved the shared plate, placement edit and sibling. CAD fingerprints isolated pose and Plan 04 output for the old 72000 mm³ box remained historical. The original fixture verifier accepted the same numbers tagged m. DocumentStore correctly refuses metre specs. A density edit appeared as shape revision 2 and material revision 1 through definition_from_document. The adapter checks adjacent revisions, converts explicit units and verifies exact STEP readback.

Continue with compound edits, dependency invalidation, durable recovery, solver and native failure controls, both demonstrations, manifests and independent review. Prototype only.
