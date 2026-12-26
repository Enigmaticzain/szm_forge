#!/usr/bin/env python3
"""Replay 13.003 storage and separate-process checks on the combined product.

The worker's ``overlay_replay.py`` applies ``registration.patch`` to a copy of
its own base.  The combined product already contains that registration, so this
replay deliberately copies the combined sources without applying the patch a
second time.  Run from the repository root after ``npm ci`` in ``new ui``.
"""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / "docs" / "reports" / "13.003"


def copy_product(destination: Path) -> Path:
    ui = destination / "new ui"
    ui.mkdir(parents=True)
    shutil.copytree(ROOT / "new ui" / "src", ui / "src")
    for name in (
        "package.json", "package-lock.json", "tsconfig.json", "vite.config.ts",
        "vitest.config.ts", "build-identity.ts",
    ):
        shutil.copy2(ROOT / "new ui" / name, ui / name)
    modules = ROOT / "new ui" / "node_modules"
    if not (modules / ".bin" / "vitest").is_file():
        raise SystemError("Run npm ci in new ui before the combined replay")
    (ui / "node_modules").symlink_to(modules, target_is_directory=True)
    shutil.copytree(ROOT / "tests" / "fixtures", destination / "tests" / "fixtures")
    shutil.copytree(ROOT / "data" / "knowledge", destination / "data" / "knowledge")
    materials = destination / "webui" / "src" / "data" / "materials.json"
    materials.parent.mkdir(parents=True)
    shutil.copy2(ROOT / "webui" / "src" / "data" / "materials.json", materials)
    shutil.copytree(REPORT, destination / "docs" / "reports" / "13.003")
    for name in ("overlay.test.ts", "overlayProcess.test.ts"):
        shutil.copy2(REPORT / name, ui / "src" / "offline" / name)
    persistence = (ui / "src" / "offline" / "projectPersistence.ts").read_text()
    if "decodeAssetRefsProject(input.assetRefs)" not in persistence:
        raise SystemError("Combined assetRefs registration is missing; refusing a false replay")
    return ui


def run(ui: Path, *args: str, env: dict[str, str] | None = None) -> None:
    subprocess.run(
        [str(ui / "node_modules" / ".bin" / "vitest"), "run", "--maxWorkers=1",
         "--no-file-parallelism", *args],
        cwd=ui,
        env=env,
        check=True,
    )


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="szm-13b-asset-overlay-") as temporary:
        destination = Path(temporary)
        ui = copy_product(destination)
        run(ui, "src/offline/overlay.test.ts", "src/offline/projectPersistence.test.ts")
        raw = destination / "project.json"
        for mode in ("write", "read"):
            environment = os.environ.copy()
            environment["SZM_13003_RAW"] = str(raw)
            environment["SZM_13003_MODE"] = mode
            run(ui, "src/offline/overlayProcess.test.ts", env=environment)
        print("13B.001 combined asset overlay passed: storage + separate-process write/read")


if __name__ == "__main__":
    main()
