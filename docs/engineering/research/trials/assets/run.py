"""Offline checks for the owned SimReady plate and an analytical SDF surrogate."""

from copy import deepcopy
from hashlib import sha256
import json
from math import cos, radians, sin
from pathlib import Path, PurePosixPath
import re
from tempfile import TemporaryDirectory

from ai_service.assets import permissions, sdf, simready

ROOT = Path(__file__).resolve().parents[5]
FIXTURE = ROOT / "tests/fixtures/simready_manifest"
PACKAGE = FIXTURE / "owned_bearing"
LAYER = "simready_usd/owned_bearing.usda"
CHILD = "simready_usd/payloads/bearing.usda"
POLICY = "274dc2601a5262ccb8e398372efff2383c4f85ec8ba942a8da20a330c306ed84"
MANIFEST = "0d3cd7f915b2ca50c36d2e790fa04ba20e9cf49d0d7db1a576e5e030a32782a3"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked_bytes(path, limit, expected):
    """Only regular, bounded, already-reviewed inputs are eligible for inspection."""
    require(path.is_file() and not path.is_symlink(), "expected a local regular file")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    require(len(raw) <= limit, "file exceeds budget")
    require(sha256(raw).hexdigest() == expected, "unexpected digest")
    return raw


def closure(layers):
    """Check direct relative references on these two pinned text layers only.

    Work in memory. Do not resolve any authored path on disk. Full USD composition
    (including variant choices, list operations and asset resolvers) is out of scope.
    """
    require(set(layers) == {LAYER, CHILD}, "unexpected file set")
    refs = re.findall(r"(?m)^\s*prepend references = @\./([\w/.-]+)@\s*$", layers[LAYER])
    require(len(refs) == 1 and layers[LAYER].count("@") == 2, "unsupported reference")
    target = refs[0]
    require(not {"", ".", ".."}.intersection(target.split("/")), "nonlocal path")
    require(str(PurePosixPath(LAYER).parent / target) == CHILD, "BOM reference mismatch")
    require("@" not in layers[CHILD], "unreviewed nested asset")
    return len(refs)


def dimensions(layers, frame):
    """Read a single, reviewed axis-aligned unit square. Never infer a bearing."""
    header = layers[LAYER]
    require(f"metersPerUnit = {frame['metres_per_unit']}" in header, "unit disagreement")
    require(f'upAxis = "{frame["up"]}"' in header, "axis disagreement")
    require(f'szm:handedness = "{frame["hand"]}"' in header, "handedness disagreement")
    child = layers[CHILD]
    require(
        "faceVertexCounts = [4]" in child and "faceVertexIndices = [0, 1, 2, 3]" in child,
        "unsupported topology",
    )
    points = re.search(r"point3f\[\] points = \[([^\]]+)\]", child)
    require(points is not None, "missing points")
    coords = json.loads("[" + points[1].replace("(", "[").replace(")", "]") + "]")
    require(len(coords) == 4 and all(len(p) == 3 for p in coords), "expected a quad")
    return [(max(axis) - min(axis)) * frame["metres_per_unit"] for axis in zip(*coords)]


def effective(record, registry):
    # The fixture policy grants package rights only. Never invent registry rights.
    layer = record["dependencies"][0]
    # Keep the authored attribution and grant unchanged. The registry expects
    # nonempty attribution text, a separate license and the grant's source.
    attribution = record["attribution"]
    policy_path = "tests/fixtures/simready_manifest/policy.json"
    bundle = dict(
        record,
        attribution=json.dumps(attribution, sort_keys=True),
        license=attribution["license"],
        evidence=policy_path,
        registry_rights=registry,
        dependencies=[
            dict(
                layer,
                kind="layer",
                revision=record["revision"],
                owner=record["attribution"]["author"],
                evidence=policy_path,
            )
        ],
    )
    if hasattr(permissions, "approval_fingerprint"):
        incomplete = dict(bundle, evidence="", attribution=attribution)
        invalid = permissions.compute_effective_permissions(incomplete)
        require(
            bool(invalid["diagnostics"]) and invalid["effective"]["redistribute"] != "allowed",
            "incomplete attribution admitted",
        )
    decision = permissions.compute_effective_permissions(bundle)
    require(not decision["diagnostics"] and len(decision["references"]) == 1, "rights diagnostics")
    return decision["effective"]


def owned():
    policy = json.loads(checked_bytes(FIXTURE / "policy.json", 1024, POLICY))
    sub = simready.Submission(**policy.pop("submission"))
    checked_bytes(PACKAGE / simready.PACKAGING_FILENAME, 1024, MANIFEST)
    files = {}

    def resolve(path):
        require(path in {LAYER, CHILD}, "payload outside reviewed pair")
        candidate = PACKAGE / path
        require(candidate.resolve() == candidate and candidate.is_file(), "indirect payload")
        with candidate.open("rb") as stream:
            files[path] = stream.read(257)
        return files[path]

    def replay(selected):
        return simready.replay_local_package(
            PACKAGE,
            sub,
            **selected,
            payload_resolver=resolve,
            max_file_bytes=256,
            max_total_bytes=450,
            max_metadata_bytes=512,
            max_manifest_bytes=1024,
            max_dependencies=2,
        )

    restricted = deepcopy(policy)
    restricted["dependency_rights"][CHILD]["view"] = "unknown"
    try:
        replay(restricted)
    except simready.RightsError:
        require(not files, "unknown view read a payload")
    else:
        raise ValueError("unpermitted dependency view")

    record = replay(policy)
    require(
        record["status"] == "resolved" and record["manifest_sha256"] == MANIFEST,
        "owned replay failed",
    )
    require(record["path"] == LAYER and record["dependencies"][0]["path"] == CHILD, "wrong BOM")
    require(record["eligible"]["redistribute"] and not record["properties"], "fixture policy drift")
    require(
        not any(record["eligible"][k] for k in ("preview", "collision", "dynamics", "manufacture")),
        "unsupported qualification",
    )
    layers = {p: raw.decode("ascii") for p, raw in files.items()}
    edges = closure(layers)
    for bad in [
        {LAYER: layers[LAYER].replace("bearing.usda", "other.usda"), CHILD: layers[CHILD]},
        {LAYER: layers[LAYER], CHILD: layers[CHILD] + "\n@unexpected.png@"},
    ]:
        try:
            closure(bad)
        except ValueError:
            continue
        raise ValueError("reference mismatch was accepted")
    # Synthetic independent registry grant as a sensitivity check, never persisted.
    simulated = {"view": "allowed", "redistribute": "allowed"}
    require(effective(record, simulated)["redistribute"] == "allowed", "grant control failed")
    changed = deepcopy(record)
    changed["dependencies"][0]["rights"]["redistribute"] = "denied"
    require(effective(changed, simulated)["redistribute"] == "denied", "dependency veto ignored")
    decision = effective(record, {})
    require(all(decision[k] == "unknown" for k in permissions.ACTIONS), "implied registry grant")
    dx, dy, dz = dimensions(layers, record["source"])
    return dict(
        verified_sidecars=sum(m["status"] == "verified" for m in record["metadata"]),
        references=edges,
        payload_bytes=sum(map(len, files.values())),
        package_bytes=sum(map(len, files.values()))
        + sum(m["size"] for m in record["metadata"])
        + (PACKAGE / simready.PACKAGING_FILENAME).stat().st_size,
        width_m=dx,
        height_m=dy,
        thickness_m=dz,
        properties=len(record["properties"]),
        bundle_transfer=decision["redistribute"],
    )


# Independently authored control. Numerical anchors from DAT-0005 and
# tests/test_sdf_scene.py. Use separate invented URIs and an empty root.
SAMPLE = b"""<sdf version="1.6"><model name="control"><link name="disc">
<inertial><mass>0.5</mass><pose>0 0 0.005875 0 0 0</pose>
<inertia><ixx>0.00019820251</ixx><iyy>0.00019820251</iyy>
<izz>0.00038440503</izz><ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia></inertial>
<collision name="proxy"><pose>0 0 0.005875 0 0 0</pose><geometry>
<cylinder><radius>0.0392125</radius><length>0.012</length></cylinder>
</geometry></collision><visual name="shell"><geometry><mesh>
<uri>model://control/disc.dae</uri><scale>0.25 0.25 0.25</scale>
</mesh></geometry><material><script><uri>model://paint/script</uri>
<uri>model://paint/texture</uri></script></material></visual>
</link></model></sdf>"""


def disc(raw=SAMPLE, **provenance):
    with TemporaryDirectory() as blank:
        scene = sdf.load_scene_from_bytes(raw, blank, **provenance)
    (link,) = [o for o in scene["occurrences"] if o["kind"] == "link"]
    require(
        not scene["eligible"]["manufacture"] and not scene["eligible"]["redistribution"],
        "unreviewed scene rights",
    )
    mesh = link["display_mesh"]
    require(
        mesh["status"] == "unavailable" and mesh["scale"] == [0.25] * 3, "display scope changed"
    )
    uris = {d["uri"] for d in scene["dependencies"] if d["status"] == "unavailable"}
    uris.add(mesh["uri"])
    m = link["mass_kg"]["value"]
    d = link["com_m"]["value"][2]
    i = link["inertia_kgm2"]["value"]
    r, h = (link["collider"][k] for k in ("radius_m", "length_m"))
    # Direction 30 degrees from link X toward link Z. Both axes pass through the link origin.
    nx, nz = cos(radians(30)), sin(radians(30))
    observed = nx * nx * (i["ixx"] + m * d * d) + nz * nz * i["izz"] + 2 * nx * nz * i["ixz"]

    def homogeneous(radius):
        return 0.75 * m * ((3 * radius**2 + h**2) / 12 + d**2) + 0.25 * m * radius**2 / 2

    require(abs(observed - homogeneous(r)) < 1e-11, "proxy and declared inertia disagree")
    require(abs(observed - homogeneous(r * mesh["scale"][0])) > 1e-4, "scale control failed")
    require(abs(observed - 0.75 * i["ixx"] - 0.25 * i["izz"]) > 1e-5, "missing shift not detected")
    return dict(oblique_kg_m2=observed, projected_kg_m2=homogeneous(r), unresolved=len(uris))


def run(experiment=None):
    cases = {"EXP-0221": owned, "EXP-0222": disc}
    require(experiment is None or experiment in cases, "unknown asset experiment")
    return {key: check() for key, check in cases.items() if experiment in (None, key)}
