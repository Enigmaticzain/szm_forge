"""Inspect small local asset samples without executing or opening remote references."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET

MAX_BYTES = 1024 * 1024


def inspect(path: Path) -> dict:
    with path.open("rb") as source:
        data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Sample must fit within the 1 MiB inspection budget.")
    text = data.decode("utf-8")
    result = {"file": path.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    if path.suffix == ".xml":
        if re.search(r"<!\s*(DOCTYPE|ENTITY)", text, re.I):
            raise ValueError("DTD and entity declarations are unsupported.")
        model = ET.fromstring(text)
        if model.tag != "mujoco":
            raise ValueError("Expected an MJCF root.")
        compiler = model.find("compiler")
        world = model.find("worldbody")
        if world is None:
            raise ValueError("Missing MJCF worldbody.")
        result.update({
            "format": "MJCF",
            "model": model.get("model"),
            "angle_units": compiler.get("angle") if compiler is not None else None,
            "joint_names": [node.get("name") for node in world.iter("joint")],
            "actuator_count": len(model.findall("./actuator/*")),
            "mass_values": [float(node.attrib["mass"]) for node in world.iter("inertial") if "mass" in node.attrib],
            "mesh_files": [node.get("file") for node in model.findall("./asset/mesh")],
            "collision_geom_count": sum(node.get("class") in {"collision", "eef_collision"} for node in world.iter("geom")),
        })
    elif path.suffix == ".obj":
        vertices = []
        faces = 0
        for line in text.splitlines():
            fields = line.split()
            if fields and fields[0] == "v":
                coordinates = tuple(map(float, fields[1:4]))
                if len(coordinates) != 3 or not all(map(math.isfinite, coordinates)):
                    raise ValueError("Invalid OBJ vertex.")
                vertices.append(coordinates)
            elif fields and fields[0] == "f":
                faces += 1
        result.update({"format": "OBJ", "vertices": len(vertices), "faces": faces,
                       "units": None, "bounds": [[min(axis), max(axis)] for axis in zip(*vertices)]})
    elif path.suffix == ".usda":
        if not text.startswith("#usda "):
            raise ValueError("Expected an ASCII USD layer.")
        scale = re.search(r"\bmetersPerUnit\s*=\s*([0-9.]+)", text)
        up = re.search(r'\bupAxis\s*=\s*"([XYZ])"', text)
        result.update({"format": "USDA", "meters_per_unit": float(scale[1]) if scale else None,
                       "up_axis": up[1] if up else None,
                       "asset_references": sorted(set(re.findall(r"@([^@\r\n]+)@", text))),
                       "mesh_definitions": len(re.findall(r'\bdef Mesh "', text)),
                       "physics_schema_mentions": sorted(set(re.findall(r'\bPhysics[A-Za-z]+', text)))})
    else:
        raise ValueError("Use MJCF .xml, Wavefront .obj or ASCII USD .usda.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    print(json.dumps([inspect(path) for path in args.files], indent=2))


if __name__ == "__main__":
    main()
