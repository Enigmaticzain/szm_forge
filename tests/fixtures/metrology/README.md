# SZM-MET-002-v1 · independent bolted-plate metrology pack

This is a **measurement reference**, not a claim that Forge can yet create or
persist this complete assembly. All four interchange assets are newly authored
synthetic geometry, CC0-1.0 (SZM Forge, 2026-12-11); no upstream CAD model,
manufacturer drawing, texture or private dataset is embedded. The USD square is
also newly authored CC0-1.0. Generated with
`scripts/generate_metrology_fixtures.py` (Python 3.11+, `ezdxf==1.4.3` for DXF
entities, locally authored AP214 analytic B-Rep for STEP). The DXF serializer is
minimal deterministic ASCII R2010 because ezdxf's full writer inserts random
GUIDs/timestamps. `manifest.json` records SHA-256 for the four import assets;
regenerating at the pinned version should reproduce their bytes. The separate
oracle **does not import the generator**.

| Input | Native units | Expected metric world bounds | Additional measurement |
|---|---|---|---|
| `square_10mm.dxf` | `$INSUNITS=4` mm | (0,0)–(10,10) mm | area 100 mm² |
| `square_100mm.dxf` | `$INSUNITS=4` mm | (0,0)–(100,100) mm | area 10,000 mm² |
| `square_1inch.dxf` | `$INSUNITS=1` inch | (0,0)–(25.4,25.4) mm | area 645.16 mm² |
| `cube_10mm.step` | AP214 SI_UNIT(.MILLI.,.METRE.) | (0,0,0)–(10,10,10) mm | one solid, volume 1,000 mm³ |
| `square_100mm.usda` | `metersPerUnit=0.001` | (0,0,0)–(100,100,0) mm | one Mesh |

**Assembly datum:** right-handed XYZ in mm, +Z bolt axis, origin at centre of
lower plate bottom face. The control plate occupies x=−50…50, y=−30…30,
z=0…6. Control volume = 100 × 60 × 6 = **36,000 mm³**. One 9 mm diameter
through hole is centred at (0,0), Z-oriented. Drilled reference volume =
36,000 − π × (9/2)² × 6 = **35,618.29649258884 mm³**. The second identical
plate is placed at (0,0,6), occupying z=6…12. The six *separate occurrences*
are lower/upper drilled plates, one M8×1.25 right-hand nominal M8×25 bolt,
one right-hand M8 nut and two 8.4 ID × 16 OD × 1.6 flat washers. The lower
washer occupies z=−1.6…0, head z=−6.9…−1.6, shank reaches z=25; upper washer
z=12…13.6 and nut z=13.6…20.4. The manifest fixes per-occurrence IDs,
origins, proxy envelopes and world envelope (−50,−30,−6.9)…(50,30,25).
Hardware envelopes are **nominal test proxies**, not a claim of an ISO 4017/
4032/7089 dimensional tolerance or modelled hex/thread geometry; a real
standard-parts library must declare its own source and revise this fixture if
using different hardware. No preload, friction, contact, material or strength
is specified. The 9 mm hole gives 0.5 mm nominal radial shank clearance.

## Run and consume

The full suite includes a CAD service test. Run it once per backend using separate
Python 3.12 environments. Keep the mesh environment free of CadQuery and OCP.
These versions reproduced both nine-test runs on Linux x86_64.

```bash
set -e
npm ci --prefix 'desktop-ui' --ignore-scripts --no-audit --no-fund
for mode in exact mesh; do
    requirements=cad_service/requirements-test.txt
    if [ "$mode" = mesh ]; then requirements=cad_service/requirements-mesh-test.txt; fi
    python3.12 -m venv ".venv-$mode"
    py=".venv-$mode/bin/python"
    "$py" -m pip install -r "$requirements" 'ezdxf==1.4.3' 'usd-core==26.11' 'pytest==9.2.0'
    "$py" scripts/check_metrology.py --usd tests/fixtures/metrology/square_100mm.usda --json "/tmp/metrology-$mode.json"
    "$py" -m pytest tests/test_metrology_oracle.py -q
done
```

STEP verification uses the UI dependency `occt-import-js@0.0.23` through
`scripts/metrology_step_occt.cjs` and requires Node. The standalone checker
can run without the service. USD verification uses OpenUSD with `--usd`.
Missing dependencies or corrupt
files produce nonzero exit status, not a success-shaped skip. Test report JSON
has `ok`, `discrepancies[]` with paths/codes/expected/actual/tolerance, and
`measurements` for observed DXF/STEP/USD values. With `--json` it is also saved.

To measure the **actual UI** exporter against OpenUSD (not a hand-written
USDA):

```bash
(cd 'desktop-ui' && SZM_METROLOGY_USD_OUT=/tmp/ui-metrology.usda npx vitest run src/offline/metrologyFixture.test.ts --pool=forks --maxWorkers=1 --no-file-parallelism)
.venv/bin/python scripts/check_metrology.py --usd /tmp/ui-metrology.usda --usd-unit m --usd-prim /Scene/Square_100mm/Geom
```

The UI places part geometry in metres and normally exports metres. Use
`--usd-unit mm` for the committed reference, `--usd-unit m` for UI output.
To test a different 100 mm stage, use `--usd FILE --usd-prim /path/to/Mesh`.
An incorrectly relabelled 100 mm stage as metres (same points, units changed
to 1) measures **100,000 mm**, fails the unit and bounds checks, and exits 1.
OpenUSD world bounds are calculated from actual mesh points and world
transforms, not the possibly stale `extent` hint.

For plate and assembly implementations, `cad_service_cases.json` contains
ready-to-post `POST /cad/mass-properties` specs for control and drilled plates.
Write the resulting measurements in an external JSON file and pass
`--measurements FILE`. Required shape (use **measured values**, not the
references repeated as observations):

```json
{
  "unit": "mm",
  "parts": {
    "control": {"method": "exact", "bounds_mm": [[-50,-30,0],[50,30,6]], "volume_mm3": 36000},
    "drilled": {"method": "tessellated", "bounds_mm": [[-50,-30,0],[50,30,6]], "volume_mm3": 35618.9094}
  },
  "assembly": {
    "item_count": 6,
    "world_bounds_mm": [[-50,-30,-6.9],[50,30,25]],
    "placements_mm": {"plate_lower": [0,0,0], "plate_upper": [0,0,6], "bolt_M8x25_RH": [0,0,0], "washer_lower": [0,0,-1.6], "washer_upper": [0,0,12], "nut_M8_RH": [0,0,13.6]},
    "items": [
      {"id":"plate_lower", "part":"plate_drilled", "bounds_mm":[[-50,-30,0],[50,30,6]]},
      {"id":"plate_upper", "part":"plate_drilled", "bounds_mm":[[-50,-30,6],[50,30,12]]},
      {"id":"bolt_M8x25_RH", "part":"M8x1.25_hex_bolt", "bounds_mm":[[-6.5,-6.5,-6.9],[6.5,6.5,25]]},
      {"id":"washer_lower", "part":"M8_flat_washer_8.4x16x1.6", "bounds_mm":[[-8,-8,-1.6],[8,8,0]]},
      {"id":"washer_upper", "part":"M8_flat_washer_8.4x16x1.6", "bounds_mm":[[-8,-8,12],[8,8,13.6]]},
      {"id":"nut_M8_RH", "part":"M8x1.25_hex_nut", "bounds_mm":[[-7.5,-6.5,13.6],[7.5,6.5,20.4]]}
    ]
  }
}
```

Replace every example value with values independently measured by the candidate
implementation. `method` is mandatory: `exact` ≤ 1e−6 mm bounds/1e−5 mm³
volume, `ui` ≤ 0.05 mm bounds, `tessellated` ≤ 0.25 mm bounds/3 mm³ volume.
The 64-sided circle of the existing manifold service differs from the analytic
hole by about +0.613 mm³ (measured 35,618.9094); the tessellated tolerance
covers that error, **not** physical certification. DXF/STEP size tolerances are
1e−6 mm / 0.25 mm; the STEP volume tolerance is 1e−4 mm³ for planar faces.
The oracle does not derive measurements from UI pixels, prove a helical thread,
or certify a machine build. The assembly JSON is a contract for future agents:
no candidate six-item assembly in current main has been independently run
through the UI/persistence workflow here.

## Reused tools, licenses, limitations

- [ezdxf](https://github.com/mozman/ezdxf) 1.4.3, MIT; DXF construction/reading.
- [occt-import-js](https://github.com/niclv/occt-import-js) 0.0.23, LGPL-2.1
  (bundled OpenCascade runtime has its own licensing); already in UI lockfile.
  Checks triangulated STEP bounds/volume, **not** topology/part fidelity certified
  by a second exact B-Rep kernel. Deployment must retain upstream notices.
- [OpenUSD](https://github.com/PixarAnimationStudios/OpenUSD) `usd-core` 25.11,
  Apache-2.0; reads actual stage units and transforms, not the Forge exporter.

No new runtime dependencies are added to the application. This is a scoped
fixture/checker package, not a second project store or a claim of complete
assembly acceptance. Review/report date: 2026-12-12 UTC.
