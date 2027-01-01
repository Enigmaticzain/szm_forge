"""Small local references for four source reviews. No provider imports or product writes."""

from hashlib import sha256
import json
from math import isfinite
import struct

from ... import register as reg
from .run import refuse
from ..environment import snapshot


def frames():
    import numpy as np
    from cad_service.bounds import placement_matrix, transform_points

    def rigid(tf):
        if (
            tf.shape != (4, 4)
            or not np.isfinite(tf).all()
            or not np.array_equal(tf[3], [0, 0, 0, 1])
        ):
            raise ValueError("invalid homogeneous placement")
        rotation = tf[:3, :3]
        if (
            np.linalg.norm(rotation.T @ rotation - np.eye(3)) > 1e-12
            or abs(np.linalg.det(rotation) - 1) > 1e-12
        ):
            raise ValueError("invalid rigid frame")
        return tf

    parent, child = rigid(placement_matrix(rz=90)), rigid(placement_matrix(x=10))
    for scale in (0, -1, 2):
        bad = parent.copy()
        bad[:, 0] *= scale
        refuse(rigid, bad)
    points = np.array([[0, 0, 0], [2, 3, 4]])
    world = transform_points(points, parent @ child)
    local = transform_points(world, np.linalg.inv(parent @ child))
    wrong = transform_points(points, child @ parent)
    reference = np.array([[0, 10, 0], [-3, 12, 4]])

    def error(a, b):
        return float(np.linalg.norm(a - b, axis=1).max())

    forward, inverse = error(world, reference), error(local, points)
    if not (forward <= 0.001 and inverse <= 0.001 and error(wrong, reference) > 14):
        raise AssertionError("W01-05 placement order")
    return dict(
        forward_mm=forward, inverse_mm=inverse, reversed_mm=error(wrong, reference)
    )


def resolve(rows, key):
    """One parent per variant. Only explicit finite dimensions enter a snapshot."""
    lineage = []
    seen = set()
    while key is not None:
        if key in seen or key not in rows:
            raise ValueError("cycle or absent parent")
        seen.add(key)
        key, patch = rows[key]
        if not patch.keys() <= {"width", "thickness"} or any(
            type(n) not in (float, int) or not isfinite(n) or n <= 0
            for n in patch.values()
        ):
            raise ValueError("unsupported override")
        lineage.append(patch)
    result = {}
    for patch in reversed(lineage):
        result.update(patch)
    if set(result) != {"width", "thickness"}:
        raise ValueError("incomplete plate")
    return result


def variants():
    parent = {"width": 80, "thickness": 6}
    first = {
        "master": (None, parent),
        "A": ("master", {}),
        "B": ("master", {"thickness": 8}),
    }
    second = {**first, "master": (None, dict(parent, width=90))}
    refuse(resolve, dict(first, master=("B", parent)), "B")
    a, b = (resolve(second, k) for k in ("A", "B"))
    if (
        a != dict(width=90, thickness=6)
        or b != dict(width=90, thickness=8)
        or resolve(first, "B") != dict(width=80, thickness=8)
    ):
        raise AssertionError("W01-06 inherited dimensions")
    return dict(A_mm=a, B_mm=b)


def revise(packet, width):
    """Local framing only. Retain a complete optional opaque record without decoding it."""
    if len(packet) < 4 or type(width) is not int or not 0 < width < 65536:
        raise ValueError("invalid width or truncated header")
    old, required, size = struct.unpack(">HBB", packet[:4])
    if old <= 0 or required or len(packet) != 4 + size:
        raise ValueError("required unknown or invalid block")
    return struct.pack(">H", width) + packet[2:], "unknown vendor record"


def vendor():
    payload = bytes.fromhex("c7044200ff8041")
    packet = struct.pack(">HBB", 80, 0, len(payload)) + payload
    updated, warning = revise(packet, 90)
    refuse(revise, packet[:2] + b"\x01" + packet[3:], 90)
    refuse(revise, packet[:-1], 90)
    if updated[:2] != b"\x00Z" or packet[2:] != updated[2:] or not warning:
        raise AssertionError("W01-14 opaque record")
    return dict(retained_bytes=len(payload), warning=warning)


def verify(manifest, revision, resources, consumers):
    owner, expected = manifest
    if (
        revision != owner
        or expected.keys() != resources.keys()
        or expected.keys() != consumers.keys()
    ):
        raise ValueError("resource set or revision mismatch")
    bad = [k for k, v in resources.items() if sha256(v).digest() != expected[k]]
    return sorted({item for key in bad for item in consumers[key]})


def resources():
    raw = {"datum": b"Z0", "profile": b"D8", "finish": b"t12"}
    manifest = ("plate@7", {k: sha256(v).digest() for k, v in raw.items()})
    uses = {"datum": ["plate", "hole"], "profile": ["hole", "tap"], "finish": ["coat"]}
    refuse(verify, manifest, "plate@8", raw, uses)
    if verify(manifest, "plate@7", raw, uses):
        raise AssertionError("unexpected quarantine")
    changed = verify(manifest, "plate@7", dict(raw, profile=b"D9"), uses)
    if changed != ["hole", "tap"]:
        raise AssertionError("W01-15 wrong dependency quarantine")
    return dict(owner=manifest[0], resolved=len(raw), withheld=changed)


def compare():
    reg.check(snapshot() == reg.read("trials/environment.json"), "runtime")
    for name, expected in {
        "cad_service/bounds.py": "b446e506efaf3964cf235416311dce82e854271355c23732bbc92e260c1f1be6",
        "cad_service/__init__.py": "1402d274c94aad92c728038de99a1c1c224c88891c1818af88a5e35d1b757787",
    }.items():
        reg.check(reg.fingerprint(reg.ROOT / name) == expected, name)
    return {
        "W01-05": frames(),
        "W01-06": variants(),
        "W01-14": vendor(),
        "W01-15": resources(),
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2, allow_nan=False))
