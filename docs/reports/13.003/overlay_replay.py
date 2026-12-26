#!/usr/bin/env python3
"""Replay the proposed 13.003 project-codec registration in a disposable copy.

Run from the product root after `npm ci` in `new ui`::

    python3 -B docs/reports/13.003/overlay_replay.py

The repository's shared projectPersistence.ts is never edited.  The script
copies the product sources and owned fixtures to a temporary directory, applies
registration.patch there, and runs the normal storage tests plus a write/read
pair in separate Vitest processes.
"""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / "docs" / "reports" / "13.003"


def copy_product(destination: Path) -> None:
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
        raise SystemError("Run npm ci in new ui before the overlay replay")
    (ui / "node_modules").symlink_to(modules, target_is_directory=True)
    shutil.copytree(ROOT / "tests" / "fixtures", destination / "tests" / "fixtures")
    shutil.copytree(REPORT, destination / "docs" / "reports" / "13.003")
    for name in ("overlay.test.ts", "overlayProcess.test.ts"):
        shutil.copy2(REPORT / name, ui / "src" / "offline" / name)


def run(ui: Path, *args: str, env: dict[str, str] | None = None) -> None:
    subprocess.run(
        [str(ui / "node_modules" / ".bin" / "vitest"), "run", "--maxWorkers=1",
         "--no-file-parallelism", *args],
        cwd=ui,
        env=env,
        check=True,
    )


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="szm-13003-overlay-") as temporary:
        destination = Path(temporary)
        copy_product(destination)
        subprocess.run(
            ["git", "apply", str(destination / "docs" / "reports" / "13.003" / "registration.patch")],
            cwd=destination,
            check=True,
        )
        ui = destination / "new ui"
        run(ui, "src/offline/overlay.test.ts", "src/offline/projectPersistence.test.ts")
        raw = destination / "project.json"
        for mode in ("write", "read"):
            environment = os.environ.copy()
            environment["SZM_13003_RAW"] = str(raw)
            environment["SZM_13003_MODE"] = mode
            run(ui, "src/offline/overlayProcess.test.ts", env=environment)
        print("13.003 overlay replay passed: storage + separate-process write/read")


if __name__ == "__main__":
    main()
