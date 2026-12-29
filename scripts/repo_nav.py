#!/usr/bin/env python3
"""Read-only, bounded repository navigation for humans and agents."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys

# Entry points and bounded search roots, aligned with docs/development/REPOSITORY_MAP.md.
AREAS = {
    "desktop": ("src/main.cpp", "src/Core", "src/WebViewer", "src/UI"),
    "project": ("new ui/src/ModernApp.tsx", "new ui/src/store", "new ui/src/offline", "cad_service/documents.py", "src/WebAPI"),
    "ui": ("new ui/src", "new ui/tests"),
    "cad": ("cad_service", "ai_service/cad_kernel.py", "ai_service/cad_mesher.py", "src/CAD", "src/Geometry"),
    "assembly": ("src/Assembly", "src/Workshop3D", "new ui/src/workshop", "cad_service/assembly_report.py"),
    "physics": ("ai_service/solvers", "src/FEA", "src/Physics", "src/Simulation", "src/Thermal"),
    "domains": ("ai_service/mechanical_endpoints.py", "ai_service/electrical_endpoints.py", "ai_service/chemistry_endpoints.py", "ai_service/materials_db.py", "src/Mechanical", "src/Electrical", "src/Chemistry", "src/Materials"),
    "ai": ("ai_service/main.py", "ai_service/ai", "ai_service/agentic_system.py", "ai_service/tool_registry.py", "src/AI"),
    "twin": ("src/DigitalTwin", "ai_service/robotics_engine.py", "ai_service/telemetry_ws.py", "ai_service/iot_bridge.py"),
    "workshop": ("new ui/src/workshop", "ai_service/virtual_workshop_engine.py", "src/Workshop3D"),
    "dashboard": ("webui/src", "webui/backend", "webui/tests"),
    "api": ("src/WebAPI", "ai_service/main.py", "ai_service/routes", "ai_service/external_engine_bridge.py", "cad_service/main.py"),
    "tests": ("tests", "ai_service/tests", "new ui/tests", "webui/tests"),
    "tooling": ("scripts", ".github/workflows", "docs/development/REPOSITORY_MAP.md"),
    "website": ("webui/website/src", "webui/website/package.json"),
}
EXCLUDED = ("node_modules", "__pycache__", ".venv", "dist", "build", "generated", "fixtures", "vendor")
EXCLUDE_SPECS = tuple(f":(exclude,glob)**/{part}/**" for part in EXCLUDED)


def git(*args, allowed=(0,), cwd=None):
    result = subprocess.run(["git", *args], capture_output=True, text=True, cwd=cwd,
                            encoding="utf-8", errors="replace", timeout=30)
    if result.returncode not in allowed:
        raise RuntimeError(result.stderr.strip() or f"git exited {result.returncode}")
    return result.stdout


def navigate(area, ref, query, limit):
    root = git("rev-parse", "--show-toplevel").rstrip("\n")
    sha = git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}", cwd=root).strip()
    # Use the committed tree, not the current directory or untracked artifacts.
    roots = AREAS[area]
    # Resolve each path in the requested tree, including sparse checkouts.
    found, missing = [], []
    for path in roots:
        try:
            git("cat-file", "-e", f"{sha}:{path}", cwd=root)
            found.append(path)
        except RuntimeError:
            missing.append(path)
    result = {"revision": sha, "area": area, "entry_points": found, "missing_paths": missing,
              "map": "docs/development/REPOSITORY_MAP.md", "matches": [], "truncated": False}
    if query is not None and found:
        # Literal search, committed text only, paths only. No whole-repo fallback.
        paths = git("-c", "grep.threads=2", "grep", "--full-name", "-I", "-l", "-z", "-i", "-F", "-e", query,
                    sha, "--", *found, *EXCLUDE_SPECS, allowed=(0, 1), cwd=root)
        matches = sorted({p.removeprefix(sha + ":") for p in paths.split("\0") if p})
        result["matches"] = matches[:limit]
        result["truncated"] = len(matches) > limit
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--list", action="store_true", help="show supported areas")
    group.add_argument("--area", choices=sorted(AREAS), help="select the affected subsystem")
    parser.add_argument("--ref", default="HEAD", help="local commit/ref to inspect; default HEAD")
    parser.add_argument("--query", help="optional literal text or symbol within this area")
    parser.add_argument("--limit", type=int, default=20, help="maximum matching filenames (1–100)")
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 100 or args.query == "":
        parser.error("limit must be 1–100 and query must not be empty")
    try:
        if args.list:
            result = {"areas": sorted(AREAS)}
        else:
            result = navigate(args.area, args.ref, args.query, args.limit)
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 0
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"Navigation failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
