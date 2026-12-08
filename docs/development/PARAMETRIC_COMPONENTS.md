# Editable mechanical components

The component library includes a parametric layer alongside the bundled static
STL/GLB models. Parametric parts are generated locally in Three.js from a saved
recipe, so their dimensions can be changed after insertion and after reopening
a project.

## Where to use it

- **Geometry Engine:** open **Editable mechanical parts**, choose a type, apply
  a preset or edit dimensions, then **Add to scene**. The **Edit inserted
  component** selector reopens the specifications for a part already in the
  scene.
- **Body Design → Component Design:** choose **Bolts, nuts, shafts…**. After
  adding a part, its specification editor appears in the floating properties
  panel. Position remains editable independently.
- **Virtual Workshop:** open **Components**, find an item badged **Editable**,
  and add it. Select the placed item in the layout to edit its recipe. Workshop
  sessions persist the recipe and regenerate the mesh when loaded.

## Supported parts

| Category | Types |
| --- | --- |
| Fasteners | Hex bolt, socket-head cap screw, hex socket set screw, hex nut, nylon-insert lock nut, flat washer, flat-head socket screw |
| Power transmission | Stepped shaft, tube spacer, bolted flange, spur gear, deep-groove ball bearing, parallel key, hardened dowel pin |

Fasteners include M3–M16 metric presets. Bearings include 6000/6200/6300
presets, and keys include common DIN 6885 sizes. Presets are starting points:
every numeric dimension remains editable.

## Editable specifications

Depending on the part, the editor exposes:

- nominal diameter, length, pitch, head/nut across-flats and height;
- head diameter, socket size/depth, washer ID/OD/thickness;
- shaft journal/step dimensions, keyway size, spacer bore, flange bolt circle,
  hole count/diameter, gear module/teeth/face width/pressure angle;
- bearing bore/OD/width/ball count and seal selection;
- material grade, finish, reference standard and fit reference;
- visual thread display and optional lock-nut insert/keyway.

Validation prevents impossible combinations such as a washer bore larger than
its OD, a socket deeper than its head, overlapping flange holes, or a shaft
step longer than the shaft. Invalid edits leave the last valid mesh and recipe
in the scene.

## Geometry and persistence

`parametricComponents.ts` is the source of truth for types, presets, parameter
metadata, validation, designations, densities and analytical envelopes.
`parametricGeometry.ts` creates the meshes; sockets and keyways use
`three-bvh-csg`. `parametricScene.ts` handles scene-object creation, replacement
and scale baking.

A `SceneObject` stores its authoritative recipe in `parametric`. Project files
save that compact JSON recipe instead of duplicating the derived mesh. On load,
the mesh is regenerated and its size is recomputed while placement and material
assignment are retained. Converting a part to a static mesh, or applying a
non-parametric deform/CSG operation, deliberately detaches the recipe and saves
the resulting mesh instead.

Workshop `PlacedItem` records use the same recipe shape. Their mass is an
estimate from triangle-mesh volume and the selected material density; workshop
inventory retains per-instance mass rather than using the catalogue placeholder.

## Limitations

- Thread ridges and gear teeth are **visual approximations**, not
  manufacturing-certified ISO/DIN geometry.
- Reference standards, fits, material grades and finishes are descriptive
  metadata. They do not constitute engineering approval or a tolerance study.
- Mesh volume/mass is an estimate, especially where visual submeshes overlap.
- These parts are intended for layout, visualization and design iteration.
  Export manufacturing drawings or use a certified CAD kernel for production.

## Validation

Frontend tests cover every default and preset mesh, finite bounds and volume,
CSG sockets/keyways, dimension-driven regeneration, invalid recipes, UI preset
and editing flows, project round-trips, and workshop placement/editing.
Regenerate backend workshop snapshots after changing the catalogue:

```sh
node --experimental-strip-types 'new ui/scripts/export_workshop_data.mts'
```
