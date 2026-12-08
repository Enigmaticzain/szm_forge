# Third-party source inventory

This is the existing vendor source store. The original upstream directory names, license files and commit snapshots are preserved. Prefer the stable no-space aliases under external/ and external_projects/ rather than relying on numbered folders or a machine-local absolute path.

| Vendor source | Stable alias |
|---|---|
| code 4 | external_projects/bullet3 |
| code 5 | external_projects/sofa |
| code 6 | external_projects/simpylc |
| code 7 | external_projects/freecad |
| code 8 | external_projects/calculix_examples |
| entt-main | external/entt |
| three.js-dev | external/three.js |
| fastapi-master | external/fastapi |
| Babylon.js-master | external/babylon |
| flecs-master | external/flecs |
| mayo-develop | external/mayo |
| platformio-core-develop | external/platformio |
| plotly.py-main | external/plotly |
| tensorflow-master | external/tensorflow |

Other vendored repositories are reference or integration candidates, not automatically built dependencies. Verify the active build, upstream license, version and provenance before using or deleting any source. The source store is deliberately not relocated while dependent native and React paths and agent work are active. See [repository map](../docs/development/REPOSITORY_MAP.md). Run `bash scripts/verify_imported_code_layout.sh` from the repository root to validate aliases.
