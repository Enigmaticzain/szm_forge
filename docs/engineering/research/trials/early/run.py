"""Detached revision, resource and dimensional controls for weeks 1 and 2."""

from collections import Counter, OrderedDict
from decimal import Decimal
from math import isclose, isfinite, pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import json


def require(condition, reason):
    if not condition:
        raise AssertionError(reason)


def refuse(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError(f"{fn.__name__} accepted invalid input")


def check_parent(child, parent, records):
    """In this fixture project keys are distinct from immutable (key, revision) pairs."""
    seen = {child}
    while parent is not None:
        if parent[0] in seen or parent not in records:
            raise ValueError("cycle or missing revision")
        seen.add(parent[0])
        parent = records[parent]


def fork():
    from cad_service.documents import DocumentStore

    with TemporaryDirectory() as root:
        store = DocumentStore(root)
        doc = store.create("plate", dict(kind="box", length=100, width=80, height=6))
        for revision in range(1, 7):
            doc = store.update(doc["id"], revision, name=f"plate-{revision + 1}")
        parent = doc["id"], doc["revision"]
        child = store.create("branch", doc["spec"])
        records = {parent: None}
        check_parent(child["id"], parent, records)
        refuse(check_parent, child["id"], (child["id"], 1), {(child["id"], 1): None})
        refuse(check_parent, child["id"], (doc["id"], 9), records)
        # The external snapshot is immutable bytes. The store holds only its current revision.
        snapshots = {parent: json.dumps(doc, sort_keys=True).encode()}
        link = Path(root) / "fork.fixture"
        link.write_text(json.dumps(dict(key=child["id"], parent=parent)))
        store.update(doc["id"], 7, spec=dict(doc["spec"], height=12))
        record = json.loads(link.read_text())
        reopened = DocumentStore(root).get(record["key"])
        old = json.loads(snapshots[tuple(record["parent"])])
        require(reopened["id"] != old["id"] and reopened["spec"] == old["spec"], "lost lineage")
        return dict(
            parent=old["revision"],
            height=old["spec"]["height"],
            advanced=store.get(doc["id"])["revision"],
        )


def changes(before, after):
    """Require unique IDs and a single unambiguous cut-and-insert in this fixture."""
    left, right = before["order"], after["order"]
    if (
        not left
        or len(set(left)) != len(left)
        or Counter(left) != Counter(right)
        or set(left) != set(before["pitch"])
        or set(left) != set(after["pitch"])
    ):
        raise ValueError("common map required")
    edits = [k for k in left if before["pitch"][k] != after["pitch"][k]]
    moved = [
        k
        for k in left
        if left != right and [x for x in left if x != k] == [x for x in right if x != k]
    ]
    if len(moved) != 1:
        raise ValueError("ambiguous move")
    return edits, moved


def diff():
    a = dict(order=["hole-7", "tap-2", "tap-5"], pitch={"hole-7": 1.25, "tap-2": 1.25, "tap-5": 1})
    b = dict(order=["tap-2", "tap-5", "hole-7"], pitch={**a["pitch"], "tap-2": 1})
    refuse(changes, a, dict(b, pitch={}))
    refuse(changes, a, dict(b, order=["tap-2", "hole-7", "tap-5"]))
    edits, moves = changes(a, b)
    require(edits == ["tap-2"] and moves == ["hole-7"], "wrong identity")
    return dict(
        changed=len(edits), moves=len(moves), delta=b["pitch"][edits[0]] - a["pitch"][edits[0]]
    )


def branch():
    history = {"root": None}
    current = "root"

    def commit(name):
        nonlocal current
        if name in history:
            raise ValueError("overwrite")
        history[name] = current
        current = name

    def redo(name):
        nonlocal current
        if name not in history or history[name] != current:
            raise ValueError("different branch")
        current = name

    commit("A")
    commit("B")
    for expected in ("A", "root"):
        current = history[current]
        require(current == expected, "undo order")
    commit("C")
    refuse(redo, "B")
    refuse(commit, "B")
    require(current == "C", "changed on refusal")
    current = "root"
    redo("A")
    redo("B")
    require(current == "B", "branch lost")
    current = "root"
    redo("C")
    return dict(
        active=current, branches=sum(p == "root" for p in history.values()), retained=len(history)
    )


def preview():
    mib = 2**20
    pin = 24 * mib
    previews = OrderedDict()

    def put(key, size):
        if not 0 < size <= 64 * mib - pin:
            raise ValueError("pinned space")
        previews.pop(key, None)
        while sum(previews.values()) + size + pin > 64 * mib:
            previews.popitem(last=False)
        previews[key] = size

    put("older", 32 * mib)
    put("newer", 32 * mib)
    refuse(put, "large", 48 * mib)
    require(list(previews) == ["newer"], "destructive refusal")
    retained = sum(previews.values()) + pin
    pin = 0
    put("large", 48 * mib)
    return dict(before=retained, after=sum(previews.values()))


def recess():
    import trimesh

    def cut(depth):
        if not 0 < depth < 5:
            raise ValueError("blind recess")
        head = trimesh.creation.box(extents=[14, 14, 5])
        head.apply_translation([0, 0, 2.5])
        tool = trimesh.creation.cylinder(radius=3, height=depth + 1, sections=6)
        tool.apply_translation([0, 0, 5 - depth + (depth + 1) / 2])
        solid = head.difference(tool, engine="manifold")
        require(solid.is_volume, "invalid recess")
        faces = solid.triangles_center[solid.face_normals[:, 2] > 0.999]
        floor = min(faces[:, 2])
        removed = head.volume - solid.volume
        require(isclose(removed, 1.5 * sqrt(3) * 3**2 * depth, abs_tol=1e-4), "hex volume")
        return float(floor)

    refuse(cut, 5.2)
    refuse(cut, 5)
    return dict(floor=cut(4), shallower=cut(3.5))


def gauge():
    def classify(low, high, x, u):
        if not all(isfinite(v) for v in (low, high, x, u)) or low > high or u < 0:
            raise ValueError("invalid interval")
        if low <= x - u and x + u <= high:
            return "inside"
        if x - u > high or x + u < low:
            return "outside"
        return "indeterminate"

    lo, hi, x, u = map(Decimal, ["7.10", "7.16", "7.15", "0.02"])
    refuse(classify, hi, lo, x, u)
    refuse(classify, lo, hi, x, -u)
    require(classify(lo, hi, x, u / 2) == "inside", "inclusive limit")
    require(classify(lo, hi, hi + 2 * u, u) == "outside", "disjoint interval")
    return dict(decision=classify(lo, hi, x, u), lower=float(x - u), upper=float(x + u))


def coating():
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    def diameter(kind, thickness_um):
        if kind != "plain" or not isfinite(thickness_um) or thickness_um < 0:
            raise ValueError("unsupported coating")
        shape = BRepPrimAPI_MakeCylinder(4 + thickness_um / 1000, 20).Shape()
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(shape, props, True)
        return 2 * sqrt(props.Mass() / (pi * 20))

    refuse(diameter, "thread", 12)
    refuse(diameter, "plain", -1)
    return dict(bare=diameter("plain", 0), coated=diameter("plain", 12))


def drawing():
    from cad_service.standard_parts import thread_diameter_pitch as parse

    parts = {f"bolt-{i}": parse("M8") for i in range(4)}
    holes = dict(parts)

    def check_section(revision, section):
        if revision != 8 or section != parts:
            raise ValueError("stale section")

    old = dict(parts)
    parts["bolt-3"] = parse("M8x1")
    refuse(check_section, 7, old)
    refuse(check_section, 8, old)
    check_section(8, dict(parts))
    groups = Counter(parts.values())
    mismatch = [k for k in parts if parts[k] != holes[k]]
    require(mismatch == ["bolt-3"], "lost hole assignment")
    diameter, pitch = parts[mismatch[0]]
    return dict(
        coarse=groups[8, 1.25],
        fine=groups[8, 1],
        mismatch=len(mismatch),
        callout=f"M{diameter:g}x{pitch:g}",
    )


CASES = {
    f"EXP-{i:04}": fn
    for i, fn in enumerate((fork, diff, branch, preview, recess, gauge, coating, drawing), 311)
}


def run(key):
    return {key: CASES[key]()}
