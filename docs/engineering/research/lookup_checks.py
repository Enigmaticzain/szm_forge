"""Offline evidence checks. Run with python3.12 -B -m unittest docs.engineering.research.lookup_checks."""
from hashlib import sha1, sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import history, lookup


class AssignmentEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = lookup.Lookup()

    def test_issued_product_examples_and_overlap(self):
        combined = self.book.find("14B.001")
        self.assertIn("standard_parts.py", combined["reuse"])
        self.assertIn("CadWorkbench.tsx", combined["reuse"])
        self.assertEqual([w["id"] for w in combined["workers"]], list(self.book.examples))
        for row in combined["workers"]:
            for name in ("example", "example_command", "callers", "comparisons", "limit",
                         "reuse", "negative", "fallback"):
                self.assertTrue(row[name])
            for item in row["comparisons"]:
                self.assertIn(item["revision"], item["terms"])
                self.assertIn("research only", item["permission"])
        self.assertEqual(combined["workers"][0]["comparisons"][0]["symbol"], "Screw")
        self.assertEqual(combined["workers"][0]["model_screening"]["MOD-0008"], "incompatible")
        self.assertIn("10,000–50,000 nm", combined["workers"][1]["example"])
        self.assertIn("locked", combined["workers"][2]["fallback"])
        self.assertIn("1.25", combined["workers"][3]["example"])

    def test_annual_selection_overrides_and_controls(self):
        for key in ("W37-11", "436.011"):
            row = self.book.find(key)
            self.assertIn("EXP-0251", row["experiments"])
            self.assertNotIn("EXP-0117", row["experiments"])
            self.assertTrue(any("Inertia.mo" in r["source"] for r in row["implementation_studies"]))
            self.assertIn("zero inertia", row["negative"].lower())
        for key in ("W01-10", "W04-08"):
            self.assertIn("mate_references", self.book.find(key)["reuse"])
        self.assertEqual(self.book.find("78.002")["comparison"]["id"], "U022")

    def test_no_source_and_rejected_comparison(self):
        for key in ("W01-12", "W09-14"):
            row = self.book.find(key)
            self.assertIsNone(row["comparison"])
            self.assertFalse(row["implementation_studies"])
            self.assertTrue(row["source_gap"] and row["fallback"] and row["decision"]["reason"])
            self.assertIn("HOLD", row["rights"])
        self.assertEqual(self.book.find("W09-14")["planner"], "held")
        with self.assertRaisesRegex(ValueError, "Unknown case"):
            self.book.find("W00-99")

    def test_pending_actions(self):
        queue = self.book.queue()
        self.assertEqual(len(queue), 645)
        self.assertEqual(tuple(r["case"] for r in queue[:4]), lookup.PRIORITY)
        self.assertTrue(all(row["reason"] and all(row["next_check"].values()) for row in queue))
        self.assertEqual([sum(r["action"] == action for r in queue) for action in
                          ("Investigate", "Replace rejected comparison", "Replay proposal",
                           "Submit advisory for planner review")], [617, 10, 12, 6])
        self.assertEqual(self.book.find("W01-01")["planner"], "candidate")
        for key in ("W03-01", "W21-05"):
            row = self.book.find(key)
            self.assertEqual(row["planner"], "gap")
            self.assertIn("advisory only", row["implementation_studies"][0]["role"])
            self.assertTrue((lookup.ROOT / row["advisory"]).is_file())

    def test_missing_pin_and_stale_notice(self):
        with patch.object(lookup.plan, "source_index", return_value={}):
            with self.assertRaisesRegex(ValueError, "missing source pin"):
                lookup.comparisons()
        links = lookup.plan.source_index()
        links[next(iter(links))] = "https://example.invalid/LICENSE"
        with patch.object(lookup.plan, "source_index", return_value=links):
            with self.assertRaisesRegex(ValueError, "mismatched source"):
                lookup.comparisons()

    def test_local_file_wrong_version_changed_bytes_and_rights(self):
        data = b"example\n"
        pin = dict(revision="a" * 40, id="fixture", permission="research only",
                   inspection=dict(bytes=len(data), sha256=sha256(data).hexdigest()),
                   blob=sha1(b"blob 8\0" + data).hexdigest())
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "owned"
            path.write_bytes(data)
            lookup.check_file(pin, path, pin["revision"])
            with self.assertRaisesRegex(ValueError, "incompatible revision"):
                lookup.check_file(pin, path, "b" * 40)
            with self.assertRaisesRegex(ValueError, "rights"):
                lookup.check_file(dict(pin, permission="denied"), path, pin["revision"])
            path.write_bytes(b"example!")
            with self.assertRaisesRegex(ValueError, "changed source bytes"):
                lookup.check_file(pin, path, pin["revision"])

    def test_history_fails_closed_before_fetch(self):
        history.verify_tags(history.TAGS)
        for actual in ({}, dict.fromkeys(history.TAGS, "a" * 40)):
            with self.assertRaisesRegex(ValueError, "archive/2026-12-31"):
                history.verify_tags(actual)
        with patch.object(history, "git", return_value=b"") as call:
            with self.assertRaises(ValueError):
                history.setup()
            self.assertEqual(call.call_count, 1)
            self.assertEqual(call.call_args.args[0], "ls-remote")
