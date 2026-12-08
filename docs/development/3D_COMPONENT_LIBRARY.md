# 3D component library

The active React app now has a shared, offline bundle of real 3D components. It is available in two places:

- **Creation Modules → Components**: browse by category, inspect a live 3D preview, and add a mesh to the active CAD scene.
- **Execution → VR Workshop → Components**: issue the same meshes into the workshop. Family filters separate structural parts, power transmission, articulated arms, mobile robots and electronics.

Global **Import / Add → Open 3D Component Library** is a shortcut to the Components workspace.

For bolts, screws, nuts, shafts, washers, bearings and other editable standard
parts, see [Editable mechanical components](PARAMETRIC_COMPONENTS.md). Those
parts are generated from saved parameter recipes rather than fixed assets.

## Sources included

| Category | Models | Source | License |
|---|---|---|---|
| Mechanical parts | L-bracket, mounting flange, spur gear, gearbox housing, mounting plate, stepped shaft | `ai_service/geometry_output/*_generated.stl` | Project-generated geometry |
| Robotics | KUKA LBR iiwa 7 R800 | `codes/code 4/data/kuka_iiwa/model.urdf` and referenced STL meshes | BSD-3-Clause |
| Robotics | Clearpath Husky UGV | `codes/code 4/data/husky/husky.urdf` and referenced STL meshes | BSD-3-Clause |
| Electronics | 37 KiCad connectors, IC packages, passives, heatsinks, relays, buzzers, switches and modules | Selected from `codepawl/kicad-3d-glb`; rebuilt from the corresponding upstream KiCad STEP sources | CC-BY-SA-4.0 |
| Reference & characters | Robot Expressive | `codes/three.js-dev/examples/models/gltf/RobotExpressive/RobotExpressive.glb` | CC0-1.0 |

The electronics batch covers USB, RJ45, barrel-jack, pin-header, DVI and HDMI
connectors; DIP/SOIC/TSSOP/LQFP packages; 0603 passives; heatsinks; relays;
buzzers; a slide switch; Google Coral; and Raspberry Pi Pico variants. The
curated source list is `scripts/kicad_dataset_selection.json`. It is the
extension point for reviewing and adding further models from the 1,449-entry
dataset without changing the loader or workshop code.

The dataset is CC-BY-SA-4.0 and credits KiCad librarians/contributors plus
CodePawl's conversion. Direct Hugging Face downloads were unavailable in the
build sandbox, so these GLBs were **rebuilt locally**, not copied from the
dataset: the selected upstream KiCad STEP files are read from the pinned
`fernd4wg/kicad-packages3D` GitHub mirror and triangulated with the app's
OpenCascade WASM dependency. Every entry retains both the upstream source hash
and the dataset provenance. The KiCad license and a dataset notice are shipped
in `new ui/public/models/workshop/licenses/kicad-*`.

`codes/` contains hundreds of other demo meshes. They are **not** bulk-imported: many are large, unrelated to engineering, or do not have model-specific license evidence in this checkout.

The source of truth is `new ui/public/models/workshop/manifest.json`. It records the source Git revision, source and output SHA-256 hashes, units, up-axis, dimensions, license and limitations for every model. Third-party license/attribution files are retained beside the assets in `licenses/`.

## Rebuild

From the repository root:

```bash
python3 scripts/build_workshop_models.py
node --experimental-strip-types "new ui/scripts/export_workshop_data.mts"
```

The Python converter uses only the standard library. URDF visuals are baked
into static GLB meshes with the ROS Z-up to glTF Y-up conversion. KUKA's
vendored URDF references unavailable OBJ visuals, so the script uses the
matching STL collision meshes and records `usedCollisionMesh` in the GLB node
extras. It also merges the checked-in `kicad-manifest.json`, so normal rebuilds
preserve the electronics batch.

To regenerate the KiCad GLBs after editing the selection:

```bash
git clone --filter=blob:none --no-checkout \
  https://github.com/fernd4wg/kicad-packages3D .cache/kicad-packages3D
node --experimental-strip-types "new ui/scripts/build_kicad_models.mts" \
  --source .cache/kicad-packages3D
python3 scripts/build_workshop_models.py
node --experimental-strip-types "new ui/scripts/export_workshop_data.mts"
```

The KiCad converter uses a partial clone and `git show` at the pinned revision,
so it does not check out the multi-gigabyte library. It rejects empty,
non-finite, oversized or unreadable solids and records source/output SHA-256
hashes. KiCad STEP is Z-up millimetres; generated GLBs are Y-up millimetres,
centered in X/Z and grounded at `y=0`. The shared loader declares them as `mm`
and converts them to the CAD scene's metre coordinates on insertion.

## Validation

```bash
npm --prefix "new ui" test -- --run src/components/library/componentLibrary.test.ts src/components/library/ComponentLibraryPanel.test.tsx src/components/GeometryWorkspace.test.tsx src/workshop/virtualWorkshop/catalog.test.ts src/components/VirtualWorkshop.test.tsx
npm --prefix "new ui" run build
```

Tests verify asset hashes, source hashes, GLB headers, license files, real STL/GLB parsing, finite bounds, category filtering, CAD insertion and workshop catalogue linkage.

## Limitations

- Robot assemblies are **visual geometry only**. Joints, collision shapes, inertia, controllers and physical behavior are not imported or validated.
- Model mass is unknown and is shown as such; the workshop does not invent mass or power values for these assets.
- Project-generated STL parts are reference meshes, not manufacturing-certified geometry.
- Robot Expressive is a reference/animation character, not an engineering robot.
- KiCad electronics are real-scale **visual references**, not verified manufacturer CAD. Package dimensions, lead geometry, materials, mass, electrical behavior and thermal performance must be checked against current datasheets before manufacturing.
- The redistributed KiCad electronics collection is CC-BY-SA-4.0. Keep its license and attribution notice with the assets; KiCad's design-use exception does not remove collection redistribution obligations.
- Asset loading is local and offline. A failed model load leaves the workshop's procedural placeholder visible and reports the error.
