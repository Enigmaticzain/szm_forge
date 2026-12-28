"""Headless readiness fixtures for ReactUIManager (no display / no Vite install).

Compiles the real ReactUIManager.cpp against a fixture harness and runs
fake servers: slow startup, wrong application, early termination,
busy port, missing Vite, and a decoy process named 'vite' that must
survive shutdown. Skipped when g++ is unavailable.
"""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("g++"), "g++ unavailable")
class DevServerReadinessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = Path(__file__).with_name("dev_server_harness")
        proc = subprocess.run(
            ["g++", "-std=c++20", "-I", str(ROOT / "src/WebViewer"),
             str(ROOT / "tests/dev_server/harness.cpp"),
             str(ROOT / "src/WebViewer/ReactUIManager.cpp"),
             "-o", str(cls.binary), "-pthread"],
            capture_output=True, text=True, timeout=120)
        if proc.returncode:
            raise AssertionError(f"harness compile failed:\n{proc.stderr}")

    @classmethod
    def tearDownClass(cls):
        cls.binary.unlink(missing_ok=True)

    def run_mode(self, mode):
        proc = subprocess.run([str(self.binary), mode], capture_output=True,
                              text=True, timeout=25)
        self.assertEqual(proc.returncode, 0, f"{mode} failed:\n{proc.stdout}\n{proc.stderr}")
        return proc.stdout

    def test_slow_startup_becomes_ready(self):
        self.assertIn("slow start=1", self.run_mode("slow"))

    def test_wrong_server_is_not_ready(self):
        self.assertIn("wrong start=0", self.run_mode("wrong"))

    def test_early_termination_is_not_ready(self):
        self.assertIn("exit start=0", self.run_mode("exit"))

    def test_busy_port_is_not_ready(self):
        self.assertIn("busy-port start=0", self.run_mode("busy"))

    def test_missing_vite_is_not_ready(self):
        self.assertIn("missing-vite start=0", self.run_mode("missing"))

    def test_shutdown_kills_only_own_server(self):
        out = self.run_mode("decoy")
        self.assertIn("decoy-alive=1", out)
        self.assertIn("dev-stopped=1", out)


if __name__ == "__main__":
    unittest.main()
