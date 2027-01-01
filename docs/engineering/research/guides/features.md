# Three feature comparisons

The [feature register](../registry/features.json) identifies public implementation symbols, interaction sequences, existing Forge code, tests, licenses and limits. Start with a user operation and a measurable invariant. Use original fixtures and output comparisons. No vendor UI assets or code were imported.

## FEA-0001 · Stock in a chosen frame

For the 100 × 60 × 6 mm plate, the 9 mm bore removes π × 4.5² × 6 mm³. The remaining volume is 35,618.296493 mm³. Adding 2 mm on each X and Y face and 1 mm on each Z face gives a 104 × 64 × 8 mm blank and utilization 0.66891332. Both quantities assume exact geometry. Rotate the part 90° and exchange the in-plane extents. Halving one face allowance moves the center as well as changing size. FreeCAD CAM's grouped bounds are a useful comparison. Process feasibility, stock availability, clamping, tolerance and cost each need separate evidence.

## FEA-0002 · A drawing that survives a diameter change

The [existing tests](../../../../tests/test_cad_drawing_9001.py) exercise save and reopen, scale, geometry, text, tolerances and stale references. Writer and readback both use ezdxf. The additional [raw group reader](drawing_check.py) avoids its reader for the actual geometric comparison. Use the research environment and a disposable, separate overlay from the repository root.

```sh
D=$(mktemp -d)
python -m pip install --only-binary=:all: --no-deps --target "$D" ezdxf==1.4.5 networkx==3.6.1 rtree==1.4.1
PYTHONPATH="$D" XDG_CACHE_HOME="$D" python -B -m pytest -q -p no:cacheprovider tests/test_cad_drawing_9001.py
PYTHONPATH="$D" XDG_CACHE_HOME="$D" python -B -m docs.engineering.research.guides.drawing_check
```

Five tests passed. Raw ENTITIES circles at (50, 30) mm had radii 4.5 then 5 mm. Each obsolete export request returned 409. At revision 3 the bore disappeared and the three dimensions became stale. The extra removed volume should be 89.535391 mm³ by calculation. Check a separate solid before using it as measured evidence. This small reader handles only the fixed ASCII fixture and 1:1 sheet.

## FEA-0003 · Selectable repeated instances

Run `python3 -B docs/engineering/research/guides/viewport.py`. Each copy uses 8 float32 position triplets, 36 uint16 indices and an occurrence ID. Shared geometry adds a float32 transform and an ID per occurrence. The shared layout costs 236 bytes versus 172 for one cube. It wins at two. At 4,096 copies it used 278,696 bytes versus 704,512 and reproduced 32,768 transformed corners. The controls detect duplicate IDs and a double scale conversion. GPU buffers, culling, picking latency and head tracking were outside the test. Apply the view-validity controls in the register before any device trial.
