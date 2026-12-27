"""No network or external runner required."""

import csv
import io
from collections import Counter
from copy import deepcopy
from hashlib import sha1
import unittest
from unittest.mock import patch

from ... import annual, backlog, library, register as reg
from . import refresh, run


class EarlyReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = reg.register()
        cls.plan = library.planning(cls.records)

    def test_remaining_is_a_partition_with_no_held_recommendations(self):
        rows = list(csv.DictReader(io.StringIO((reg.HERE / backlog.QUEUE).read_text())))
        review = reg.read(backlog.PLANNER)
        self.assertEqual(len(rows), 645)
        self.assertEqual({r["case"] for r in rows}, set(review["held"]) | set(review["gaps"]))
        self.assertEqual(
            Counter(row["action"] for row in rows),
            {"replace rejected comparison": 10, "investigate": 627, "independent review": 8},
        )
        for k, reason in review["held"].items():
            packet = library.packet(self.records, self.plan, k)
            self.assertFalse(packet["evidence"])
            self.assertEqual(packet["annual_case"]["hold_reason"], reason["reason"])
            self.assertEqual(packet["annual_case"]["planner_status"], "held")
        ctx = annual.context(self.records)
        ctx[1]["W09"]["cases"]["14"] = ["CAP-0013", "EXP-0105"]
        with self.assertRaisesRegex(ValueError, "planner hold"):
            annual.coverage(self.records, ctx, "W09-14")

    def test_new_proposals_retain_planner_gap(self):
        for key, fn in run.CASES.items():
            record = self.records[key]
            case = record["annual_case"]
            data = library.packet(self.records, self.plan, case)
            self.assertEqual(data["annual_case"]["status"], "partial")
            self.assertEqual(data["annual_case"]["planner_status"], "gap")
            self.assertEqual(record["fixture"], fn.__name__)
            self.assertIn(key, data["evidence"])
            self.assertTrue(record["receipt"]["negative_passed"])
            if case.startswith("W01"):
                code = data["annual_case"]["implementation"]
                self.assertEqual(self.records[code]["maturity"], "R2")
        self.assertEqual(run.gauge()["decision"], "indeterminate")
        self.assertEqual(run.preview()["before"], 56 * 2**20)
        self.assertEqual(run.branch()["branches"], 2)

    def test_identity_failures(self):
        with self.assertRaises(ValueError):
            run.check_parent("c", ("a", 2), {("a", 2): ("b", 1), ("b", 1): ("a", 2)})
        with self.assertRaises(ValueError):
            run.changes(
                {"order": ["x", "x"], "pitch": {"x": 1}}, {"order": ["x", "x"], "pitch": {"x": 2}}
            )

    def test_terms_and_new_head_do_not_edit_decisions(self):
        src = self.records["SRC-1234"]
        before = deepcopy(src)
        info = dict(
            full_name="tkem/cachetools",
            default_branch="main",
            id=src["github_repository_id"],
            html_url=src["repository"],
            license={"spdx_id": "NOASSERTION"},
            fork=False,
            private=False,
            archived=False,
            disabled=False,
        )
        data = refresh.classify(src, info, "1" * 40)
        self.assertEqual(
            data["review"], ["provider terms changed", "inspect primary terms", "new revision"]
        )
        self.assertEqual(src, before)
        with self.assertRaises(ValueError):
            refresh.classify(src, dict(info, id=info["id"] + 1), src["version"])
        with (
            patch.object(refresh.discover, "lookup", return_value=[info]),
            patch.object(refresh, "snapshot", return_value=src["version"]),
            patch.object(refresh, "verify") as file,
        ):
            refresh.review(self.records, "SRC-1234")
            file.assert_any_call(src["tests"], src["test_blob"])
            self.assertEqual(file.call_count, 5)

    def test_no_unverified_blob_or_missingness_change(self):
        url = self.records["DAT-0019"]["source"]
        raw = b"abc"
        blob = sha1(b"blob 3\0abc", usedforsecurity=False).hexdigest()
        with patch.object(refresh.verify_links, "fetch", return_value=raw):
            self.assertEqual(refresh.verify(url, blob), raw)
            for link, pin in [(url, "0" * 40), (url.replace("github.com", "example.org"), blob)]:
                with self.assertRaises(ValueError):
                    refresh.verify(link, pin)
        with self.assertRaisesRegex(ValueError, "missing voxel"):
            refresh.tables(b"0,3,700,16,,8849,4521,1955,,,\n" * 20, b"")
