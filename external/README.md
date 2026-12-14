# External source aliases and submodules

`external/` contains two different things: tracked source/submodule paths used by the native build and symlink aliases into [`../codes/`](../codes/README.md). Aliases do not copy or pin an upstream commit; the source and license/notice files remain in `codes/`.

## Local aliases

These relative targets are expected in a clean checkout. The audit repaired three dangling aliases that previously contained machine-specific paths or nonexistent target names.

| Alias | Relative target | Notes |
|---|---|---|
| `external/babylon` | `../codes/Babylon.js-master` | Source/reference alias. |
| `external/entt` | `../codes/entt-main` | Root CMake searches EnTT include files in the `codes/` tree. |
| `external/fastapi` | `../codes/fastapi-master` | Source/reference alias; Python packages are declared separately. |
| `external/flecs` | `../codes/flecs-master` | The former `flecs-main` target was absent; the tracked tree is `flecs-master`. No default CMake use was found. |
| `external/mayo` | `../codes/mayo-develop` | Source/reference alias. |
| `external/platformio` | `../codes/platformio-core-develop` | Source/reference alias. |
| `external/plotly` | `../codes/plotly.py-main` | Source/reference alias. |
| `external/tensorflow` | `../codes/tensorflow-master` | Source/reference alias. |
| `external/three.js` | `../codes/three.js-dev` | Referenced by native WebViewer/CMake configuration; this does not prove optional Three.js build assets are present. |

Each target is an in-repository directory. Verify its own README and license files before using, modifying, or redistributing its source.

## Native sources and pinned gitlinks

- `external/glad/` is tracked GLAD loader source.
- `external/glfw` and `external/imgui` are Git submodule entries declared in [`.gitmodules`](../.gitmodules). Their recorded gitlink commits are `7482de6071d21db77a7236155da44c172a7f6c9e` and `a31071573b34d7b7e2e9e23857070e1f881b4ade` respectively. They were uninitialized in the audited checkout; their contents are not included in the ordinary files under `codes/`.
- Do not initialize or bump submodules implicitly. Confirm the approved revision, upstream license, platform requirements, and build effect before changing pins.

## Validation

Run `bash scripts/verify_imported_code_layout.sh` from the repository root to check required native source paths, the archived `retired-typescript-bundle.txt` manifest (formerly root `code 3`), and all recorded external aliases. That check validates path layout only; it does not compile or certify any third-party package.
