#!/usr/bin/env python3
"""Author small, rights-clear CAD metrology inputs. NOT the measurement oracle.

Requires ezdxf==1.4.3. Regeneration is intentional; the checker never imports
this module. All coordinates are authored here, not copied from a third-party
model. Run from any directory: python scripts/generate_metrology_fixtures.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import ezdxf

ROOT = Path(__file__).resolve().parents[1] / "tests/fixtures/metrology"


def square(name: str, side: float, unit_code: int) -> None:
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = unit_code  # 4 = millimetres; 1 = inches
    entity = doc.modelspace().add_lwpolyline(
        [(0, 0), (side, 0), (side, side), (0, side)], close=True
    )
    # Serialize a minimal ASCII R2010 DXF from the ezdxf entity. saveas() adds
    # random GUIDs, wall-clock timestamps and unordered class definitions.
    # This form is valid DXF but remains byte-for-byte reproducible.
    pairs = [(0, 'SECTION'), (2, 'HEADER'), (9, '$ACADVER'), (1, 'AC1024'),
             (9, '$INSUNITS'), (70, str(doc.header['$INSUNITS'])), (0, 'ENDSEC'),
             (0, 'SECTION'), (2, 'ENTITIES'), (0, 'LWPOLYLINE'),
             (100, 'AcDbEntity'), (100, 'AcDbPolyline'),
             (90, str(len(entity))), (70, '1' if entity.closed else '0')]
    for x, y in entity.get_points('xy'):
        pairs.extend([(10, format(x, '.15g')), (20, format(y, '.15g'))])
    pairs.extend([(0, 'ENDSEC'), (0, 'EOF')])
    (ROOT / name).write_text(''.join(f'{code}\n{value}\n' for code, value in pairs), encoding='ascii')


def cube_step() -> str:
    """ISO 10303-21 AP214 analytic planar B-Rep with a shared 12-edge shell."""
    entities: list[str] = []

    def add(value: str) -> int:
        entities.append(value)
        return len(entities)

    app = add("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
    add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#{app})")
    product_context = add(f"PRODUCT_CONTEXT('',#{app},'mechanical')")
    product = add(f"PRODUCT('Cube_10mm','Cube_10mm','',(#{product_context}))")
    formation = add(f"PRODUCT_DEFINITION_FORMATION('','',#{product})")
    definition_context = add(f"PRODUCT_DEFINITION_CONTEXT('part definition',#{app},'design')")
    definition = add(f"PRODUCT_DEFINITION('design','',#{formation},#{definition_context})")
    product_shape = add(f"PRODUCT_DEFINITION_SHAPE('','',#{definition})")
    length = add("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) )")
    angle = add("( NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.) )")
    solid_angle = add("( NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT() )")
    context = add("( GEOMETRIC_REPRESENTATION_CONTEXT(3) GLOBAL_UNIT_ASSIGNED_CONTEXT((#%d,#%d,#%d)) REPRESENTATION_CONTEXT('','') )" % (length, angle, solid_angle))
    origin = add("CARTESIAN_POINT('',(0.,0.,0.))")
    z = add("DIRECTION('',(0.,0.,1.))")
    x = add("DIRECTION('',(1.,0.,0.))")
    placement = add(f"AXIS2_PLACEMENT_3D('',#{origin},#{z},#{x})")
    coords = [(0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0),
              (0, 0, 10), (10, 0, 10), (10, 10, 10), (0, 10, 10)]
    vertices = [add("CARTESIAN_POINT('',(%d.,%d.,%d.))" % p) for p in coords]
    topology = [add(f"VERTEX_POINT('',#{p})") for p in vertices]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    edges: dict[tuple[int, int], int] = {}
    face_ids = []
    for corners in faces:
        oriented = []
        for a, b in zip(corners, corners[1:] + corners[:1]):
            pair = (min(a, b), max(a, b))
            if pair not in edges:
                p, q = pair
                delta = [int((coords[q][i] - coords[p][i]) / 10) for i in range(3)]
                direction = add("DIRECTION('',(%d.,%d.,%d.))" % tuple(delta))
                vector = add(f"VECTOR('',#{direction},1.)")
                line = add(f"LINE('',#{vertices[p]},#{vector})")
                edges[pair] = add(f"EDGE_CURVE('',#{topology[p]},#{topology[q]},#{line},.T.)")
            oriented.append(add(f"ORIENTED_EDGE('',*,*,#{edges[pair]},{'.T.' if a < b else '.F.'})"))
        loop = add("EDGE_LOOP('',(%s))" % ",".join(f"#{e}" for e in oriented))
        bound = add(f"FACE_OUTER_BOUND('',#{loop},.T.)")
        a, b, c = (coords[i] for i in corners[:3])
        u = [b[i] - a[i] for i in range(3)]
        v = [c[i] - b[i] for i in range(3)]
        cross = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
        normal = add("DIRECTION('',(%d.,%d.,%d.))" % tuple(int(t / 100) for t in cross))
        ref = add("DIRECTION('',(%d.,%d.,%d.))" % tuple(int(t / 10) for t in u))
        axis = add(f"AXIS2_PLACEMENT_3D('',#{vertices[corners[0]]},#{normal},#{ref})")
        plane = add(f"PLANE('',#{axis})")
        face_ids.append(add(f"ADVANCED_FACE('',(#{bound}),#{plane},.T.)"))
    shell = add("CLOSED_SHELL('',(%s))" % ",".join(f"#{i}" for i in face_ids))
    brep = add(f"MANIFOLD_SOLID_BREP('',#{shell})")
    representation = add(f"ADVANCED_BREP_SHAPE_REPRESENTATION('',(#{placement},#{brep}),#{context})")
    add(f"SHAPE_DEFINITION_REPRESENTATION(#{product_shape},#{representation})")
    add(f"PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,(#{product}))")
    data = "\n".join(f"#{i} = {e};" for i, e in enumerate(entities, 1))
    return ("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('SZM Forge synthetic cube'),'2;1');\n"
            "FILE_NAME('cube_10mm.step','2026-12-11T00:00:00',('SZM Forge'),(''),"
            "'SZM Forge fixture generator','SZM Forge','');\n"
            "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));\n"
            f"ENDSEC;\nDATA;\n{data}\nENDSEC;\nEND-ISO-10303-21;\n")


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    square("square_10mm.dxf", 10, 4)
    square("square_100mm.dxf", 100, 4)
    square("square_1inch.dxf", 1, 1)
    (ROOT / "cube_10mm.step").write_text(cube_step(), encoding="ascii")
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(ROOT.iterdir()) if p.suffix in (".dxf", ".step")}
    print(json.dumps(hashes, indent=2))


if __name__ == "__main__":
    main()
