"""Credential handling checks using only synthetic data and the standard library."""
import hashlib
import io
import json
import os
import runpy
import secrets
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from ai_service.auth import auth_core as auth
from scripts import claims, health_dashboard

ROOT = Path(__file__).resolve().parents[2]


class ServiceCredentials(unittest.TestCase):
    def setUp(self):
        users = patch.object(auth, "_users", {})
        users.start()
        self.addCleanup(users.stop)

    def test_registration_login_and_duplicate(self):
        value = "π-" + secrets.token_hex(12)
        self.assertTrue(auth.register_user("reader", value))
        self.assertFalse(auth.register_user("reader", value + "x"))
        self.assertTrue(auth.authenticate_user("reader", value))
        self.assertFalse(auth.authenticate_user("reader", value + "x"))
        self.assertFalse(auth.authenticate_user("unknown", value))

    def test_registration_cannot_replace_a_concurrent_winner(self):
        winner = {"projects": ["first"]}

        def another_registration_finishes(_):
            auth._users["reader"] = winner
            return "unused"

        with patch.object(auth, "_hash_password", side_effect=another_registration_finishes):
            self.assertFalse(auth.register_user("reader", "unused"))
        self.assertIs(auth._users["reader"], winner)

    def test_separate_salts_and_standard_password_records(self):
        value = secrets.token_hex(12)
        records = [auth._hash_password(value) for _ in range(2)]
        self.assertNotEqual(*records)
        for record in records:
            algorithm, rounds, salt, digest = record.split("$")
            self.assertEqual(algorithm, "pbkdf2_sha256")
            self.assertEqual(int(rounds), 600_000)
            self.assertEqual(len(bytes.fromhex(salt)), 16)
            expected = hashlib.pbkdf2_hmac("sha256", value.encode(), bytes.fromhex(salt), 600_000)
            self.assertEqual(digest, expected.hex())

    def test_invalid_records_rejected_before_derivation(self):
        valid = auth._hash_password(secrets.token_hex(12))
        with patch.object(hashlib, "pbkdf2_hmac") as derive:
            for malformed in (None, "", "old:record", valid[:-1], valid + "$",
                              valid.replace("600000", "1"), valid.replace("600000", "999999999"),
                              valid.replace("sha256", "other")):
                self.assertFalse(auth._verify_password("unused", malformed))
            derive.assert_not_called()

    def test_signing_configuration_and_process_defaults(self):
        def load(key):
            with patch.dict(os.environ, {"SZM_JWT_SECRET": key}):
                return runpy.run_path(auth.__file__)

        first, second = load(""), load("")
        token = first["create_token"]("reader")
        self.assertEqual(first["verify_token"](token), "reader")
        self.assertIsNone(second["verify_token"](token))
        configured = secrets.token_urlsafe(32)
        token = load(configured)["create_token"]("reader")
        self.assertEqual(load(configured)["verify_token"](token), "reader")
        self.assertIsNone(first["verify_token"](token))


class ReportOutput(unittest.TestCase):
    def test_dashboard_omits_private_values_from_both_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs/guide.md").write_text(
                "[broken](missing.md?x=private-marker#part) [valid](guide.md?x=1)")
            source = root / "sample.py"
            source.write_text("password = " + repr("private-marker"))
            ledger = root / "ledger.json"
            claims.ClaimManager(claims.FileStore(ledger)).claim(
                "11.001", holder="tester", session_id="private-marker", branch="test", pr_number=42)
            with patch.object(health_dashboard, "tracked_files", return_value=[source.name]), \
                    redirect_stdout(io.StringIO()):
                health_dashboard.main(["--root", tmp, "--claims", str(ledger), "--out", str(root / "report")])
            for suffix in ("json", "md"):
                self.assertNotIn("private-marker", (root / f"report.{suffix}").read_text())
            report = json.loads((root / "report.json").read_text())
            self.assertEqual(report["secret_findings"], [{"file": source.name, "kind": "password-literal"}])
            self.assertEqual(report["broken_links"], [{"file": "docs/guide.md", "target": "missing.md"}])
            self.assertEqual(report["claims"]["active"], ["11.001"])
            self.assertEqual(report["claims"]["all"]["11.001"]["pr_number"], 42)

    def test_ownership_error_does_not_copy_remote_details(self):
        with patch.object(claims, "GitStore", side_effect=claims.StoreAuthError("private-marker")):
            report = health_dashboard.ownership_report(ROOT, shared=True)
        self.assertEqual(report["error"], "StoreAuthError")
        self.assertNotIn("private-marker", json.dumps(report))

    def test_replay_console_only_shows_outcome_and_check_identity(self):
        replay = runpy.run_path(str(ROOT / "docs/reports/11.016/replay.py"))
        with redirect_stdout(io.StringIO()) as console:
            replay["record"]("parser_only", "sample", "expected", "private-marker", False)
        self.assertEqual(console.getvalue().strip(), "FAIL [parser_only] sample")
        self.assertEqual(replay["CHECKS"][0]["result"], "fail")
