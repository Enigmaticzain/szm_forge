from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_runtime_manifest_includes_required_modules_and_excludes_training_or_test_outputs():
    result = subprocess.run(
        [sys.executable, "scripts/package_runtime_manifest.py", str(ROOT)],
        cwd=ROOT,
        check=True,
        text=True,
        capture_output=True,
    )
    paths = set(result.stdout.splitlines())
    required = {
        "webui/backend/server.js",
        "webui/backend/ecsInspector.js",
        "cad_kernel/__init__.py",
        "cad_kernel/constraints.py",
        "cad_kernel/sketch.py",
        "cad_service/main.py",
        "cad_service/documents.py",
        "ai_service/main.py",
        "machine_data/README.md",
        "machine_data/sample_cnc_mill.json",
        "machine_data/sample_cnc_mill_compact.json",
        "machine_data/sample_robot_arm.json",
        "assets/splash/szm_forge_logo.ppm",
    }
    assert required <= paths
    forbidden = {
        "machine_data/train.jsonl",
        "machine_data/val.jsonl",
        "machine_data/szm_unsloth_dataset.jsonl",
        "ai_service/test_geometry_engine.py",
        "cad_service/test_smoke.py",
        "ai_service/geometry_output/assembly.step",
        "ai_service/evidence/workspace/index.html",
        "webui/backend/data/state.json",
    }
    assert not (forbidden & paths)
    assert all("/tests/" not in f"/{path}" for path in paths)
    assert not any(path.endswith((".pyc", ".pt", ".pth", ".safetensors", ".onnx")) for path in paths)
