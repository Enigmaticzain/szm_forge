#!/usr/bin/env python3
"""Build the small, license-reviewed 3D component bundle used by the UI.

Sources stay in their existing repository locations. This script copies
project-generated/permissively licensed assets into ``new ui/public/models``,
converts self-contained Bullet URDF visual meshes to glTF 2.0 (GLB), and merges
the companion KiCad electronics manifest produced by ``build_kicad_models.mts``.

The conversion is deliberately visual-only: joints, collision shapes, inertia,
controllers and simulation claims are not imported. The Python portion uses
only the standard library so the base bundle can be reproduced without a CAD
installation. Regenerating KiCad assets additionally uses the app's existing
``occt-import-js`` dependency; see docs/development/3D_COMPONENT_LIBRARY.md.

Run from any directory:
    python3 scripts/build_workshop_models.py
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import struct
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "new ui" / "public" / "models" / "workshop"
LICENSES = OUT / "licenses"

# URDF is Z-up; glTF is Y-up. (x, y, z) -> (x, z, -y).
Z_UP_TO_Y_UP = (
    1.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 1.0, 0.0,
    0.0, -1.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 1.0,
)
IDENTITY = (
    1.0, 0.0, 0.0, 0.0,
    0.0, 1.0, 0.0, 0.0,
    0.0, 0.0, 1.0, 0.0,
    0.0, 0.0, 0.0, 1.0,
)

STL_PARTS = [
    ("bracket", "L-Bracket", "Generated 80 × 40 × 40 mm angle bracket with mounting holes.", "structural"),
    ("flange", "Mounting Flange", "Generated Ø80 mm six-bolt mounting flange, 10 mm thick.", "power-transmission"),
    ("gear", "Spur Gear", "Generated 20-tooth spur gear, 10 mm thick, with a central bore.", "power-transmission"),
    ("housing", "Gearbox Housing", "Generated 120 × 80 × 60 mm enclosed housing reference mesh.", "structural"),
    ("plate", "Mounting Plate", "Generated 200 × 100 × 5 mm plate with a hole pattern.", "structural"),
    ("shaft", "Stepped Shaft", "Generated Ø20 × 100 mm shaft reference mesh with a keyway.", "power-transmission"),
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def revision() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL,
        ).strip()
    except subprocess.CalledProcessError:
        return "unknown"


def matmul(a, b):
    return tuple(sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4)) for r in range(4) for c in range(4))


def transform_point(m, p):
    x, y, z = p
    return (
        m[0] * x + m[1] * y + m[2] * z + m[3],
        m[4] * x + m[5] * y + m[6] * z + m[7],
        m[8] * x + m[9] * y + m[10] * z + m[11],
    )


def transform_normal(m, p):
    x, y, z = p
    v = (
        m[0] * x + m[1] * y + m[2] * z,
        m[4] * x + m[5] * y + m[6] * z,
        m[8] * x + m[9] * y + m[10] * z,
    )
    length = math.sqrt(sum(n * n for n in v))
    return tuple(n / length for n in v) if length else (0.0, 0.0, 1.0)


def origin_matrix(element: ET.Element | None) -> tuple[float, ...]:
    if element is None:
        return IDENTITY
    xyz = [float(v) for v in element.get("xyz", "0 0 0").split()]
    rpy = [float(v) for v in element.get("rpy", "0 0 0").split()]
    x, y, z = xyz
    r, p, yaw = rpy
    cr, sr = math.cos(r), math.sin(r)
    cp, sp = math.cos(p), math.sin(p)
    cy, sy = math.cos(yaw), math.sin(yaw)
    # Fixed-axis Rz(yaw) * Ry(pitch) * Rx(roll), matching ROS/URDF.
    rotation = (
        cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr, 0.0,
        sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr, 0.0,
        -sp, cp * sr, cp * cr, 0.0,
        0.0, 0.0, 0.0, 1.0,
    )
    rotation = (rotation[0], rotation[1], rotation[2], x,
                rotation[4], rotation[5], rotation[6], y,
                rotation[8], rotation[9], rotation[10], z,
                0.0, 0.0, 0.0, 1.0)
    return rotation


def scale_matrix(scale) -> tuple[float, ...]:
    x, y, z = scale
    return (x, 0.0, 0.0, 0.0, 0.0, y, 0.0, 0.0, 0.0, 0.0, z, 0.0, 0.0, 0.0, 0.0, 1.0)


def read_stl(path: Path):
    """Return (vertices, normals) from a binary or ASCII STL."""
    data = path.read_bytes()
    count = struct.unpack_from("<I", data, 80)[0] if len(data) >= 84 else 0
    if count and len(data) == 84 + count * 50:
        vertices, normals = [], []
        for i in range(count):
            values = struct.unpack_from("<12f", data, 84 + i * 50)
            nx, ny, nz = values[:3]
            for offset in (3, 6, 9):
                vertices.append(values[offset:offset + 3])
                normals.append((nx, ny, nz))
        return vertices, normals

    vertices, normals = [], []
    normal = (0.0, 0.0, 1.0)
    for raw in data.decode("ascii", errors="replace").splitlines():
        line = raw.strip().split()
        if not line:
            continue
        if line[0] == "facet" and len(line) >= 5:
            normal = tuple(float(v) for v in line[2:5])
        elif line[0] == "vertex" and len(line) >= 4:
            vertices.append(tuple(float(v) for v in line[1:4]))
            normals.append(normal)
    if not vertices or len(vertices) % 3:
        raise ValueError(f"Unsupported or empty STL: {path}")
    return vertices, normals


def bounds(vertices):
    minimum = [min(v[i] for v in vertices) for i in range(3)]
    maximum = [max(v[i] for v in vertices) for i in range(3)]
    return minimum, maximum, [maximum[i] - minimum[i] for i in range(3)]


class GlbBuilder:
    def __init__(self, generator: str, extras=None):
        self.generator = generator
        self.extras = extras or {}
        self.binary = bytearray()
        self.buffer_views = []
        self.accessors = []
        self.meshes = []
        self.materials = []
        self.nodes = []

    def _buffer_view(self, data: bytes, target: int) -> int:
        while len(self.binary) % 4:
            self.binary.append(0)
        index = len(self.buffer_views)
        self.buffer_views.append({"buffer": 0, "byteOffset": len(self.binary), "byteLength": len(data), "target": target})
        self.binary.extend(data)
        return index

    def _accessor(self, values, kind: str, component_type: int, target: int, minmax=False):
        if component_type == 5126:
            data = struct.pack("<" + "f" * len(values), *values)
            item_size = {"SCALAR": 1, "VEC3": 3}[kind]
        else:
            data = struct.pack("<" + "I" * len(values), *values)
            item_size = 1
        view = self._buffer_view(data, target)
        accessor = {
            "bufferView": view, "componentType": component_type, "count": len(values) // item_size, "type": kind,
        }
        if minmax:
            rows = [values[i:i + item_size] for i in range(0, len(values), item_size)]
            accessor["min"] = [min(row[i] for row in rows) for i in range(item_size)]
            accessor["max"] = [max(row[i] for row in rows) for i in range(item_size)]
        self.accessors.append(accessor)
        return len(self.accessors) - 1

    def add_mesh(self, name, vertices, normals, color, extras=None):
        positions = [component for vertex in vertices for component in vertex]
        normal_values = [component for normal in normals for component in normal]
        position_accessor = self._accessor(positions, "VEC3", 5126, 34962, minmax=True)
        normal_accessor = self._accessor(normal_values, "VEC3", 5126, 34962)
        indices = list(range(len(vertices)))
        index_accessor = self._accessor(indices, "SCALAR", 5125, 34963)
        material_index = len(self.materials)
        self.materials.append({
            "name": f"{name}-material",
            "pbrMetallicRoughness": {
                "baseColorFactor": [*color, 1.0], "metallicFactor": 0.15, "roughnessFactor": 0.62,
            },
        })
        mesh_index = len(self.meshes)
        self.meshes.append({
            "name": name,
            "primitives": [{
                "attributes": {"POSITION": position_accessor, "NORMAL": normal_accessor},
                "indices": index_accessor, "material": material_index, "mode": 4,
            }],
        })
        node = {"name": name, "mesh": mesh_index}
        if extras:
            node["extras"] = extras
        self.nodes.append(node)
        return len(self.nodes) - 1

    def finish(self, path: Path):
        document = {
            "asset": {"version": "2.0", "generator": self.generator, "extras": self.extras},
            "scene": 0,
            "scenes": [{"name": "Workshop component", "nodes": list(range(len(self.nodes)))}],
            "nodes": self.nodes,
            "meshes": self.meshes,
            "materials": self.materials,
            "accessors": self.accessors,
            "bufferViews": self.buffer_views,
            "buffers": [{"byteLength": len(self.binary)}],
        }
        json_data = json.dumps(document, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        json_data += b" " * ((-len(json_data)) % 4)
        binary_data = bytes(self.binary) + b"\0" * ((-len(self.binary)) % 4)
        total = 12 + 8 + len(json_data) + 8 + len(binary_data)
        path.write_bytes(
            struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(json_data), b"JSON") + json_data
            + struct.pack("<I4s", len(binary_data), b"BIN\0") + binary_data
        )


def urdf_to_glb(urdf_path: Path, output: Path, license_name: str):
    tree = ET.parse(urdf_path)
    robot = tree.getroot()
    materials = {}
    for material in robot.findall("material"):
        color = material.find("color")
        if color is not None:
            rgba = [float(v) for v in color.get("rgba", "0.7 0.7 0.7 1").split()]
            materials[material.get("name")] = rgba[:3]

    links = {link.get("name"): link for link in robot.findall("link")}
    children = {name: [] for name in links}
    child_links = set()
    for joint in robot.findall("joint"):
        parent = joint.find("parent")
        child = joint.find("child")
        if parent is None or child is None:
            continue
        parent_name, child_name = parent.get("link"), child.get("link")
        if parent_name not in links or child_name not in links:
            continue
        children[parent_name].append((joint, child_name))
        child_links.add(child_name)

    builder = GlbBuilder(
        "SZM Forge visual-only URDF converter (scripts/build_workshop_models.py)",
        {"source": str(urdf_path.relative_to(ROOT)), "license": license_name, "units": "m", "upAxis": "Y",
         "visualOnly": True},
    )
    inputs = [urdf_path]
    all_vertices = []
    visited = set()

    def visit(link_name, parent_matrix, chain):
        if link_name in visited:
            return
        visited.add(link_name)
        link = links[link_name]
        for visual in link.findall("visual"):
            mesh = visual.find("geometry/mesh")
            if mesh is None:
                continue
            filename = mesh.get("filename", "")
            mesh_path = (urdf_path.parent / filename).resolve()
            # Some vendored URDFs reference absent OBJ files; the matching STL
            # collision mesh is the available visual geometry and is labelled so.
            used_collision = False
            if not mesh_path.exists():
                collision = link.find("collision/geometry/mesh")
                if collision is None:
                    continue
                mesh_path = (urdf_path.parent / collision.get("filename", "")).resolve()
                used_collision = True
            if not mesh_path.exists() or mesh_path.suffix.lower() != ".stl":
                continue
            inputs.append(mesh_path)
            scale = [float(v) for v in mesh.get("scale", "1 1 1").split()]
            matrix = matmul(matmul(Z_UP_TO_Y_UP, parent_matrix), matmul(origin_matrix(visual.find("origin")), scale_matrix(scale)))
            vertices, normals = read_stl(mesh_path)
            converted = [transform_point(matrix, vertex) for vertex in vertices]
            converted_normals = [transform_normal(matrix, normal) for normal in normals]
            material_name = visual.find("material")
            color = materials.get(material_name.get("name") if material_name is not None else "", (0.62, 0.66, 0.72))
            extras = {"sourceLink": link_name, "sourceMesh": str(mesh_path.relative_to(ROOT)),
                      "jointChain": chain, "usedCollisionMesh": used_collision}
            builder.add_mesh(f"{link_name}__{mesh_path.stem}", converted, converted_normals, color, extras)
            all_vertices.extend(converted)

        for joint, child_name in children[link_name]:
            origin = joint.find("origin")
            try:
                joint_matrix = origin_matrix(origin)
            except ValueError:
                # Environment-substituted origins on non-visual links are not
                # needed for this static visual bundle.
                continue
            visit(child_name, matmul(parent_matrix, joint_matrix), [*chain, joint.get("name", "joint")])

    roots = [name for name in links if name not in child_links]
    for root_name in roots:
        visit(root_name, IDENTITY, [])
    if not all_vertices:
        raise ValueError(f"No visual STL meshes found in {urdf_path}")
    builder.finish(output)
    minimum, maximum, size = bounds(all_vertices)
    unique_inputs = []
    seen = set()
    for path in inputs:
        key = str(path)
        if key not in seen:
            seen.add(key)
            unique_inputs.append({"path": str(path.relative_to(ROOT)), "sha256": sha256(path)})
    return minimum, maximum, size, unique_inputs


def copy_asset(source: Path, destination: Path):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    LICENSES.mkdir(parents=True, exist_ok=True)
    rev = revision()
    models = []

    for slug, name, description, family in STL_PARTS:
        source = ROOT / "ai_service" / "geometry_output" / f"{slug}_generated.stl"
        filename = f"{slug}.stl"
        copy_asset(source, OUT / filename)
        vertices, _ = read_stl(source)
        _, _, size = bounds(vertices)
        models.append({
            "id": f"asset-{slug}", "name": name, "category": "mechanical", "family": family,
            "format": "stl", "url": f"/models/workshop/{filename}", "units": "mm", "upAxis": "Z",
            "dimensions": {"x": round(size[0], 4), "y": round(size[1], 4), "z": round(size[2], 4)},
            "description": description,
            "source": {"path": str(source.relative_to(ROOT)), "sha256": sha256(source),
                       "license": "Project-generated geometry", "licenseFile": None},
            "notes": "Project-generated reference mesh. Not manufacturing-certified; verify dimensions before use.",
            "visualOnly": True,
        })

    robot_specs = [
        ("kuka-iiwa", "KUKA LBR iiwa 7 R800", "robotics", "articulated-arm",
         ROOT / "codes" / "code 4" / "data" / "kuka_iiwa" / "model.urdf",
         ROOT / "codes" / "code 4" / "data" / "kuka_iiwa" / "license.txt", "BSD-3-Clause",
         "Seven-link KUKA LBR iiwa visual assembly converted from the vendored URDF/STL meshes."),
        ("husky", "Clearpath Husky UGV", "robotics", "mobile-robot",
         ROOT / "codes" / "code 4" / "data" / "husky" / "husky.urdf",
         ROOT / "codes" / "code 4" / "data" / "husky" / "license.txt", "BSD-3-Clause",
         "Four-wheel Clearpath Husky visual assembly converted from the vendored URDF/STL meshes."),
    ]
    for slug, name, category, family, urdf, license_path, license_name, description in robot_specs:
        filename = f"{slug}.glb"
        minimum, maximum, size, inputs = urdf_to_glb(urdf, OUT / filename, license_name)
        license_file = f"licenses/{slug}-LICENSE.txt"
        copy_asset(license_path, OUT / license_file)
        models.append({
            "id": f"asset-{slug}", "name": name, "category": category, "family": family,
            "format": "glb", "url": f"/models/workshop/{filename}", "units": "m", "upAxis": "Y",
            "dimensions": {"x": round(size[0], 5), "y": round(size[1], 5), "z": round(size[2], 5)},
            "bounds": {"min": [round(v, 5) for v in minimum], "max": [round(v, 5) for v in maximum]},
            "description": description,
            "source": {"path": str(urdf.relative_to(ROOT)), "sha256": sha256(urdf), "inputs": inputs,
                       "license": license_name, "licenseFile": license_file},
            "notes": "Visual geometry only. Joints, collision, inertia and controllers are not imported or validated.",
            "visualOnly": True,
        })

    robot_source = ROOT / "codes" / "three.js-dev" / "examples" / "models" / "gltf" / "RobotExpressive" / "RobotExpressive.glb"
    robot_readme = robot_source.with_name("README.md")
    copy_asset(robot_source, OUT / "robot-expressive.glb")
    copy_asset(robot_readme, OUT / "licenses" / "RobotExpressive-README.md")
    # Read glTF accessor bounds without decoding geometry.
    data = (OUT / "robot-expressive.glb").read_bytes()
    json_length = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20:20 + json_length])
    def node_matrix(node):
        if "matrix" in node:
            return tuple(node["matrix"])
        x, y, z, w = node.get("rotation", [0.0, 0.0, 0.0, 1.0])
        sx, sy, sz = node.get("scale", [1.0, 1.0, 1.0])
        tx, ty, tz = node.get("translation", [0.0, 0.0, 0.0])
        return (
            (1 - 2 * (y * y + z * z)) * sx, 2 * (x * y - z * w) * sy, 2 * (x * z + y * w) * sz, tx,
            2 * (x * y + z * w) * sx, (1 - 2 * (x * x + z * z)) * sy, 2 * (y * z - x * w) * sz, ty,
            2 * (x * z - y * w) * sx, 2 * (y * z + x * w) * sy, (1 - 2 * (x * x + y * y)) * sz, tz,
            0.0, 0.0, 0.0, 1.0,
        )

    mesh_min = [math.inf] * 3
    mesh_max = [-math.inf] * 3

    def visit_node(index, parent_matrix):
        nonlocal mesh_min, mesh_max
        node = gltf["nodes"][index]
        matrix = matmul(parent_matrix, node_matrix(node))
        if "mesh" in node:
            for primitive in gltf["meshes"][node["mesh"]].get("primitives", []):
                accessor = gltf["accessors"][primitive["attributes"]["POSITION"]]
                for corner in range(8):
                    point = (
                        accessor["max"][0] if corner & 1 else accessor["min"][0],
                        accessor["max"][1] if corner & 2 else accessor["min"][1],
                        accessor["max"][2] if corner & 4 else accessor["min"][2],
                    )
                    world = transform_point(matrix, point)
                    mesh_min = [min(mesh_min[i], world[i]) for i in range(3)]
                    mesh_max = [max(mesh_max[i], world[i]) for i in range(3)]
        for child in node.get("children", []):
            visit_node(child, matrix)

    for scene in gltf.get("scenes", []):
        for node in scene.get("nodes", []):
            visit_node(node, IDENTITY)
    size = [mesh_max[i] - mesh_min[i] for i in range(3)]
    models.append({
        "id": "asset-robot-expressive", "name": "Robot Expressive", "category": "reference", "family": "character",
        "format": "glb", "url": "/models/workshop/robot-expressive.glb", "units": "m", "upAxis": "Y",
        "dimensions": {"x": round(size[0], 5), "y": round(size[1], 5), "z": round(size[2], 5)},
        "description": "CC0 animated character robot by Tomás Laulhé, with morph-target modifications by Don McCurdy.",
        "source": {"path": str(robot_source.relative_to(ROOT)), "sha256": sha256(robot_source),
                   "license": "CC0-1.0", "licenseFile": "licenses/RobotExpressive-README.md"},
        "notes": "Reference/animation asset only; not an engineering robot model.",
        "visualOnly": True,
    })

    # The electronics subset has its own reproducible STEP converter because it
    # uses the app's OpenCascade WASM dependency rather than Python. Merge its
    # checked-in companion manifest so a normal workshop rebuild never drops it.
    kicad_manifest_path = OUT / "kicad-manifest.json"
    kicad_source = None
    if kicad_manifest_path.exists():
        kicad_source = json.loads(kicad_manifest_path.read_text())
        if kicad_source.get("schemaVersion") != 1:
            raise ValueError("Unsupported kicad-manifest.json schema")
        for model in kicad_source.get("models", []):
            if model.get("category") != "electronics":
                raise ValueError(f"Unexpected KiCad model category: {model.get('category')}")
            if not (OUT / Path(model["url"]).name).exists():
                raise FileNotFoundError(f"Missing KiCad asset {model['url']}; run build_kicad_models.mts")
            models.append(model)

    for model in models:
        model["sha256"] = sha256(OUT / Path(model["url"]).name)
    manifest = {
        "schemaVersion": 1,
        "generatedBy": (
            "scripts/build_workshop_models.py + scripts/build_kicad_models.mts"
            if kicad_source else "scripts/build_workshop_models.py"
        ),
        "sourceRevision": rev,
        "categories": {
            "mechanical": "Mechanical parts",
            "robotics": "Robotics",
            "electronics": "Electronics",
            "reference": "Reference & characters",
        } if kicad_source else {
            "mechanical": "Mechanical parts",
            "robotics": "Robotics",
            "reference": "Reference & characters",
        },
        "models": models,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    total = sum((OUT / Path(model["url"]).name).stat().st_size for model in models)
    print(f"Built {len(models)} models ({total / 1024 / 1024:.2f} MiB) from source revision {rev}")
    print(f"Output: {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
