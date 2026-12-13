#!/usr/bin/env python3
"""Emit the reviewed, Git-tracked runtime inputs for the portable bundle.

Generated assets (the two built frontends, Node production modules, launchers,
identity and checksums) are staged separately by package_bundle.sh. This list
intentionally excludes test scratch, caches, training records, generated
geometry and user state.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd().resolve()

REQUIRED = {
    "webui/backend/server.js",
    "webui/backend/ecsInspector.js",
    "webui/backend/package.json",
    "webui/backend/package-lock.json",
    "cad_service/__init__.py",
    "cad_service/main.py",
    "cad_service/requirements.txt",
    "cad_kernel/__init__.py",
    "cad_kernel/constraints.py",
    "cad_kernel/errors.py",
    "cad_kernel/sketch.py",
    "ai_service/__init__.py",
    "ai_service/main.py",
    "ai_service/requirements/base.txt",
    "machine_data/sample_cnc_mill.json",
    "machine_data/sample_cnc_mill_compact.json",
    "machine_data/sample_robot_arm.json",
    "machine_data/README.md",
}


def include(path: str) -> bool:
    parts = Path(path).parts
    name = parts[-1]
    suffix = Path(name).suffix.lower()

    if path.startswith("cad_kernel/"):
        return suffix == ".py"
    if path.startswith("cad_service/"):
        if any(part in {"tests", "__pycache__"} for part in parts) or name.startswith("test_"):
            return False
        return suffix == ".py" or path in {
            "cad_service/README.md",
            "cad_service/RUNTIME.md",
            "cad_service/requirements.txt",
        }
    if path.startswith("ai_service/"):
        if any(part in {"tests", "geometry_output", "__pycache__"} for part in parts):
            return False
        if name.startswith("test_") or suffix in {".pyc", ".jsonl", ".pt", ".pth", ".safetensors", ".onnx"}:
            return False
        if path == "ai_service/evidence/workspace/index.html" or path == "ai_service/static/viz_smoke_test.html":
            return False
        return suffix == ".py" or path in {
            "ai_service/requirements/base.txt",
            "ai_service/data/virtual_workshop_catalog.json",
            "ai_service/data/virtual_workshop_profiles.json",
        }
    if path.startswith("data/knowledge/"):
        return suffix == ".json"
    if path.startswith("assets/"):
        return True
    if path.startswith("config/"):
        return suffix in {".json", ".toml", ".yaml", ".yml"}
    if path.startswith("machine_data/"):
        return path in {
            "machine_data/README.md",
            "machine_data/sample_cnc_mill.json",
            "machine_data/sample_cnc_mill_compact.json",
            "machine_data/sample_robot_arm.json",
        }
    if path in {
        "webui/backend/server.js",
        "webui/backend/ecsInspector.js",
        "webui/backend/package.json",
        "webui/backend/package-lock.json",
    }:
        return True
    return False


result = subprocess.run(
    ["git", "-C", str(ROOT), "ls-files", "-z"],
    check=True,
    stdout=subprocess.PIPE,
)
tracked = [item.decode("utf-8") for item in result.stdout.split(b"\0") if item]
files = sorted(path for path in tracked if include(path))
missing = sorted(REQUIRED.difference(files))
if missing:
    raise SystemExit("Required runtime inputs are not tracked/included: " + ", ".join(missing))
missing_on_disk = sorted(path for path in files if not (ROOT / path).is_file())
if missing_on_disk:
    raise SystemExit("Runtime inputs are missing from this checkout: " + ", ".join(missing_on_disk))

for path in files:
    print(path)
