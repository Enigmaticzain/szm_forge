"""Local OpenCascade B-rep import and tessellation for the engine bridge.

Coordinates returned by OCCT are in millimetres. The returned mesh uses flat
per-triangle normals so edges remain sharp and winding is retained.
"""
from pathlib import Path
import math


class KernelUnavailable(Exception):
    """The OpenCascade bindings or their native libraries cannot be loaded."""


def _load_kernel():
    try:
        import cadquery as cq
        from OCP.STEPControl import STEPControl_Reader
        from OCP.IGESControl import IGESControl_Reader
        from OCP.IFSelect import IFSelect_RetDone
    except ImportError as exc:
        raise KernelUnavailable("OpenCascade unavailable: install cadquery and its native system libraries") from exc
    return cq, STEPControl_Reader, IGESControl_Reader, IFSelect_RetDone


def read_shape(file_path: str):
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix not in ('.step', '.stp', '.iges', '.igs'):
        raise ValueError('Expected a STEP or IGES file')
    if not path.is_file():
        raise FileNotFoundError('CAD file not found')
    cq, step_reader, iges_reader, done = _load_kernel()
    reader = (step_reader if suffix in ('.step', '.stp') else iges_reader)()
    if reader.ReadFile(str(path)) != done or reader.TransferRoots() == 0:
        raise ValueError('OpenCascade could not read any shapes from the CAD file')
    shape = reader.OneShape()
    if shape.IsNull():
        raise ValueError('CAD file contains no shape')
    return cq.Shape.cast(shape)


def mesh_shape(shape, tolerance: float):
    vertices, triangles = shape.tessellate(tolerance, 0.1)
    positions, normals, indices = [], [], []
    for tri in triangles:
        points = [vertices[i].toTuple() for i in tri]
        a, b, c = points
        u = [b[i] - a[i] for i in range(3)]
        v = [c[i] - a[i] for i in range(3)]
        n = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
        length = math.sqrt(sum(x*x for x in n))
        if not math.isfinite(length) or length <= 1e-15:
            continue
        n = [x/length for x in n]
        for point in points:
            positions.extend(point)
            normals.extend(n)
            indices.append(len(indices))
    if not indices:
        raise ValueError('The shape has no tessellatable faces')
    return {'vertices': positions, 'normals': normals, 'indices': indices, 'units': 'mm'}


def import_mesh(file_path: str, tolerance: float):
    return mesh_shape(read_shape(file_path), tolerance)


def boolean_mesh(a_path: str, b_path: str, operation: str, tolerance: float):
    a, b = read_shape(a_path), read_shape(b_path)
    result = a.fuse(b) if operation == 'union' else a.cut(b)
    if result.wrapped.IsNull() or not result.isValid():
        raise ValueError('OpenCascade boolean operation produced an invalid shape')
    return mesh_shape(result, tolerance)
