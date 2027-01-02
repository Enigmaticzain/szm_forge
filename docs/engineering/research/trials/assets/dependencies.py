"""Bounded metadata checks for two fixed supplier records. No scene, archive or mesh loading."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
import json
import re
from urllib.request import Request, build_opener
import xml.etree.ElementTree as ET

from ... import register as reg, verify_links

PANDA = "google-deepmind/mujoco_menagerie"
PANDA_PIN = "c78175e250ba36b0c131b8886bdce64eb77bb22a"
MATERIALS = "NVIDIA-Omniverse/PhysicalAI-SimReady-Materials"
MATERIALS_PIN = "8f80fbd1e5e2fe1d861a1a7589748341f216d17d"
RELEASE = 338313360
REPORT = "trials/assets/dependencies.json"
check = reg.check

# The only permitted file reads are these five previously inspected text objects.
TEXT = {
    "panda.xml": (
        14386,
        "c047a49f3c770ff2393e2a74f7e0fbd9d99080a305407254f8ff53ac053cde3b",
    ),
    "README.md": (
        2908,
        "e12684556d0154bdf2a9e77e7009ed680cd06ca89904f9e6303050f9fe59300c",
    ),
    "LICENSE": (
        10173,
        "a6cba85bc92e0cff7a450b1d873c0eaa2e9fc96bf472df0247a26bec77bf3ff9",
    ),
    "materials": (
        9648,
        "f65c96bd46d7a08e4d69ab47b7c4045dd2f5b982f96b4c8ba99d1abfdba76d2e",
    ),
    "terms": (1090, "18f74283f08ff1ed39a9c46dbe2622146d45f771023c3dbd9c631bb058e1421b"),
}


def pinned(name, raw):
    check((len(raw), sha256(raw).hexdigest()) == TEXT[name], name + " content drift")
    return raw


def api(path):
    request = Request(
        "https://api.github.com/repos/" + path,
        headers={"User-Agent": "Forge-Research/1"},
    )
    with build_opener(verify_links.NoRedirect).open(request, timeout=15) as response:
        raw = response.read(256001)
        check(response.status == 200 and len(raw) <= 256000, "metadata budget")
    return json.loads(raw, object_pairs_hook=reg.catalog.unique)


def tensor(diagonal, products):
    """Check positive principal moments and strict triangle inequalities for a volume."""
    x, y, z = diagonal
    a, b, c = products  # MJCF order xy, xz, yz
    check(all(v.is_finite() for v in (x, y, z, a, b, c)), "nonfinite inertia")

    def positive(i, j, k, u, v, w):
        det = i * j * k + 2 * u * v * w - i * w * w - j * v * v - k * u * u
        return i > 0 and i * j > u * u and det > 0

    check(positive(x, y, z, a, b, c), "indefinite inertia")
    half = (x + y + z) / 2
    check(
        positive(half - x, half - y, half - z, -a, -b, -c),
        "impossible principal moments",
    )


def panda(raw, listing, readme):
    # Verify exact bytes first. This is not a general MJCF or user XML reader.
    root = ET.fromstring(pinned("panda.xml", raw))
    check(
        b"between `link7` and `link8`" in pinned("README.md", readme),
        "documented exclusion",
    )
    compiler = root.find("compiler")
    check(
        compiler.get("meshdir") == "assets" and compiler.get("angle") == "radian",
        "units",
    )
    check(
        not root.findall(".//include") and not root.findall(".//plugin"),
        "external input",
    )
    assets = {}
    for row in listing:
        name = row["name"]
        check(
            re.fullmatch(r"[a-z0-9_]+\.(?:obj|stl)", name)
            and row["path"] == "franka_emika_panda/assets/" + name
            and row["type"] == "file"
            and name not in assets
            and reg.SHA.fullmatch(row["sha"])
            and type(row["size"]) is int
            and row["size"] > 0,
            "mesh metadata",
        )
        assets[name] = dict(blob=row["sha"], bytes=row["size"])
    names = {}
    for node in root.findall("./asset/mesh"):
        path = node.attrib["file"]
        key = node.get("name", path.rsplit(".", 1)[0])
        check(path in assets and key not in names, "unresolved mesh " + path)
        names[key] = path
    check(
        len(names) == len(assets) and set(names.values()) == assets.keys(),
        "unmatched listing",
    )
    roles = defaultdict(set)
    for node in root.findall(".//geom[@mesh]"):
        key, role = node.attrib["mesh"], node.attrib["class"]
        check(key in names and role in {"visual", "collision"}, "geometry reference")
        roles[names[key]].add(role)
    check(roles.keys() == assets.keys(), "unused mesh")
    for path, values in roles.items():
        assets[path]["roles"] = sorted(values)
    masses = {}
    for body in root.findall(".//body"):
        inertia = body.find("inertial")
        mass = Decimal(inertia.attrib["mass"])
        check(
            mass.is_finite() and mass > 0 and body.attrib["name"] not in masses,
            "body mass",
        )
        masses[body.attrib["name"]] = str(mass)
        if "fullinertia" in inertia.attrib:
            values = list(map(Decimal, inertia.attrib["fullinertia"].split()))
            tensor(values[:3], values[3:])
        else:
            tensor(
                list(map(Decimal, inertia.attrib["diaginertia"].split())),
                [Decimal(0)] * 3,
            )
    excluded = [
        [x.attrib["body1"], x.attrib["body2"]]
        for x in root.findall("./contact/exclude")
    ]
    check(
        excluded == [["link0", "link1"]] and "link8" not in masses,
        "review exclusion conflict",
    )
    defaults = {
        n.attrib["class"]: n.find("joint") for n in root.findall(".//default[@class]")
    }
    ranges = {}
    for joint in root.findall("./worldbody//joint"):
        base = defaults[joint.get("class", "panda")]
        limits = joint.get("range", base.get("range"))
        kind = joint.get("type", base.get("type", "hinge"))
        ranges[joint.attrib["name"]] = dict(
            limits=limits, units="m" if kind == "slide" else "rad"
        )
    return dict(
        pin=PANDA_PIN,
        meshes=assets,
        mass_kg=masses,
        joint_ranges=ranges,
        readme_exclusion=["link7", "link8"],
        xml_exclusions=excluded,
    )


def materials(raw, tag, release):
    text = pinned("materials", raw).decode()
    check(
        tag["sha"] == MATERIALS_PIN
        and release["id"] == RELEASE
        and release["tag_name"] == "v0.2.0"
        and not release["draft"]
        and not release["prerelease"],
        "release identity",
    )
    counts = {
        k: int(n) for k, n in re.findall(r"^\| ([A-Za-z]+) \| (\d+) \|$", text, re.M)
    }
    check(len(counts) == 15 and sum(counts.values()) == 1705, "category count")
    expected = {name + ".zip" for name in counts} | {"Leather.z01"}
    files = {}
    for row in release["assets"]:
        name = row["name"]
        check(
            name in expected
            and name not in files
            and row["state"] == "uploaded"
            and type(row["size"]) is int
            and row["size"] > 0
            and type(row["id"]) is int
            and row["id"] > 0
            and re.fullmatch("sha256:[0-9a-f]{64}", row.get("digest") or ""),
            "archive metadata",
        )
        files[name] = dict(
            asset_id=row["id"], bytes=row["size"], provider_digest=row["digest"]
        )
    check(
        set(files) == expected
        and len({f["asset_id"] for f in files.values()}) == len(files),
        "archive parts",
    )
    return dict(
        pin=MATERIALS_PIN,
        tag=release["tag_name"],
        release_id=RELEASE,
        categories=counts,
        archives=files,
    )


def refresh():
    def read(path):
        return verify_links.fetch("/" + path)

    base = f"{PANDA}/{PANDA_PIN}/franka_emika_panda/"
    source = f"{MATERIALS}/{MATERIALS_PIN}/"
    pinned("LICENSE", read(base + "LICENSE"))
    pinned("terms", read(source + "LICENSE.md"))
    return {
        "DAT-0004": panda(
            read(base + "panda.xml"),
            api(f"{PANDA}/contents/franka_emika_panda/assets?ref={PANDA_PIN}"),
            read(base + "README.md"),
        ),
        "DAT-0020": materials(
            read(source + "README.md"),
            api(f"{MATERIALS}/commits/v0.2.0"),
            api(f"{MATERIALS}/releases/{RELEASE}"),
        ),
    }


def summary(report):
    robot, shader = report["DAT-0004"], report["DAT-0020"]
    files = robot["meshes"]
    roles = Counter(role for f in files.values() for role in f["roles"])
    mass = sum(map(Decimal, robot["mass_kg"].values()))
    return dict(
        meshes=len(files),
        bytes_listed=sum(f["bytes"] for f in files.values()),
        roles=dict(roles),
        bodies=len(robot["mass_kg"]),
        mass_kg=str(mass),
        joints=len(robot["joint_ranges"]),
        materials=sum(shader["categories"].values()),
        archives=len(shader["archives"]),
        release_bytes=sum(f["bytes"] for f in shader["archives"].values()),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh", action="store_true", help="check pinned public metadata only"
    )
    expected = reg.read(REPORT)
    if parser.parse_args().refresh:
        check(
            expected == refresh(),
            "supplier metadata drift, retain the reviewed evidence",
        )
    print(json.dumps(summary(expected), indent=2))
