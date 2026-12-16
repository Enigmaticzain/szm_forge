"""Run with python3 agent_plans/75-day-plan/test_dispatch.py."""
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess

import dispatch


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.cards, _ = dispatch.read_plan()
        for row in self.cards.values():
            row.update({"Status": "Planned", "Head SHA": "", "Review evidence": ""})
        self.base = "a" * 40
        self.release = dict(approved_base=self.base, review_base="b" * 40,
                            approval_evidence="review/1", reason="test hold")

    def accept(self, *keys):
        for n in keys:
            self.cards[n].update({"Status": "Accepted", "Head SHA": "c" * 40,
                                  "Review evidence": "review/" + n})

    def state(self, n):
        return dispatch.disposition(self.cards[n], self.cards, self.release)

    def validate(self):
        return dispatch.validate(list(self.cards.values()), self.release)

    def test_hold_prevents_start_even_without_dependencies(self):
        self.release["approved_base"] = None
        self.assertEqual(self.state("001")[0], "Hold")
        with self.assertRaises(ValueError):
            dispatch.prompt("001", self.cards, self.release)

    def test_review_is_not_acceptance(self):
        self.cards["001"]["Status"] = "In review"
        self.accept("002")
        self.assertEqual(self.state("003"), ("Waiting", ["001"]))
        self.accept("001")
        self.assertEqual(self.state("003"), ("Ready", []))
        for state in ["Blocked", "Assigned", "In review", "Accepted"]:
            self.cards["003"]["Status"] = state
            self.assertEqual(self.state("003")[0], state)

    def test_missing_proof_or_receiving_sha(self):
        self.accept("001")
        for key in ["Head SHA", "Review evidence"]:
            with patch.dict(self.cards["001"], {key: ""}), self.assertRaises(ValueError):
                self.validate()
        self.release["approval_evidence"] = ""
        with self.assertRaises(ValueError):
            self.validate()

    def test_inconsistent_acceptance(self):
        self.accept("018")
        with self.assertRaisesRegex(ValueError, "before prerequisites"):
            self.validate()

    def test_graph_errors(self):
        for deps in ("020, 020", "999", "021", "022"):
            with patch.dict(self.cards["021"], {"Prerequisite IDs": deps}), self.assertRaises(ValueError):
                self.validate()

    @patch("dispatch.subprocess.run")
    def test_missing_history_blocks_copy(self, command):
        self.accept("001", "002")
        command.side_effect = [CompletedProcess([], 0), CompletedProcess([], 1)]
        with self.assertRaisesRegex(ValueError, "Cannot verify"):
            dispatch.prompt("003", self.cards, self.release)

    @patch("dispatch.subprocess.run", return_value=CompletedProcess([], 0))
    def test_prompt_has_actual_accepted_inputs(self, command):
        self.accept("001", "002")
        text = dispatch.prompt("003", self.cards, self.release)
        self.assertIn(self.base, text)
        self.assertIn("review/002", text)
        self.assertIn("Assignment 003", text)
        self.assertEqual(command.call_count, 3)


if __name__ == "__main__":
    unittest.main()
