"""12.003: optional external-engine capability probe.

The probe must report gmsh/ccx/ngspice availability without ever raising,
so the base editor keeps working when the optional profile is absent.
Run: python3 -B -m pytest -q tests/test_external_engine_capabilities.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ai_service"))

from solvers.registry import external_engine_capabilities  # noqa: E402


class _Proc:
    def __init__(self, out):
        self.stdout = out
        self.stderr = ""


def _runner(mapping):
    def run(args, **_kwargs):
        return _Proc(mapping[Path(args[0]).name])

    return run


class ExternalEngineCapabilityTests(unittest.TestCase):
    def test_present_engines_report_versions(self):
        caps = external_engine_capabilities(
            which=lambda n: f"/usr/bin/{n}",
            runner=_runner({"gmsh": "4.15.0", "ccx": "CalculiX 2.21", "ngspice": "ngspice 42"}),
        )
        self.assertEqual(
            caps["gmsh"],
            {"available": True, "executable": "/usr/bin/gmsh", "version": "4.15.0"},
        )
        self.assertEqual(caps["ccx"]["version"], "CalculiX 2.21")
        self.assertTrue(all(v["available"] for v in caps.values()))

    def test_missing_engines_are_unavailable_not_errors(self):
        caps = external_engine_capabilities(which=lambda _n: None)
        self.assertEqual(set(caps), {"gmsh", "ccx", "ngspice"})
        self.assertTrue(
            all(v["available"] is False and v["version"] is None for v in caps.values())
        )

    def test_unresponsive_binary_degrades_to_no_version(self):
        def boom(args, **_kwargs):
            raise OSError("cannot exec")

        caps = external_engine_capabilities(which=lambda _n: "/bin/x", runner=boom)
        self.assertTrue(
            all(v["available"] is True and v["version"] is None for v in caps.values())
        )


if __name__ == "__main__":
    unittest.main()
