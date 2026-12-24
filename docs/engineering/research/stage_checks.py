"""Cross-check worker coverage, scoped trials and pinned evidence."""

from copy import deepcopy
import csv
import io
import json
import unittest
from unittest.mock import patch

from . import annual, library, register as reg


class Expansion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = reg.register()
        cls.plan = library.planning(cls.records)
        cls.ctx = annual.context(cls.records)

    def test_lookup_every_phase(self):
        matrix = annual.documents(self.records)[annual.MATRIX]
        seen = set()
        for row in csv.DictReader(io.StringIO(matrix)):
            first, num = row["first_worker"].split(".")
            for phase in range(1, 11):
                task = f"{int(first) + phase - 1}.{num}"
                context = annual.lookup(self.records, task, self.ctx)
                self.assertEqual((context["case"], context["phase"]), (row["case"], phase))
                self.assertEqual(context["planning_pins"], row["planning_pins"].split())
                self.assertNotIn(task, seen)
                seen.add(task)
            self.assertEqual(task, row["last_worker"])
        self.assertEqual(len(seen), 10400)
        self.assertEqual(len(seen.intersection(self.plan["assignments"])), 22)

    def test_gap_and_invalid_id(self):
        packet = library.packet(self.records, self.plan, "68.001")
        self.assertEqual(packet["annual_case"]["status"], "gap")
        self.assertTrue(packet["annual_case"]["planning_references"])
        self.assertEqual(packet["evidence"], {})
        for query in ["68.021", "68B.001", "68.000", "W53-01", "W01-00", "W1-01", "W01-21"]:
            self.assertIsNone(annual.lookup(self.records, query, self.ctx))
            with self.assertRaises(ValueError):
                library.packet(self.records, self.plan, query)

    def test_reference_scope(self):
        packet = library.packet(self.records, self.plan, "W17-13")
        self.assertIn("EXP-0235", packet["evidence"])
        self.assertIn("ALG-0235", packet["evidence"])
        self.assertNotIn("EXP-0231", packet["evidence"])
        self.assertIn("SRC-1089", packet["annual_case"]["special_terms"])
        self.assertEqual(packet["evidence"]["SRC-1089"]["maturity"], "R2")
        self.assertEqual(packet["annual_case"]["architecture"], "ARC-SOLVER-001")

    def test_reject_invalid_selection(self):
        ctx = deepcopy(self.ctx)
        refs = ctx[1]["W10"]["cases"]["01"]
        for bad in [refs[0], "SRC-9999", "PRT-0231"]:
            refs.append(bad)
            with self.assertRaises(ValueError):
                annual.lookup(self.records, "W10-01", ctx)
            refs.pop()

    def test_earlier_views(self):
        old = reg.read("planning-interface/MASTER_RESEARCH_MANIFEST.json")
        for field in ("aliases", "assignments"):
            self.assertEqual(self.plan[field], old[field])
        self.assertEqual(self.plan["source_aliases"]["SRC-1019"], "SRC-0302")
        self.assertNotIn("SRC-1019", self.records)
        self.assertEqual(
            self.records["SRC-0302"]["redirected_inventory"]["github_repository_id"], 540033828
        )
        self.assertNotEqual(
            self.records["SRC-0202"]["version"], self.records["SRC-0202"]["supersedes"]["version"]
        )

    def test_screens_and_review_separation(self):
        screens = reg.read("registry/screens.json")
        self.assertEqual(len(screens), 75)
        for key in screens:
            row = self.records[self.plan["source_aliases"].get(key, key)]
            if row["maturity"] == "R1":
                self.assertNotIn(key, self.plan["sources"])
                self.assertNotIn(key.replace("SRC", "LIC"), self.records)
        for key, changes in [
            ("SRC-1001", dict(docs_blob="missing")),
            ("SRC-1001", dict(commercial="conditional")),
            ("SRC-1001", dict(maturity="R2")),
            ("SRC-0202", dict(demonstration_scope="")),
            ("SRC-0202", dict(links=["EXP-0211", "PRT-0201", "LIC-0202"])),
            ("SRC-1038", dict(terms_blob="missing")),
            ("SRC-1038", dict(experiment="EXP-0211")),
            ("SRC-1038", dict(maturity="R5")),
        ]:
            with self.subTest(key=key, changes=changes), self.assertRaises(ValueError):
                reg.validate({**self.records, key: {**self.records[key], **changes}})

    def test_receipt_controls(self):
        read = reg.read

        def stale(name):
            data = read(name)
            if name == "trials/receipts.json":
                data["results"]["EXP-0236"]["negative_passed"] = False
            return data

        with patch.object(reg, "read", stale), self.assertRaises(ValueError):
            reg.load_trials()
        with patch.object(reg, "trial_hashes", return_value={}), self.assertRaises(ValueError):
            reg.load_trials()

    def test_supplier_claims(self):
        key = "DAT-0009"
        record = deepcopy(self.records[key])
        record["eligibility"]["visual"] = True
        with self.assertRaises(ValueError):
            reg.validate({**self.records, key: record})

    def test_partition(self):
        totals = json.loads(annual.documents(self.records)[annual.SUMMARY])
        self.assertEqual(totals["cases"], 1040)
        self.assertEqual(sum(totals["status"].values()), 1040)
        self.assertEqual(totals["status"]["full"], 0)
        for field in ("implementation", "experiment"):
            counts = totals["cases_with"]
            self.assertEqual(counts[field + "s"] + counts["missing_" + field], 1040)
