from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "prune_node_runtime.py"


def test_node_runtime_pruner_keeps_runtime_and_license_but_removes_test_and_type_artifacts(tmp_path: Path):
    package = tmp_path / "webui/backend/node_modules/runtime-dep"
    (package / "lib").mkdir(parents=True)
    (package / "test").mkdir()
    (package / "__tests__").mkdir()
    (package / "docs").mkdir()
    (package / "types").mkdir()
    (package / "lib/index.js").write_text("module.exports = 1;\n", encoding="utf-8")
    (package / "lib/index.js.map").write_text("{}\n", encoding="utf-8")
    (package / "package.json").write_text('{"main":"lib/index.js"}\n', encoding="utf-8")
    (package / "LICENSE.txt").write_text("MIT notice\n", encoding="utf-8")
    (package / "test/index.js").write_text("fixture\n", encoding="utf-8")
    (package / "__tests__/unit.js").write_text("fixture\n", encoding="utf-8")
    (package / "docs/README.md").write_text("documentation\n", encoding="utf-8")
    (package / "types/index.d.ts").write_text("export {};\n", encoding="utf-8")
    (tmp_path / "webui/backend/node_modules/.package-lock.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "webui/backend/node_modules/.bin").mkdir()

    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "Pruned npm development artifacts" in result.stdout
    assert (package / "lib/index.js").is_file()
    assert not (package / "lib/index.js.map").exists()
    assert (package / "package.json").is_file()
    assert (package / "LICENSE.txt").is_file()
    assert not (package / "test").exists()
    assert not (package / "__tests__").exists()
    assert not (package / "docs").exists()
    assert not (package / "types/index.d.ts").exists()
    assert not (tmp_path / "webui/backend/node_modules/.package-lock.json").exists()
    assert not (tmp_path / "webui/backend/node_modules/.bin").exists()
