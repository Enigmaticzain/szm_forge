"""Offline tests for the delivery identity gate."""
import json
from pathlib import Path
import unittest

from scripts.security import delivery_verify as gate

MERGE = "a" * 40
OTHER = "b" * 40
BOT = {"id": 49699333, "login": "dependabot[bot]", "type": "Bot"}
HUMAN = {"id": 167409647, "login": "Enigmaticzain", "type": "User"}


def pr(number=240, user=HUMAN, merge=MERGE, base="main"):
    return {"number": number, "user": user, "merge_commit_sha": merge,
            "base": {"ref": base}, "title": "Bump fastapi", "labels": []}


class DeliveryVerifyTests(unittest.TestCase):
    def test_immutable_dependabot_identity_only(self):
        self.assertTrue(gate.dependabot(BOT))
        for fake in (dict(BOT, id=1), dict(BOT, login="dependabot"),
                     dict(BOT, type="User"), dict(BOT, id="49699333"), HUMAN, None):
            with self.subTest(user=fake):
                self.assertFalse(gate.dependabot(fake))

    def test_exact_single_main_merge_required(self):
        self.assertIsNone(gate.select_pr([pr()], OTHER))
        self.assertIsNone(gate.select_pr([pr(base="work")], MERGE))
        self.assertIsNone(gate.select_pr([pr(number=1), pr(number=2)], MERGE))
        self.assertEqual(gate.select_pr([pr()], MERGE)["number"], 240)
        with self.assertRaises(ValueError):
            gate.select_pr([], "not-a-sha")

    def test_bot_only_with_exact_merge_and_main_base(self):
        self.assertTrue(gate.is_bot_dependency_merge([pr(user=BOT)], MERGE))
        self.assertFalse(gate.is_bot_dependency_merge([pr(user=HUMAN)], MERGE))
        self.assertFalse(gate.is_bot_dependency_merge([pr(user=BOT)], OTHER))
        self.assertFalse(gate.is_bot_dependency_merge([pr(user=BOT, base="work")], MERGE))
        # Title, label and branch text can never grant the exemption.
        spoof = dict(pr(user=HUMAN), title="[ops-fake] Bump actions/checkout from 4 to 7",
                     labels=[{"name": "security"}], head={"ref": "dependabot/fake"})
        self.assertFalse(gate.is_bot_dependency_merge([spoof], MERGE))

    def test_cli_emits_number_or_zero_exit_for_bot(self):
        import subprocess
        import sys
        cmd = [sys.executable, "-B", "-m", "scripts.security.delivery_verify", "--merge", MERGE]
        bot = subprocess.run(cmd, input=json.dumps([pr(user=BOT)]), text=True, capture_output=True)
        self.assertEqual(bot.returncode, 0)
        self.assertIn("Dependabot", bot.stdout)
        human = subprocess.run(cmd, input=json.dumps([pr(number=241)]), text=True, capture_output=True)
        self.assertEqual(human.returncode, 1)
        self.assertEqual(human.stdout.strip(), "241")
        assert Path("scripts/security/delivery_verify.py").is_file()


if __name__ == "__main__":
    unittest.main()
