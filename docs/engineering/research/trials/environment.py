"""Check an existing isolated replay environment without importing third-party packages."""

from base64 import urlsafe_b64encode
from hashlib import file_digest, sha256
from importlib import metadata
import json
from pathlib import Path
import platform
import re
import sys

HERE = Path(__file__).resolve().parent


def normalize(name):
    return re.sub("[-_.]+", "-", name).lower()


def package(dist):
    """Verify installed package files against RECORD. Omit installer-generated scripts."""
    items = []
    root = dist.locate_file("").resolve()
    if not root.is_relative_to(Path(sys.prefix).resolve()):
        raise ValueError("expected a package in the isolated environment")
    for item in dist.files or ():
        if (
            item.parts[0] == ".."
            or item.suffix == ".pyc"
            or item.name in {"INSTALLER", "REQUESTED", "RECORD"}
        ):
            continue
        path = dist.locate_file(item).resolve()
        if not path.is_relative_to(root) or not item.hash or item.hash.mode != "sha256":
            raise ValueError(f"unverified member {item}")
        with path.open("rb") as f:
            digest = file_digest(f, "sha256")
        if urlsafe_b64encode(digest.digest()).decode().rstrip("=") != item.hash.value:
            raise ValueError(f"changed member {item}")
        items.append([str(item), digest.hexdigest()])
    if not items:
        raise ValueError(f"no verified files for {dist.name}")
    return dict(
        version=dist.version,
        members=len(items),
        manifest_sha256=sha256(json.dumps(sorted(items)).encode()).hexdigest(),
    )


def snapshot():
    if sys.prefix == sys.base_prefix:
        raise ValueError("use the isolated replay environment")
    packages = {}
    for dist in metadata.distributions():
        key = normalize(dist.name)
        if key == "pip":
            continue
        if key in packages:
            raise ValueError(f"duplicate package {key}")
        packages[key] = package(dist)
    for line in (HERE.parent / "requirements.txt").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            name, version = line.split("==")
            if packages[normalize(name)]["version"] != version:
                raise ValueError("changed direct dependency " + name)
    return dict(
        python=platform.python_version(),
        system=platform.system(),
        machine=platform.machine(),
        packages=packages,
    )


if __name__ == "__main__":
    result = snapshot()
    if sys.argv[1:] == ["--check"]:
        if result != json.loads((HERE / "environment.json").read_text()):
            raise ValueError("environment differs from reviewed snapshot")
        print(len(result["packages"]), "package manifests matched")
    elif not sys.argv[1:]:
        print(json.dumps(result, sort_keys=True, indent=2))
    else:
        raise SystemExit("usage: environment.py [--check]")
