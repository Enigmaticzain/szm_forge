# Vendored and reference-source inventory

`codes/` contains a large mixture of third-party source snapshots and reference/example trees. At the 2026-12-14 audit it accounted for **182,426 tracked blobs and 4,018,802,241 bytes of uncompressed blob content**. This is not the repository's compressed size and is not a proposed cleanup target.

Each directory below is tracked as ordinary files inside this repository, not as a Git submodule. Names such as `-main`, `-master`, or `-develop` are local folder labels, **not exact upstream revision pins**. Use the source tree's own version metadata, README, license, and notices; do not infer a version or redistribution right from its name. The inventory below records license/notice file names found at the immediate directory root, not a complete legal review of all nested components.

| Directory | Source tree label | Root license/notice files | Observed relationship in this repository |
|---|---|---|---|
| [`Babylon.js-master/`](Babylon.js-master/) | Babylon.js | `license.md`, `NOTICE.md` | Exposed by `external/babylon`; no default application build dependency was established in the audited configuration. |
| [`bevy-main/`](bevy-main/) | Bevy | `LICENSE-APACHE`, `LICENSE-MIT` | Preserved reference source; no default application build dependency was established. |
| [`code 4/`](<code 4/>) | Bullet3 | `LICENSE.txt`, `VERSION` | Optional native Bullet backend lookup in root `CMakeLists.txt`; also exposed through `external_projects/bullet3`. |
| [`code 5/`](<code 5/>) | SOFA | `LICENSE-LGPL.md` | Exposed through `external_projects/sofa`; optional project tree, not proof of a configured runtime. |
| [`code 6/`](<code 6/>) | SimPyLC | `qQuickLicense.txt` | Exposed through `external_projects/simpylc`; local build/install behavior is not validated by this inventory. |
| [`code 7/`](<code 7/>) | FreeCAD | `LICENSE` | Exposed through `external_projects/freecad`; external verification scripts reference files in this tree. |
| [`code 8/`](<code 8/>) | CalculiX examples and related inputs | `LICENSE` | `src/FEA/CalculiXPipeline.cpp` and native tests discover, index, and stage examples; this does not establish that a CalculiX solver binary is installed. |
| [`entt-main/`](entt-main/) | EnTT | `LICENSE` | Root CMake searches this tree as an EnTT include source; exposed by `external/entt`. |
| [`esp-idf-master/`](esp-idf-master/) | ESP-IDF | `LICENSE` | Preserved source snapshot; no default application build dependency was established. |
| [`fastapi-master/`](fastapi-master/) | FastAPI | `LICENSE` | Exposed by `external/fastapi`; Python service dependencies are declared separately in `ai_service/requirements/`. |
| [`flecs-master/`](flecs-master/) | Flecs | `LICENSE` | Exposed by `external/flecs`; no active root-CMake use was established in the audited configuration. |
| [`mayo-develop/`](mayo-develop/) | Mayo | `LICENSE.txt` | Exposed by `external/mayo`; optional/reference tree. |
| [`node-main/`](node-main/) | Node.js | `LICENSE` | Preserved source snapshot; no default application build dependency was established. |
| [`platformio-core-develop/`](platformio-core-develop/) | PlatformIO Core | `LICENSE` | Exposed by `external/platformio`; optional/reference tree. |
| [`plotly.py-main/`](plotly.py-main/) | Plotly.py | `LICENSE.txt` | Exposed by `external/plotly`; optional/reference tree. |
| [`pytorch-main/`](pytorch-main/) | PyTorch | `LICENSE`, `NOTICE`, `version.txt` | Preserved source snapshot; Python service dependencies are not inferred from this directory. |
| [`react-main/`](react-main/) | React | `LICENSE` | Preserved source snapshot; frontend package manifests declare their own npm dependencies. |
| [`tensorflow-master/`](tensorflow-master/) | TensorFlow | `LICENSE` | Exposed by `external/tensorflow`; optional/reference tree. |
| [`three.js-dev/`](three.js-dev/) | Three.js | `LICENSE` | Exposed by `external/three.js` and included by a native WebViewer path; actual optional build/runtime availability must still be checked. |

## Preservation and dependency rules

- Keep every upstream `LICENSE*`, `NOTICE*`, authorship file, and nested notice with its source tree. Do not consolidate third-party files under one assumed project license.
- The `external/` and `external_projects/` links are aliases, not copies. Their targets and current resolution status are indexed in [`external/README.md`](../external/README.md) and [`external_projects/README.md`](../external_projects/README.md).
- A build-option reference or test that reads a source tree is evidence of a relationship, not proof the optional library is enabled or its upstream tests pass here.
- Before updating, relocating, or deleting any subtree, record its exact path and blob/license provenance, trace CMake/import/test/package references, preserve unique changes, and obtain the required owner review. Do not initialize remote submodules or download replacement trees as an inventory side effect.
