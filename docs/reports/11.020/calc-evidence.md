# 11.020 · calculation evidence — independent mass and density

Report-only replay of 10.021 (input: PR #92, product `6d9b5a7378cd2ad4e9dde07f5a7bd08e0e2fca68`,
report head `539b05b6ab7a3e59204f9452fc6e296f16e80e62`). No product file was edited; every
calculation below runs outside the product tree or reads the product's bundled authority read-only.

Environment: Python **3.11.2** (system `python3`), pint **0.25.3** (BSD) installed into an isolated
`/tmp/venv11020` venv — not added to the product, same convention as the 10.021 reviewer used.

## 1. Independent unit-checked calculation (pint)

Command:

```sh
/tmp/venv11020/bin/python - <<'EOF'
from pint import UnitRegistry
u = UnitRegistry()
edge = 10 * u.mm
rho_al = 2700 * (u.kg / u.m**3)
vol = edge**3
m = (rho_al * vol).to(u.g)
print(f"volume = {vol.to(u.mm**3)} = {vol.to(u.m**3)}")
print(f"mass = {m}")
print(f"mass_kg = {(rho_al * vol).to(u.kg)}")
assert abs(m.magnitude - 2.7) < 1e-9, m
EOF
```

Observed (exit 0):

```
volume = 1000 millimeter ** 3 = 1.0000000000000002e-06 meter ** 3
mass = 2.7000000000000006 gram
mass_kg = 0.0027 kilogram
```

## 2. Plain SI arithmetic (stdlib, independent of pint)

```sh
python3 - <<'EOF'
edge_m = 10 / 1000.0
rho = 2700.0
vol = edge_m ** 3
mass_kg = rho * vol
mass_g = mass_kg * 1000
print(f"V = (0.010 m)^3 = {vol!r} m^3")
print(f"m = 2700 kg/m^3 * V = {mass_kg!r} kg = {mass_g!r} g")
print(f"rounded to 6 significant digits (formatMass convention): {float(f'{mass_g:.6g}')} g")
assert abs(mass_g - 2.7) < 1e-9
try:
    None * vol
except TypeError as e:
    print("no density -> TypeError:", e)
EOF
```

Observed (exit 0):

```
V = (0.010 m)^3 = 1.0000000000000002e-06 m^3
m = 2700 kg/m^3 * V = 0.0027000000000000006 kg = 2.7000000000000006 g
rounded to 6 significant digits (formatMass convention): 2.7 g
no density -> TypeError: unsupported operand type(s) for *: 'NoneType' and 'float'
```

With no density there is **no mass expression at all** — the product mirrors this by returning
`{status:'unknown', reason:'engineering material removed — density unknown'}` instead of a number.

## 3. Density authority read (read-only)

`data/knowledge/materials.json` (bundled authority, read-only in the PR92 worktree):

```json
{ "id": "MAT-AL-6061-T6", "name": "6061-T6 Aluminum",
  "density_kg_m3": 2700, "source": "Machine Creation KB Part 1" }
```

The product reaches this record only through `getMaterialById()` (`new ui/src/offline/materials.ts`)
→ `resolveEngineeringMaterial()` (`surfaceMetadata.ts:265`). `SurfaceAppearance` never imports it.

## 4. Convention cross-check — named input 2.002

```sh
python3 docs/reports/2.002/analytic_oracle.py   # exit 0
```

Relevant output: `10_mm_cube_mass_kg=0.0078` (10 mm cube at 7800 kg/m³) and
`mass_kg=0.2826` (100 × 60 × 6 mm plate at 7850 kg/m³) — the same ρ·V SI convention that
`cubeMass(edgeMm, density)` implements (appearance is not an argument of that function).

## 5. Comparison table (protocol step 3)

| Source | Density (kg/m³) | 10 mm cube mass | Mass status |
|---|---|---|---|
| pint 0.25.3 independent calc | 2700 | 2.7000000000000006 g | known |
| Plain SI arithmetic | 2700 | 2.7000000000000006 g (2.7 g @ 6 s.f.) | known |
| `data/knowledge/materials.json` authority | 2700 | — (input only) | — |
| Product `cubeMass` (TS) replayed in focused test | 2700 | `toBeCloseTo(2.7, 9)` pass | known |
| Browser UI, state A (steel shader on aluminium) | `2700 kg/m³` | **2.7 g** | known |
| Browser UI, state C (provider appearance, no payload) | `2700 kg/m³` | **2.7 g** | known |
| Browser UI, state B (engineering material removed) | `unknown` | **unknown** (`engineering material removed — density unknown`) | unknown |
| 2.002 analytic oracle (convention) | n/a | `0.0078 kg` at 7800 kg/m³ | known |

All known-mass sources agree within float tolerance; the appearance/shader state never changes any
cell of this table (browser states A vs C are byte-identical for density and mass).

## 6. File hashes (evidence integrity)

```
3166d363d4ef2e8e74a6649b2c67a52c67bfe5e2e5d0a528d30587d3ecc536fb  01a-material-library-steel-on-aluminium-full.png
23d9e43f6141091ac56cff18fd42d362136afd94d71bffb81bd8b0ffb34916b8  01b-surface-sample-steel-on-aluminium-2p7g.png
acc9f153d250c7f0a762bba9fea523cc5ca96f1ec17a970c8b0391eafaba8534  02-surface-sample-appearance-only-mass-unknown.png
ad6d9f6b7bfe3cd4df8e6c38321ef50e5c403a45300815e10e439e99f55de83c  03-surface-sample-engineering-only-provider-fallbacks.png
6fdb494e08e88d7b3e51e908411629328ec15b7c7213282ed6e615df6c14fe48  browser-evidence.json
```

Playwright trace (produced by the same run, **not committed** — `.gitignore` `# Archives` policy
`*.zip`; regenerate with `browser-evidence.mjs`):

```
a903f64fc674adead1161956c5c523d019fe39c3d95d8ac890dd8e34d97376c4  trace.zip
```
