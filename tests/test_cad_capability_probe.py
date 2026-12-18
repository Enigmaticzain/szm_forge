"""Negative controls for the exact CAD capability probe (assignment 004).

The probe must not report exact-kernel or STEP capability unless the measured
10 mm reference cube actually matches. A wrong-size solid, a failed or empty
write and a STEP file without a shape are all rejected.
"""
import os
import types
import unittest

from cad_service import capability
from cad_service.capability import evaluate_probe_cube

try:  # exact kernel is optional; the pure gating tests always run
    import cadquery as cq  # type: ignore
except Exception:  # noqa: BLE001
    cq = None


class ProbeGatingTests(unittest.TestCase):
    def test_reference_cube_passes(self):
        self.assertEqual(evaluate_probe_cube(1000.0, (10.0, 10.0, 10.0)), [])

    def test_five_millimetre_cube_rejected(self):
        problems = evaluate_probe_cube(125.0, (5.0, 5.0, 5.0))
        self.assertTrue(any("volume" in p for p in problems))
        self.assertTrue(any("x extent" in p for p in problems))

    def test_missing_shape_rejected(self):
        self.assertTrue(evaluate_probe_cube(0.0, None))
        self.assertTrue(evaluate_probe_cube(None, None))
        self.assertTrue(evaluate_probe_cube(float("nan"), None))

    def test_tolerance_is_tight(self):
        # 0.01 % volume error is far outside an exact B-Rep's agreement.
        self.assertTrue(evaluate_probe_cube(1000.1, None))


def _scaled_cq(scale: float):
    """A cadquery facade whose box() silently builds a scaled cube."""

    class _Workplane:
        def __init__(self, plane="XY"):
            self._wp = cq.Workplane(plane)

        def box(self, x, y, z):
            return self._wp.box(x * scale, y * scale, z * scale)

    return types.SimpleNamespace(Workplane=_Workplane, exporters=cq.exporters)


@unittest.skipIf(cq is None, "exact OpenCascade kernel not available in this runtime")
class ExactProbeFaultInjectionTests(unittest.TestCase):
    def test_real_kernel_passes(self):
        self.assertTrue(capability._probe_exact_cube(cq)["ok"])
        self.assertTrue(capability._probe_step_round_trip(cq)["ok"])

    def test_probe_rejects_five_millimetre_cube_for_ten_millimetre_request(self):
        result = capability._probe_exact_cube(_scaled_cq(0.5))
        self.assertFalse(result["ok"])
        self.assertAlmostEqual(result["volume_mm3"], 125.0, places=6)

    def test_step_round_trip_rejects_wrong_size_file(self):
        result = capability._probe_step_round_trip(_scaled_cq(0.5))
        self.assertFalse(result["ok"])
        self.assertAlmostEqual(result["reopened_volume_mm3"], 125.0, places=6)

    def test_step_round_trip_rejects_failed_write(self):
        def failed_export(_shape, path, exportType=None):  # noqa: N803
            open(path, "wb").close()

        module = types.SimpleNamespace(Workplane=cq.Workplane,
                                       exporters=types.SimpleNamespace(export=failed_export))
        result = capability._probe_step_round_trip(module)
        self.assertFalse(result["ok"])
        self.assertIn("empty", result["error"])

    def test_step_round_trip_rejects_file_without_shape(self):
        def shapeless_export(_shape, path, exportType=None):  # noqa: N803
            with open(path, "w", encoding="ascii") as fh:
                fh.write(
                    "ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION((''),'2;1');\n"
                    "FILE_NAME('empty.step','',(''),(''),'','','');\n"
                    "FILE_SCHEMA(('AUTOMOTIVE_DESIGN'));\nENDSEC;\nDATA;\nENDSEC;\n"
                    "END-ISO-10303-21;\n"
                )

        module = types.SimpleNamespace(Workplane=cq.Workplane,
                                       exporters=types.SimpleNamespace(export=shapeless_export))
        result = capability._probe_step_round_trip(module)
        self.assertFalse(result["ok"])

    def test_aggregate_reports_unavailable_when_probe_fails(self):
        original = capability._probe_exact_cube
        try:
            capability._probe_exact_cube = lambda _m: original(_scaled_cq(0.5))
            report = capability.collect_capabilities()
        finally:
            capability._probe_exact_cube = original
        self.assertFalse(report["exact_kernel"]["available"])


if __name__ == "__main__":
    unittest.main()
