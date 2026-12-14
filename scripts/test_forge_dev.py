import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import forge_dev


class ForgeDevTests(unittest.TestCase):
    def test_every_profile_has_commands(self):
        for profile in forge_dev.PROFILES:
            self.assertTrue(forge_dev.commands(profile, 2))

    def test_brace_diagnostic_ignores_cpp_raw_strings_and_comments(self):
        from scripts.diagnostics.check_braces import brace_errors

        source = 'const char* payload = R"json({"text": "}"})json";\nvoid run() { /* } */ } // {\n'
        self.assertEqual(brace_errors(source), [])
        self.assertEqual(brace_errors("void incomplete() {\n"), [("{", 1)])

    def test_archived_bundle_analyzer_resolves_repository_relative_inputs(self):
        from scripts.analyze_code_bundles import ARCHIVED_BUNDLE_FILES, CodeExtractor

        extractor = CodeExtractor()
        self.assertEqual(extractor.project_root, forge_dev.ROOT.resolve())
        self.assertEqual(tuple(extractor.extract_file_bundles()), ARCHIVED_BUNDLE_FILES)
        for relative in ARCHIVED_BUNDLE_FILES:
            self.assertTrue((forge_dev.ROOT / relative).is_file(), relative)

    def test_bundle_integrator_is_dry_run_by_default_and_requires_opt_in(self):
        from scripts.integrate_code_bundles import ARCHIVED_BUNDLE_FILES, BundleIntegrator

        source = "#pragma once\nclass Foo {\npublic:\n    void Run() { }\n};\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for index, relative in enumerate(ARCHIVED_BUNDLE_FILES):
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source if index == 0 else "", encoding="utf-8")

            with contextlib.redirect_stdout(io.StringIO()):
                BundleIntegrator(root).integrate_bundles()
            self.assertFalse((root / "src").exists(), "default inspection must not create active source")

            with contextlib.redirect_stdout(io.StringIO()):
                BundleIntegrator(root).integrate_bundles(write=True)
            self.assertTrue((root / "src/Core/Foo.cpp").is_file())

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

    def test_markdown_destinations_preserve_spaces_and_nested_parentheses(self):
        text = "[app](<new ui/package.json>) [source](../docs/file_(old).md#part) ` [skip](missing.md) `"
        self.assertEqual(list(forge_dev.markdown_destinations(text)),
                         ["new ui/package.json", "../docs/file_(old).md#part"])

    def test_markdown_link_parser_ignores_empty_capture_cxx_lambda(self):
        self.assertEqual(list(forge_dev.markdown_destinations("auto callback = [](const std::any& value) {}")), [])

    def test_markdown_link_errors_detect_missing_and_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs = root / "docs"
            docs.mkdir()
            page = docs / "page.md"
            page.write_text("[ok](../README.md) [bad](missing.md) [escape](../../outside.md)", encoding="utf-8")
            (root / "README.md").write_text("# root\n", encoding="utf-8")
            errors = forge_dev.markdown_link_errors(page, root)
        self.assertEqual(len(errors), 2)
        self.assertIn("missing local link target", errors[0])
        self.assertIn("escapes repository root", errors[1])

    def test_github_slug_parser_never_returns_embedded_credentials(self):
        urls = (
            "https://user:private-value@github.com/Enigmaticzain/szm_forge.git",
            "git@github.com:Enigmaticzain/szm_forge.git",
            "ssh://git@github.com/Enigmaticzain/szm_forge.git",
        )
        for url in urls:
            parsed = forge_dev.github_slug_from_remote(url)
            self.assertEqual(parsed, "Enigmaticzain/szm_forge")
            self.assertNotIn("private-value", parsed)
        self.assertIsNone(forge_dev.github_slug_from_remote("https://example.invalid/owner/repo.git"))

    @patch("scripts.forge_dev.subprocess.run")
    def test_github_check_rollup_distinguishes_failure_pending_and_approval(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, stdout=json.dumps([{
            "number": 39,
            "reviewDecision": "REVIEW_REQUIRED",
            "latestReviews": [],
            "statusCheckRollup": [
                {"name": "compile", "status": "COMPLETED", "conclusion": "SUCCESS"},
                {"name": "physics", "status": "COMPLETED", "conclusion": "FAILURE"},
                {"name": "ui", "status": "IN_PROGRESS", "conclusion": None},
            ],
        }]))
        summary = forge_dev._github_pr_review_checks(Path("/tmp"), "owner/repo")[39]
        self.assertEqual(summary["review_decision"], "REVIEW_REQUIRED")
        self.assertEqual(summary["check_counts"], {"success": 1, "failure": 1, "pending": 1, "other": 0})
        self.assertEqual(summary["check_result"], "reported failures")

    def test_branch_classification_is_conservative_for_stacked_prs(self):
        row = {"name": "fix/change", "protected": False}
        prs = [{"number": 7, "state": "open", "mergeable_state": "clean",
                "base": {"ref": "integration/release"}}]
        label, action = forge_dev._branch_classification(row, prs, {"ahead_by": 3}, "main")
        self.assertEqual(label, "active development (stacked PR)")
        self.assertIn("Preserve the stack", action)

    def test_branch_classification_uses_check_failures_not_only_mergeability(self):
        row = {"name": "fix/change", "protected": False}
        prs = [{"number": 7, "state": "open", "mergeable_state": "clean",
                "check_review": {"check_counts": {"failure": 1}}, "base": {"ref": "main"}}]
        label, action = forge_dev._branch_classification(row, prs, {"ahead_by": 1}, "main")
        self.assertEqual(label, "blocked by failing checks")
        self.assertIn("exact head", action)

    def test_default_branch_protection_state_is_not_guessed(self):
        label, action = forge_dev._branch_classification(
            {"name": "main", "protected": False}, [], None, "main")
        self.assertEqual(label, "permanent baseline")
        self.assertIn("reported unprotected", action)

    def test_task_readiness_delegates_to_existing_dispatcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dispatcher = root / "agent_plans/75-day-plan/dispatch.py"
            dispatcher.parent.mkdir(parents=True)
            dispatcher.write_text("# existing dispatcher\n", encoding="utf-8")
            with patch("scripts.forge_dev.subprocess.run",
                       return_value=subprocess.CompletedProcess([], 0)) as run:
                self.assertEqual(forge_dev.task_readiness(root, card="021"), 0)
            self.assertEqual(run.call_args.args[0], [sys.executable, str(dispatcher), "--card", "021"])

    def test_task_readiness_does_not_infer_when_registry_is_absent(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(forge_dev.task_readiness(Path(tmp), card="001"), 2)

    def test_task_readiness_reads_current_roadmap_batch_without_claiming_it(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(forge_dev.task_readiness(forge_dev.ROOT, card="00B"), 0)
        self.assertIn("Roadmap batch 00B", output.getvalue())
        self.assertIn("does not establish an owner", output.getvalue())

    def test_task_listing_reports_planned_ids(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(forge_dev.task_readiness(forge_dev.ROOT), 0)
        self.assertIn("00A", output.getvalue())
        self.assertIn("assignment state is not inferred", output.getvalue())

    def test_validate_repo_accepts_canonical_surface_and_fail_closed_helpers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in forge_dev.CANONICAL_MARKDOWN:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                if relative.startswith("docs/"):
                    root_link = "../" * len(path.parent.relative_to(root).parts) + "README.md"
                    text = f"[root]({root_link})\n"
                else:
                    text = "# OK\n"
                path.write_text(text, encoding="utf-8")
            for relative in forge_dev.AGENT_ADAPTERS:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("Read [AGENTS.md](AGENTS.md).\n", encoding="utf-8")
            for relative in ("force_push.sh", "push.sh"):
                (root / relative).write_text("#!/bin/sh\n# disabled\necho disabled\nexit 2\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(forge_dev.validate_repo(root), 0)

    def test_validate_repo_rejects_invalid_agent_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in forge_dev.CANONICAL_MARKDOWN:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# OK\n", encoding="utf-8")
            (root / ".cursor").mkdir()
            (root / ".cursor/bad.json").write_text("{bad", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(forge_dev.validate_repo(root), 1)

    def test_validate_repo_rejects_machine_specific_agent_path_without_echoing_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in forge_dev.CANONICAL_MARKDOWN:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# OK\n", encoding="utf-8")
            settings = root / ".qoder/settings.json"
            settings.parent.mkdir(parents=True)
            settings.write_text('{"command":"/mnt/D/private/szm_forge"}', encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                self.assertEqual(forge_dev.validate_repo(root), 1)
            self.assertIn("Machine-specific absolute repository path", stderr.getvalue())
            self.assertNotIn("/mnt/D/private", stderr.getvalue())

    def test_validate_repo_checks_gemini_settings_backup_for_machine_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in forge_dev.CANONICAL_MARKDOWN:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# OK\n", encoding="utf-8")
            backup = root / ".gemini/settings.json.bak"
            backup.parent.mkdir(parents=True)
            backup.write_text('{"cwd":"/mnt/D/private/szm_forge"}', encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                self.assertEqual(forge_dev.validate_repo(root), 1)
            self.assertIn("Machine-specific absolute repository path", stderr.getvalue())
            self.assertIn(".gemini/settings.json.bak", stderr.getvalue())
            self.assertNotIn("/mnt/D/private", stderr.getvalue())

    def test_validate_repo_rejects_floating_github_action_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in forge_dev.CANONICAL_MARKDOWN:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# OK\n", encoding="utf-8")
            workflow = root / ".github/workflows/ci.yml"
            workflow.parent.mkdir(parents=True)
            workflow.write_text("jobs:\n  test:\n    steps:\n      - uses: actions/checkout@v4\n", encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                self.assertEqual(forge_dev.validate_repo(root), 1)
            self.assertIn("pinned to a full commit SHA", stderr.getvalue())

    def test_bad_inventory_flag_combination_rejected(self):
        result = subprocess.run([sys.executable, str(forge_dev.ROOT / "scripts/forge_dev.py"),
                                 "inventory", "--compare"], capture_output=True)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
