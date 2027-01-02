"""Use Python 3.12 -ISB with this script from a reviewed control checkout."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from docs.engineering.research import brief_skills as routing
from scripts import annual


def cold(track):
    # Empty cwd, profile and caches, no user site, no product on sys.path.
    with TemporaryDirectory() as tmp:
        env = {k: os.environ[k] for k in ("PATH", "SystemRoot") if k in os.environ}
        env.update(HOME=tmp, TMPDIR=tmp, XDG_CACHE_HOME=tmp, HF_HOME=tmp,
                   HF_HUB_OFFLINE="1", GIT_ALLOW_PROTOCOL="none", PYTHONNOUSERSITE="1")
        return subprocess.run([sys.executable, "-ISB", str(Path(__file__).resolve()),
                               "--track", track], cwd=tmp, env=env, timeout=30).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--id", help="Core worker ID, or case with --phase")
    mode.add_argument("--track", choices=sorted(annual.SPECIALIST))
    mode.add_argument("--check", action="store_true", help="audit, nine cold controls and owned build")
    mode.add_argument("--owned", action="store_true", help="only the synthetic build in identity.py")
    parser.add_argument("--phase", type=int, choices=range(1, 11))
    args = parser.parse_args()
    if args.phase and not args.id:
        parser.error("Use --phase only with a case")
    if args.id:
        for row in routing.core():
            if ((row["requirement"], row["phase"]) == (args.id, args.phase)
                    or (not args.phase and row["id"] == args.id)):
                result = routing.advise(row)
                print(json.dumps(result, ensure_ascii=False, indent=2))
                return int(result["status"] == "hold")
        parser.error("Use a core worker ID or a case with --phase. Gates and monthly reviews are excluded.")
    if args.track:
        try:
            from docs.engineering.research.brief_skills.examples import Exercise
            suite = unittest.TestSuite([Exercise("test_" + args.track)])
            result = unittest.TextTestRunner().run(suite)
            if result.wasSuccessful() and result.testsRun == 1 and not result.skipped:
                return 0
        except ImportError as exc:
            print(f"Missing control dependency {exc.name}")
        print("Partial. Follow the manual control in forge-" + args.track + " and record the unavailable step.")
        return 1
    failed = []
    if args.check:
        from docs.engineering.research.brief_skills import test_routes
        suite = unittest.defaultTestLoader.loadTestsFromModule(test_routes)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        if not result.wasSuccessful() or result.skipped or not result.testsRun:
            failed.append("routes")
        for track in annual.SPECIALIST:
            print("Cold start", track, flush=True)
            if cold(track):
                failed.append(track)
    from docs.engineering.research.brief_skills import identity
    try:
        identity.exercise()
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(exc)
        failed.append("owned build")
    if failed:
        print("Partial. Revisit", ", ".join(failed))
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
