import contextlib
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from scripts import forge_dev
from scripts.test_repo_nav import RepoNavigationTests  # Run navigation regressions in existing developer-tooling CI.


class ForgeDevTests(unittest.TestCase):
    def test_every_profile_has_commands(self):
        for profile in forge_dev.PROFILES:
            self.assertTrue(forge_dev.commands(profile, 2))

    def test_ui_paths_with_spaces_are_single_arguments(self):
        root = Path("/tmp/forge repo")
        commands = forge_dev.commands("ui", 2, root)
        self.assertEqual(commands[0][0], str(root / "new ui/node_modules/.bin/tsc"))
        self.assertEqual(commands[1][2], str(root / "new ui"))

    def test_native_jobs_bounded_by_argument(self):
        argv = forge_dev.commands("native", 3)
        self.assertEqual(argv[1][-2:], ["--parallel", "3"])
        self.assertIn("-DBUILD_TESTING=ON", argv[0])

    @patch("scripts.forge_dev.subprocess.run")
    def test_preview_does_not_launch(self, run):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(forge_dev.check("native", 2, False), 0)
        run.assert_not_called()

    @patch("scripts.forge_dev.subprocess.run")
    def test_failure_stops_profile(self, run):
        run.return_value = subprocess.CompletedProcess([], 7)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(forge_dev.check("native", 2, True), 7)
        self.assertEqual(run.call_count, 1)

    @patch("scripts.forge_dev.subprocess.run", side_effect=FileNotFoundError("missing executable"))
    def test_missing_command_is_failure(self, _run):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertNotEqual(forge_dev.check("ui", 2, True), 0)

    @patch("scripts.forge_dev.subprocess.run")
    def test_python_uses_active_interpreter_and_import_roots(self, run):
        run.return_value = subprocess.CompletedProcess([], 0)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(forge_dev.check("python", 2, True), 0)
        self.assertEqual(run.call_args.args[0][0], sys.executable)
        self.assertIn(str(forge_dev.ROOT / "ai_service"), run.call_args.kwargs["env"]["PYTHONPATH"])

    def test_bad_jobs_rejected(self):
        result = subprocess.run([sys.executable, str(forge_dev.ROOT / "scripts/forge_dev.py"),
                                 "check", "native", "--jobs", "0"], capture_output=True)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
