"""FEA-0003. Compare packed display payloads for original 250 mm cubes.

Python standard library only. No renderer, device, model store or external files.
Both layouts use local triangle indices and a unique uint32 per occurrence.
"""

import json
from struct import Struct

POINT = Struct("<3f")
MATRIX = Struct("<16f")  # column-major homogeneous transform
ID = Struct("<I")
TRIANGLES = Struct("<36H").pack(
    0,
    2,
    3,
    0,
    3,
    1,
    4,
    5,
    7,
    4,
    7,
    6,
    0,
    1,
    5,
    0,
    5,
    4,
    2,
    6,
    7,
    2,
    7,
    3,
    0,
    4,
    6,
    0,
    6,
    2,
    1,
    3,
    7,
    1,
    7,
    5,
)
CORNERS_MM = tuple((x, y, z) for z in (-125, 125) for y in (-125, 125) for x in (-125, 125))
VERTEX_BYTES = POINT.size * len(CORNERS_MM)


def buffers(count):
    """Return baked world geometry and parallel shared-mesh buffers, in metres."""
    baked = bytearray()
    local = b"".join(POINT.pack(*(v / 1000 for v in p)) for p in CORNERS_MM)
    models = bytearray()
    ids = bytearray()
    for slot in range(count):
        row, column = divmod(slot, 64)
        offset = (column * 500, row * 500, 125)
        for p in CORNERS_MM:
            baked.extend(POINT.pack(*((v + d) / 1000 for v, d in zip(p, offset))))
        baked.extend(TRIANGLES)
        dx, dy, dz = (v / 1000 for v in offset)
        models.extend(MATRIX.pack(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, dx, dy, dz, 1))
        ids.extend(ID.pack(10001 + slot))
    return baked, local + TRIANGLES, models, ids


def verify(count, baked, mesh, models, ids):
    stride = VERTEX_BYTES + len(TRIANGLES)
    expected = (count * stride, stride, count * MATRIX.size, count * ID.size)
    if tuple(map(len, (baked, mesh, models, ids))) != expected:
        raise ValueError("payload length")
    for slot in range(count):
        if ID.unpack_from(ids, slot * ID.size)[0] != slot + 10001:
            raise ValueError("occurrence ID")
        base = slot * stride
        if baked[base + VERTEX_BYTES : base + stride] != mesh[VERTEX_BYTES:]:
            raise ValueError("triangle mismatch")
        mat = MATRIX.unpack_from(models, slot * MATRIX.size)
        # An independent grid oracle uses bits of the vertex index to select bounds.
        for corner in range(8):
            pos = corner * POINT.size
            v = (*POINT.unpack_from(mesh, pos), 1)
            world = tuple(sum(mat[4 * j + i] * v[j] for j in range(4)) for i in range(4))
            target = (
                0.5 * (slot % 64) - 0.125 + 0.25 * (corner & 1),
                0.5 * (slot // 64) - 0.125 + 0.25 * ((corner >> 1) & 1),
                0.25 * (corner >> 2),
                1,
            )
            if world != target or POINT.unpack_from(baked, base + pos) != target[:3]:
                raise ValueError("world coordinate")


def measure(count):
    baked, mesh, models, ids = buffers(count)
    verify(count, baked, mesh, models, ids)
    copied = len(baked) + len(ids)
    shared = len(mesh) + len(models) + len(ids)
    return dict(
        occurrences=count,
        corners_checked=count * 8,
        baked_bytes=copied,
        instanced_bytes=shared,
        saved_percent=round(100 * (copied - shared) / copied, 3),
    )


def negative_controls():
    for reason in ("world coordinate", "occurrence ID"):
        baked, mesh, models, ids = buffers(2)
        if reason == "world coordinate":
            # Duplicate the mm-to-m conversion on one model's three axes.
            for index in (0, 5, 10):
                Struct("<f").pack_into(models, 4 * index, 0.001)
        else:
            ids[ID.size :] = ids[: ID.size]
        try:
            verify(2, baked, mesh, models, ids)
        except ValueError as error:
            if str(error) == reason:
                continue
            raise
        raise AssertionError(f"missed failing control for {reason}")


if __name__ == "__main__":
    negative_controls()
    print(json.dumps([measure(n) for n in (1, 2, 4096)], indent=2))
