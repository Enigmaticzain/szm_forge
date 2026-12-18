# 10.019 · Provider result — Khronos Toy Car (separate from the owned fixture)

18 December 2026 · Viewer engineer · **Payload not committed** — this file is the
result record only, per the brief ("Submit one small owned fixture and a separate
provider result. Do not commit third-party payloads.").

## Source and verification

| Item | Value |
|---|---|
| Provider | KhronosGroup/glTF-Sample-Assets · `Models/ToyCar` |
| Pinned revision | `6927e3f720516e33929f0361d564a2c075f4b3d2` (the REUSE.md pin) |
| README fetched | `GET https://api.github.com/repos/KhronosGroup/glTF-Sample-Assets/contents/Models/ToyCar/README.md?ref=6927e3f…` |
| README Git blob | `d007122166a7768d7da31dd2ff4bd5a1647a2191` — **verified**: `git hash-object` of the decoded bytes equals the REUSE.md ledger pin |
| GLB fetched | `GET …/contents/Models/ToyCar/glTF-Binary/ToyCar.glb?ref=6927e3f…` with `Accept: application/vnd.github.raw` (5,422,412 bytes) |
| GLB sha256 | `01a60862de55cd4b9f3acfab0b0def86451800f9c42467fcd61052c16cb9838c` (header magic `glTF`, version 2, declared length 5,422,412 = actual) |
| Storage | `/tmp/ToyCar_6927e3f.glb` (outside the repository; never staged) |

## Legal section (README, pinned revision)

- © 2020, Public. **Creative Commons Zero v1.0 Universal** — Guido Odendahl for
  the initial car model.
- © 2020, Public. **Creative Commons Zero v1.0 Universal** — Eric Chadwick for
  extensions and scene composition.
- The GLB `asset.copyright` agrees: "Public domain (CC0). Toy car model created
  by Guido Odendahl. Materials edited by Eric Chadwick."
- Decision for this job: study only. The payload is **not** copied into the
  repository; redistribution is therefore not exercised by this return. CC0
  would permit redistribution, but the brief forbids committing third-party
  payloads, so the record above is the deliverable.

## Extension list (README "Extensions Used", line 9 region — the pinned pointer)

```
KHR_texture_transform
KHR_materials_clearcoat
KHR_materials_transmission
KHR_materials_sheen
```

Run through the real `analyzeGltfExtensions` (esbuild bundle of
`new ui/src/components/assets/gltfMetrics.ts`, no edits):

```
used:             [KHR_texture_transform, KHR_materials_clearcoat,
                   KHR_materials_transmission, KHR_materials_sheen]
unsupportedUsed:  []
missingRequired:  []
```

The same four names appear in the GLB's own `extensionsUsed` — README and
payload agree. All four are in `SUPPORTED_GLTF_EXTENSIONS` (they map to
GLTFLoader plugin registrations at three@0.185.1), so this provider asset would
render with **no unsupported-extension badge and no rejection**.

## Gate run on the real payload (the actual provider result)

`gateGltfBytes(<ToyCar.glb bytes>, 256 MiB)` — the production gate, run in Node:

| Check | Result |
|---|---|
| Container | GLB v2 accepted (0.53 ms total) |
| `asset` | `version 2.0`, generator `babylon.js glTF exporter for 3dsmax 2020 v20200721.1` |
| Required extensions | none declared → no rejection |
| Unsupported used | none → no badge |
| External URIs | `[]` — self-contained; no arbitrary fetch would be issued |
| Image payload estimate | 1,750,404 B across 8 embedded images (budget 268,435,456 B) → pass |
| Contents | 3 meshes, 11 nodes |
| Eligibility used | `defaultEligibility()` — visual-only; simulation gate stays off |

## Not claimed here

- **Full render / physical size of the Toy Car was not measured.** The harness
  has no image decoder (jsdom without the `canvas` package), so GLTFLoader
  cannot finish loading its eight textures in this environment. Texture
  decoding and on-screen pixels remain for a real-browser replay.
- No mass, collision or dynamics property exists for this asset in the
  preview — it is a visual asset under CC0, and the preview never invents
  mechanics.
