"""Regression and deliberately bad examples for the offline research tools."""

from copy import deepcopy
from hashlib import sha1
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import library, register as reg, verify_links


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = reg.register()
        cls.plan = library.planning(cls.data)

    def test_bad_metadata(self):
        bad = [
            ("SRC-0101", "verified", ""),
            ("SRC-0101", "name", "TODO"),
            ("SRC-0101", "version", "main"),
            ("SRC-0101", "attribution", ""),
            ("SRC-0101", "maturity", "R3"),
            ("SRC-0101", "commercial", "approved"),
            ("SRC-0101", "required_inputs", {"diameter": {"type": "float", "unit": "seconds"}}),
            ("SRC-0101", "repository", self.data["SRC-0001"]["repository"]),
            ("LIC-0101", "commercial_distribution", "APPROVED FOR THE DOCUMENTED USE"),
            ("ALG-0101", "experiment", "EXP-9999"),
            ("CAP-0001", "links", ["SRC-0101", "ALG-9999"]),
            ("SKL-0001", "path", "missing/SKILL.md"),
            ("PRT-0002", "limits", ""),
            ("EXP-0108", "units", {"torque": "K"}),
            ("EXP-0001", "tolerance", -1),
            ("EXP-0001", "receipt", dict(self.data["EXP-0001"]["receipt"], negative_passed=False)),
            ("EXP-0108", "expected", dict(self.data["EXP-0108"]["expected"], output_rpm=120)),
            ("FEA-0001", "forge", ["missing_component.py"]),
            ("DAT-0004", "blob", "42"),
            ("SKL-0002", "id", "SKL-0001"),
        ]
        for key, field, value in bad:
            with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                reg.validate(dict(self.data, **{key: dict(self.data[key], **{field: value})}))

    def test_duplicate_json(self):
        with self.assertRaises(ValueError):
            json.loads('{"id": 1,"id": 2}', object_pairs_hook=reg.catalog.unique)

    def test_invalid_registry(self):
        orig = reg.read
        for table in ["design", "experiments", "receipts"]:

            def broken(name):
                rows = orig(name)
                if name == "registry/" + table + ".json":
                    if table == "design":
                        rows.append(rows[0])
                    elif table == "experiments":
                        rows[0]["fixture"] = "missing"
                    else:
                        rows["hashes"] = {}
                return rows

            with patch.object(reg, "read", broken), self.assertRaises(ValueError):
                reg.register()

    def test_bad_files(self):
        with TemporaryDirectory() as tmp:
            for sample in ["[missing](absent.txt)", "x" * 524289, "ghp_" + "x" * 36]:
                (Path(tmp) / "bad.md").write_text(sample)
                with self.assertRaises(ValueError):
                    reg.audit(Path(tmp))

    def test_drift(self):
        broken = deepcopy(self.plan)
        broken["assignments"]["20.001"] = ["CAP-9999"]
        with self.assertRaises(ValueError):
            library.verify_files(self.data, broken)

    def test_packets(self):
        for query, target in [
            ("19.003", "CAP-0002"),
            ("139.001", "CAP-0004"),
            ("160.001", "CAP-0001"),
            ("384.019", "CAP-0015"),
            ("20.001", "CAP-0001"),
            ("Implement parametric spur gear generation and mating validation.", "CAP-0001"),
        ]:
            result = library.packet(self.data, self.plan, query)
            self.assertEqual(result["capability"]["id"], target)
        result = library.packet(self.data, self.plan, "19.003")
        self.assertIn("ai_service/solvers/mechanics.py", result["capability"]["forge"])
        self.assertEqual(result["evidence"]["EXP-0108"]["receipt"]["actual"]["output_rpm"], 100)
        self.assertIn("obligations", result["evidence"]["SRC-0209"])
        self.assertIn("formula", result["evidence"]["ALG-0108"])
        for bad in ["99999.999", "nonsense", "CAP-9999", "and"]:
            with self.assertRaises(ValueError):
                library.choose(self.plan, bad)

    def test_reference_closure(self):
        self.assertEqual(self.plan["aliases"].keys(), reg.read("manifest.json")["records"].keys())
        for key, entry in self.plan["capabilities"].items():
            refs = {i for field, ids in entry.items() if field.endswith("_ids") for i in ids}
            self.assertEqual(refs, set(reg.resolve(self.data, key)))
            self.assertTrue(entry["skill_ids"] and entry["source_ids"] and entry["forge"])
            for src in entry["source_ids"]:
                self.assertIn(src.replace("SRC", "LIC"), entry["license_ids"])

    def test_fts(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        library.index(db, self.data)

        def query(q="", **kw):
            return list(library.search(db, self.data, q, **kw))

        self.assertEqual(query("involute gear", kind="SRC")[0], "SRC-0102")
        self.assertIn("EXP-0002", query("STEP", kind="EXP", capability="CAP-0004"))
        self.assertIn("SKL-0001", query(kind="SKL", capability="CAP-0001"))
        self.assertEqual(
            query(
                "cq_gears",
                domain="B",
                hardware="CPU",
                maturity="R2",
                license="Apache-2.0",
                revision=self.data["SRC-0102"]["version"],
            ),
            ["SRC-0102"],
        )
        self.assertEqual(query("bearing", revision="no-such-revision"), [])
        self.assertEqual(query('" * ()'), [])
        altered = deepcopy(self.data)
        altered["CAP-0001"]["name"] = "DistinctiveTitle"
        with self.assertRaisesRegex(ValueError, "stale index"):
            library.index(db, altered)
        self.assertEqual(query("DistinctiveTitle"), [])
        library.index(db, altered, True)
        self.assertEqual(query("DistinctiveTitle"), ["CAP-0001"])

    def test_rollback(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        library.index(db, self.data)
        with self.assertRaises(KeyError):
            library.index(db, {"broken": {}}, True)
        library.index(db, self.data)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], len(self.data))

    def test_unrelated_db(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE records(name TEXT)")
        with self.assertRaisesRegex(ValueError, "unrelated"):
            library.index(db, self.data, True)

    def test_network_failure(self):
        with TemporaryDirectory() as tmp:
            source = dict(
                self.data["SRC-0101"], blob=sha1(b"blob 3\0abc", usedforsecurity=False).hexdigest()
            )
            with patch.object(verify_links, "fetch", return_value=b"abc"):
                verify_links.verify(source, Path(tmp))
            with patch.object(verify_links, "fetch", side_effect=OSError("unavailable")):
                self.assertTrue(verify_links.verify(source, Path(tmp), True)["retained"])
                self.assertTrue(verify_links.verify(source, Path(tmp))["cached"])
            with patch.object(verify_links, "fetch", return_value=b"abd"):
                self.assertIn("mismatch", verify_links.verify(source, Path(tmp), True)["error"])
                self.assertTrue(verify_links.verify(source, Path(tmp))["cached"])
