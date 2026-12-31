"""Regression tests for the persistent authentication contract."""
import importlib
import os
import tempfile
import unittest
from unittest import mock

import auth.auth_core as auth_core


class AuthCoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.environment = mock.patch.dict(os.environ, {
            "SZM_AUTH_DB": os.path.join(self.temp_dir.name, "auth.sqlite3"),
        })
        self.environment.start()
        os.environ.pop("SZM_JWT_SECRET", None)
        os.environ.pop("SZM_FORGE_DATA_DIR", None)
        self.core = importlib.reload(auth_core)

    def tearDown(self):
        self.environment.stop()
        importlib.reload(auth_core)
        self.temp_dir.cleanup()

    def test_users_projects_and_signing_key_survive_reload(self):
        self.assertTrue(self.core.register_user("ada", "secret1"))
        self.assertFalse(self.core.register_user("ada", "replacement"))
        self.assertTrue(self.core.authenticate_user("ada", "secret1"))
        self.assertFalse(self.core.authenticate_user("ada", "wrong"))
        self.assertTrue(self.core.add_user_project("ada", "pump"))

        token = self.core.create_token("ada")
        self.assertEqual(self.core.verify_token(token), "ada")
        self.assertIsNone(self.core.verify_token(self.core.create_token("unknown")))

        reloaded = importlib.reload(self.core)
        self.assertTrue(reloaded.authenticate_user("ada", "secret1"))
        self.assertEqual(reloaded.verify_token(token), "ada")
        self.assertEqual(reloaded.get_user_projects("ada"), ["pump"])
        self.assertTrue(reloaded.remove_user_project("ada", "pump"))
        self.assertEqual(reloaded.get_user_projects("ada"), [])

    def test_tampered_or_malformed_tokens_are_rejected(self):
        self.core.register_user("ada", "secret1")
        token = self.core.create_token("ada")
        replacement = "A" if token[-1] != "A" else "B"
        self.assertIsNone(self.core.verify_token(token[:-1] + replacement))
        self.assertIsNone(self.core.verify_token("not-a-jwt"))
        self.assertIsNone(self.core.verify_token(""))


if __name__ == "__main__":
    unittest.main()
