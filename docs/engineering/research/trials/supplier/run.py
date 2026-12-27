"""Bounded offline component and observation controls. No downloaded file is executed."""

from collections import Counter
import csv
from copy import deepcopy
from hashlib import sha256
from io import StringIO
from math import hypot, isfinite
from pathlib import Path
from tempfile import TemporaryDirectory


def require(condition, reason):
    if not condition:
        raise AssertionError(reason)


def rejected(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError("expected refusal")


def envelope(d, od, width, unit):
    if unit != "mm" or not all(map(isfinite, (d, od, width))) or not 0 < d < od or not width > 0:
        raise ValueError("incomparable envelope")
    return [
        name
        for name, fail in (("bore", d != 20), ("housing", od > 48), ("width", width > 14))
        if fail
    ]


def bearing():
    from cad_service.standard_parts import BEARINGS, build_bearing

    # Independent annual fixture and a second, smaller boundary from DAT-0013.
    require(BEARINGS["6200"] == (10, 30, 9), "M10-30-9 cross-check")
    mesh, meta = build_bearing("6204")
    dims = [meta[k] for k in ("bore_mm", "od_mm", "width_mm")]
    bore = 2 * min(hypot(x, y) for x, y, _ in mesh.vertices)
    od, other, width = map(float, mesh.extents)
    require(mesh.is_watertight and abs(od - other) < 1e-5, "envelope")
    require(
        all(abs(a - b) < 1e-5 for a, b in zip((bore, od, width), dims, strict=True)),
        "geometry mismatch",
    )
    require(not envelope(*dims, "mm"), "6204 excluded")
    reasons = envelope(*BEARINGS["6304"], "mm")
    require(reasons == ["housing", "width"], "wrong rejection reasons")
    rejected(envelope, *dims, "V")
    rejected(envelope, 20, float("inf"), 14, "mm")
    return dict(bore=bore, od=od, width=width, violations=len(reasons))


def density(value, unit):
    if unit not in ("kg/m^3", "g/cm^3") or not isfinite(value) or value <= 0:
        raise ValueError("positive volumetric density required")
    return value * (1000 if unit == "g/cm^3" else 1)


def material():
    from cad_service.material_trace import material_snapshot

    rho = density(2.70, "g/cm^3")
    rejected(density, 2.70, "g/cm^2")
    al = material_snapshot("MAT-AL-6061-T6")
    assumed = material_snapshot("MAT-STEEL-STRUCT", density(7.8, "g/cm^3"))
    require(
        al["density"]["value"] == rho and al["density"]["status"] == "register_unverified",
        "source status",
    )
    require(assumed["density"]["status"] == "assumption", "assumed density promoted")
    require(material_snapshot("unknown fixture")["density"]["value"] is None, "unresolved density")
    return dict(
        rho=rho, cube_kg=rho * 0.01**3, change_kg=(rho - assumed["density"]["value"]) * 100e-6
    )


def edition(name, rev, bore):
    from ai_service.assets.supplier_index import parse_manifest

    if len(rev) != 40 or any(c not in "0123456789abcdef" for c in rev):
        raise ValueError("pin the edition")
    return parse_manifest(
        dict(version=1, bore_mm=int(bore)), publisher="fixture", package_id=name, revision=rev
    )


def stage(index, rows):
    proposed = deepcopy(index)
    kinds = Counter()
    names = {key[:2] for key in index.packages}
    visited = set()
    for name, rev, bore in csv.reader(StringIO(rows)):
        item = edition(name, rev, bore)
        if item.key in visited and item == proposed.find(*item.key):
            continue
        visited.add(item.key)
        if item.key in index.packages:
            kinds["unchanged"] += 1
        elif item.key[:2] in names:
            kinds["revised"] += 1
        else:
            kinds["new"] += 1
        if not proposed.add(item):
            raise ValueError("conflicting manifest")
    return proposed, kinds


def delta():
    from ai_service.assets.supplier_index import SupplierIndex

    r1, r2 = "1" * 40, "2" * 40
    old = SupplierIndex()
    original = edition("b", r1, 20)
    old.add(original)
    rows = f"b,{r1},20\nc,{r1},8\nb,{r2},22\n"
    new, kinds = stage(old, rows)
    require(new.find(*original.key) == original and len(new.packages) == 3, "history lost")
    require(stage(old, rows + f"b,{r2},22\n")[1] == kinds, "duplicate counted twice")
    rejected(stage, old, rows + f"b,{r2},24\n")
    rejected(edition, "b", "main", 22)
    require(old.packages == {original.key: original} and not old.quarantined, "failed batch leaked")
    return dict(kinds, retained=len(old.packages))


def changed_parts(manifest, files, consumers):
    from ai_service.assets.permissions import verify_content_hash

    seen = {}
    blocked = set()
    for key, size, digest in manifest:
        if seen.setdefault(key, (size, digest)) != (size, digest):
            raise ValueError("conflicting dependency")
        if (
            key not in files
            or len(files[key]) != size
            or not verify_content_hash(digest, files[key])
        ):
            blocked.update(consumers[key])
    if set(seen) != set(consumers) or not set(files) <= set(seen):
        raise ValueError("unlisted attachment")
    return blocked


def assembly():
    from ai_service.assets.mjcf import _validate_mjcf_tree

    # Only original, inert fixture bytes enter Forge. No engine or renderer.
    files = {
        "link.xml": b'<mujoco><asset><mesh file="shape.obj"/></asset></mujoco>',
        "shape.obj": b"v 0 0 0\n",
    }
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        for name, content in files.items():
            (root / name).write_bytes(content)
        scene = root / "assembly.xml"
        scene.write_text('<mujoco><include file="link.xml"/></mujoco>', encoding="utf-8")
        deps = _validate_mjcf_tree(scene, root)
    uses = {"link.xml": {"arm"}, "shape.obj": {"arm", "spare"}}
    manifest = [(d["path"], len(files[d["path"]]), d["sha256"]) for d in deps]
    require(not changed_parts(manifest, files, uses), "manifest closure")
    altered = {**files, "shape.obj": b"v 0 0 1\n"}
    blocked = changed_parts(manifest, altered, uses)
    require(blocked == {"arm", "spare"}, "stale occurrence accepted")
    rejected(
        changed_parts,
        manifest + [("shape.obj", 8, sha256(altered["shape.obj"]).hexdigest())],
        files,
        uses,
    )
    return dict(dependencies=len(deps), blocked=len(blocked))


def gaps(times):
    slots = []
    for a, b in zip(times, times[1:]):
        dt = b - a
        k = round(dt / 10)
        if k < 1 or abs(dt - 10 * k) > 1:
            raise ValueError("unusable clock")
        slots.append(k - 1)
    return sum(slots)


def timing():
    rejected(gaps, [10, 0])
    rejected(gaps, [0, 15])
    return dict(missing=gaps([0, 10, 40, 50]), jitter=gaps([0, 11, 20, 31]))


def lineage():
    from ai_service.assets import permissions as policy

    def decision(permission):
        # A synthetic grant belongs to exactly one fixture. No third-party rights.
        payload = ("synthetic-series-" + permission).encode()
        claims = dict(registry_rights=dict(export="allowed"), model_rights=dict(export=permission))
        if hasattr(policy, "approval_fingerprint"):
            incomplete = policy.compute_effective_permissions(claims)
            require(
                incomplete["effective"]["export"] != "allowed" and incomplete["diagnostics"],
                "unidentified source admitted",
            )
        item = dict(
            claims,
            package_id="test.series." + permission,
            revision="r1",
            owner="Forge research fixture",
            path="series/" + permission + ".txt",
            evidence="docs/engineering/research/trials/supplier/run.py#lineage",
            attribution="Synthetic research series generated in memory",
            sha256=sha256(payload).hexdigest(),
        )
        decision = policy.compute_effective_permissions(item)
        require(not decision["diagnostics"], "invalid source metadata")
        return decision["effective"]["export"]

    permissions = {
        "first": decision("allowed"),
        "second": decision("denied"),
        "third": decision("allowed"),
    }

    def admit(parents):
        if not parents or any(key not in permissions for key in parents):
            raise ValueError("missing ancestry")
        return all(permissions[key] == "allowed" for key in parents)

    rejected(admit, [])
    rejected(admit, ["missing"])
    require(
        not admit(["first", "second"]) and decision("unknown") == "unknown", "parent veto ignored"
    )
    rows = [[p] for p in permissions for _ in range(100)]
    admitted = sum(admit(row) for row in rows)
    return dict(admitted=admitted, excluded=len(rows) - admitted)


def feed():
    def requested(flutes, chip, rpm):
        if (
            type(flutes) is not int
            or flutes <= 0
            or not all(isfinite(v) and v > 0 for v in (chip, rpm))
        ):
            raise ValueError("invalid process settings")
        return flutes * chip * rpm

    rejected(requested, 0, 0.05, 3000)
    value = requested(4, 0.05, 3000)
    require(value > 500, "limit flag")
    return dict(requested_mm_min=value, excess_mm_min=value - 500)


def dedup():
    seen = {}

    def accept(boot, payload):
        key = ("temp", boot, 1)
        if key in seen:
            if seen[key] != payload:
                raise ValueError("conflicting replay")
            return False
        seen[key] = payload
        return True

    require(accept("a", 300) and not accept("a", 300) and accept("b", 300), "restart identity")
    rejected(accept, "a", 301)
    return dict(kept=len(seen), sum_K=sum(seen.values()))


def run(experiment):
    routines = [bearing, material, delta, assembly, timing, lineage, feed, dedup]
    methods = {f"EXP-{n:04}": fn for n, fn in enumerate(routines, 261)}
    return {experiment: methods[experiment]()}
