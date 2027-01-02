"""No network or external runner required."""

import csv
import io
from collections import Counter
from copy import deepcopy
from hashlib import sha1
import unittest
from unittest.mock import patch

from ... import annual, backlog, library, register as reg
from . import references, refresh, run


class EarlyReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = reg.register()
        cls.plan = library.planning(cls.records)

    def test_remaining_is_a_partition_with_no_held_recommendations(self):
        rows = list(csv.DictReader(io.StringIO((reg.HERE / backlog.QUEUE).read_text())))
        review = reg.read(backlog.PLANNER)
        self.assertEqual(len(rows), 645)
        self.assertEqual(
            {r["case"] for r in rows}, set(review["held"]) | set(review["gaps"])
        )
        self.assertEqual(
            Counter(row["action"] for row in rows),
            {
                "replace rejected comparison": 10,
                "investigate": 617,
                "independent review": 18,
            },
        )
        proposals = {row["case"] for row in rows if row["action"] == "independent review"}
        original = {self.records[key]["annual_case"] for key in run.CASES}
        original.update({"W01-05", "W01-06", "W01-14", "W01-15"})
        self.assertEqual(len(original), 12)
        self.assertEqual(proposals, original | {
            "W03-01", "W03-10", "W03-16", "W21-03", "W21-04", "W21-05"
        })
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
                {"order": ["x", "x"], "pitch": {"x": 1}},
                {"order": ["x", "x"], "pitch": {"x": 2}},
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
            data["review"],
            ["provider terms changed", "inspect primary terms", "new revision"],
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

    def test_patch_build_manifest_is_verified(self):
        src = self.records["SRC-1232"]
        with (patch.object(refresh.discover, "lookup", return_value=[{"default_branch": "main"}]),
              patch.object(refresh, "snapshot", return_value=src["version"]),
              patch.object(refresh, "classify", return_value={}),
              patch.object(refresh, "verify") as verify):
            result = refresh.review(self.records, "SRC-1232")
        self.assertIn("build_manifest", result["checked"])
        verify.assert_any_call(src["build_manifest"], "97647f98c0f900030351cd97cd3c013f04499c12")

    def test_no_unverified_blob_or_missingness_change(self):
        url = self.records["DAT-0019"]["source"]
        raw = b"abc"
        blob = sha1(b"blob 3\0abc", usedforsecurity=False).hexdigest()
        with patch.object(refresh.verify_links, "fetch", return_value=raw):
            self.assertEqual(refresh.verify(url, blob), raw)
            for link, pin in [
                (url, "0" * 40),
                (url.replace("github.com", "example.org"), blob),
            ]:
                with self.assertRaises(ValueError):
                    refresh.verify(link, pin)
        with self.assertRaisesRegex(ValueError, "missing voxel"):
            refresh.tables(b"0,3,700,16,,8849,4521,1955,,,\n" * 20, b"")

    def test_source_only_cases_keep_controls_separate(self):
        for i, number in enumerate((5, 6, 14, 15), 1235):
            key = f"SRC-{i}"
            packet = library.packet(self.records, self.plan, f"77.{number:03}")
            case = packet["annual_case"]
            self.assertEqual(case["case"], self.records[key]["annual_case"])
            self.assertEqual(case["implementations"], [key])
            self.assertEqual(case["planner_status"], "gap")
            self.assertTrue(case["missing_experiment"])
            src = packet["evidence"][key]
            self.assertEqual(src["maturity"], "R2")
            self.assertTrue(src["reference_check"].endswith(".early.references"))
            if number == 5:
                self.assertIn("SKL-0021", packet["evidence"])
        self.assertEqual(references.variants()["B_mm"], {"width": 90, "thickness": 8})
        self.assertEqual(references.vendor()["retained_bytes"], 7)
        self.assertEqual(references.resources()["withheld"], ["hole", "tap"])

    def test_unresolved_or_invalid_resources_fail(self):
        for base in (
            {"width": 90},
            {"width": 90, "thickness": float("nan")},
            {"width": True},
        ):
            with self.assertRaises(ValueError):
                references.resolve({"A": (None, base)}, "A")
        with self.assertRaises(ValueError):
            references.resolve({"A": ("absent", {})}, "A")
        with self.assertRaises(ValueError):
            references.verify(("plate@7", {"datum": b"x"}), "plate@7", {}, {})
        with self.assertRaises(ValueError):
            references.revise(b"x", 90)

    def test_worker_replay_detects_missing_placement_evidence(self):
        actual = library.packet

        def incomplete(records, manifest, request, ctx=None):
            result = actual(records, manifest, request, ctx)
            if request == "68.005":
                del result["evidence"]["SKL-0021"]
            return result

        with patch.object(library, "packet", incomplete):
            with self.assertRaisesRegex(ValueError, "68.005 evidence"):
                library.verify_workers(self.records, self.plan)

    def test_transform_method_cannot_transfer_to_variant_case(self):
        ctx = annual.context(self.records)
        ctx[1]["W01"]["cases"]["06"] = ["CAP-0024", "SRC-1235"]
        with self.assertRaisesRegex(ValueError, "source mismatch"):
            annual.coverage(self.records, ctx, "W01-06")
