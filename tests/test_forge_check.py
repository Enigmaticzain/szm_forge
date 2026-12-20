"""Offline checks for the browser report reader and process boundary."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("gate", Path(__file__).resolve().parents[1] / "scripts/forge_check.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def fixture():
    return dict(errors=[], suites=[dict(specs=[
        dict(title=title, file="open-example.spec.ts", tests=[
            dict(projectName="chromium", expectedStatus="passed", status="expected",
                 results=[dict(status="passed")])]) for title in gate.CASES])])


class Check(unittest.TestCase):
    def test_complete(self):
        gate.verify(fixture())

    def test_fail_closed(self):
        for key, value in [("status", "flaky"), ("expectedStatus", "failed"),
                           ("projectName", "webkit"), ("results", []),
                           ("results", [{"status": "failed"}, {"status": "passed"}]),
                           *[("results", [{"status": s}]) for s in
                             ("skipped", "timedOut", "failed", "interrupted")]]:
            report = fixture()
            report["suites"][0]["specs"][0]["tests"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                gate.verify(report)

    def test_inventory(self):
        report = fixture()
        a, b = report["suites"][0]["specs"]
        for cases in ([], [a], [a, a], [a, b, b], [a, dict(b, file="other.ts")]):
            with self.assertRaises(ValueError):
                gate.verify(dict(errors=[], suites=[dict(specs=cases)]))
        with self.assertRaises(ValueError):
            gate.verify(dict(report, errors=["server failed"]))

    def test_process(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"SZM_PLAYWRIGHT_BASE_URL": "remote"}):
            out = Path(tmp)
            code = gate.run(out, out, ["python3", "-c",
                "import os; assert 'SZM_PLAYWRIGHT_BASE_URL' not in os.environ; print('{}')"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads((out / "report.json").read_text()), {})
            self.assertEqual(gate.run(out, out, ["python3", "-c", "exit(3)"]), 3)


if __name__ == "__main__":
    unittest.main()
