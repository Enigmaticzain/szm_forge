#!/usr/bin/env python3
"""Remove only non-runtime development artifacts from npm's production tree.

The locked production dependency graph is installed first. JavaScript modules,
package metadata, native/runtime assets and third-party license notices remain;
fixtures, tests, type declarations, source maps and documentation do not ship.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd().resolve()
NODE_MODULES = ROOT / "webui" / "backend" / "node_modules"
if not NODE_MODULES.is_dir():
    raise SystemExit(f"Production Node dependency tree not found: {NODE_MODULES}")

DROP_DIRS = {
    ".bin", ".github", ".nyc_output", "__fixtures__", "__mocks__", "__tests__",
    "bench", "benchmark", "benchmarks", "coverage", "docs", "example", "examples",
    "fixture", "fixtures", "test", "tests",
}
DROP_SUFFIXES = {".cts", ".d.cts", ".d.mts", ".d.ts", ".flow", ".map", ".mts", ".ts", ".tsx"}
DROP_DOC_PREFIXES = ("README", "CHANGELOG", "CHANGES", "HISTORY", "CONTRIBUTING", "CODE_OF_CONDUCT")
KEEP_NOTICE_PREFIXES = ("LICENSE", "NOTICE", "COPYING", "PATENTS")

removed_files = 0
removed_dirs = 0
for current, dirnames, filenames in __import__("os").walk(NODE_MODULES, topdown=True):
    current_path = Path(current)
    kept_dirs = []
    for directory in dirnames:
        path = current_path / directory
        if directory.lower() in DROP_DIRS or (current_path == NODE_MODULES and directory == "@types"):
            if path.is_symlink():
                path.unlink()
            else:
                shutil.rmtree(path, ignore_errors=False)
            removed_dirs += 1
        else:
            kept_dirs.append(directory)
    dirnames[:] = kept_dirs

    for filename in filenames:
        path = current_path / filename
        lower = filename.lower()
        suffixes = Path(filename).suffixes
        suffix = "".join(suffixes[-2:]).lower() if len(suffixes) >= 2 else Path(filename).suffix.lower()
        is_notice = filename.upper().startswith(KEEP_NOTICE_PREFIXES)
        is_doc = filename.upper().startswith(DROP_DOC_PREFIXES) and not is_notice
        if path == NODE_MODULES / ".package-lock.json" or suffix in DROP_SUFFIXES or is_doc:
            path.unlink()
            removed_files += 1

print(f"Pruned npm development artifacts: {removed_dirs} directories, {removed_files} files")
