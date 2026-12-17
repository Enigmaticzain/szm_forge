# 6.002 · Reuse & licensing notes

## Sources inspected (pinned)

| Reference | Pinned location | License / terms | Use |
|---|---|---|---|
| FreeCAD `PropertyLinkSub::setValue` | `codes/code 7/src/App/PropertyLinks.cpp` @ `86967f4b900bfefca1635a841a4810d6dd13e23f` (per plan) | FreeCAD is **LGPL-2.1+**; the linked `codes/code 7/LICENSE` applies. | **Semantics only** — an occurrence id references one placed instance of a shared definition, analogous to a subelement reference. No FreeCAD source was copied or linked into the product. |
| Three.js `Object3D.updateWorldMatrix` | `codes/three.js-dev/src/core/Object3D.js` @ `86967f4b…` (per plan) | **MIT** (three.js). Already a declared dependency in `new ui/package.json` (`three@^0.185.1`). | Direct, unmodified library API used to compute the world pose / AABB of each occurrence. |

## What was reused vs. reconstructed

- **Reused (library API):** `THREE.Object3D.updateWorldMatrix` — the exact pinned reference — to transform local corners into world space. This is the canonical Three.js pose computation and carries no additional obligation beyond the existing MIT dependency.
- **Adapted (design semantics):** FreeCAD's `PropertyLinkSub` subelement-reference idea — map a stable `occurrenceId` to one placed instance of a `definitionId`. This is a design pattern, not code; no LGPL code was imported, so no source-offer or copyleft obligation attaches to the product.
- **Reused (existing report contract):** `webui/src/components/CadWorkbench.tsx` already defines `ClashResult`/`BomResult` and calls `/api/cad/assembly-clash` and `/api/cad/assembly-report`. The desktop `OccurrenceReport`/`BomRow`/`ClashReport` mirror that payload shape so the two surfaces stay consistent; no duplicated solver code was written.

## Verification of the Three.js reference

The world-AABB path in `new ui/src/store/ProjectContext.tsx` (`computeWorldAabb`) does exactly:

```ts
const obj = new THREE.Object3D();
obj.position.set(p.x, p.y, p.z);
obj.rotation.set(0, rotY, 0);
obj.updateWorldMatrix(true, false);          // pinned reference behaviour
const corner = new THREE.Vector3(±hx, ±hy, ±hz).applyMatrix4(obj.matrixWorld);
```

This matches the pinned `updateWorldMatrix` semantics (update parents, do not force children) and keeps local and world frames distinct, as required.

## Obligations

- MIT (three.js): satisfied by the existing dependency declaration; no extra action.
- LGPL (FreeCAD): **not triggered** — no FreeCAD code, binary or header was incorporated; only the user-facing selection/reference *concept* was adapted, which is outside the scope of the license.
- Bundled materials: `@kb/materials.json` densities are used read-only; no redistribution of that data occurred beyond the project's existing usage.
