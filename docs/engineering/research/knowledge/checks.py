"""Offline adversarial and lifecycle tests. No vendor downloads."""
import copy
import hashlib
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from .. import register as reg
from . import admission, benchmarks, controls, ledger, operations, review, sources


def metadata(name="forge-example/fixture", number=888666444):
    return dict(full_name=name, id=number, fork=False, private=False, archived=False, disabled=False,
                html_url="https://github.com/" + name)


class LedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.base = Path(folder.name) / "base.db"
        cls.initial = ledger.init(cls.base)

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "coordinator.db"
        shutil.copyfile(self.base, self.path)

    def claim(self, name="operator", key=None):
        with ledger.transaction(self.path) as db:
            return ledger.claim(db, name, key)

    def test_candidate_ports_share_the_registry_contract(self):
        for unit in ("deg", "K/s", "Pa", "rad/s", "byte", "m/s", "m^2/s^2"):
            self.assertTrue(reg.valid_port({"type": "scalar", "unit": unit}))
        for port in ({"type": "", "unit": "deg"}, {"type": "scalar"},
                     {"type": "scalar", "unit": "unknown"}):
            self.assertFalse(reg.valid_port(port))

    def test_existing_and_unknown_database(self):
        with self.assertRaises(FileExistsError):
            with ledger.transaction(self.path, new=True):
                pass
        with self.assertRaises(sqlite3.OperationalError):
            with ledger.transaction(self.root / "typo"):
                pass
        self.assertFalse((self.root / "typo").exists())

    def test_all_obligations(self):
        self.assertEqual(self.initial["jobs"], 645)
        for n in (20, 50):
            lanes = operations.distribution(n)
            keys = [k for lane in lanes for k in lane["cases"]]
            self.assertEqual(len(keys), len(set(keys)))
            self.assertEqual(len(keys), 645)
            target = reg.read("planning-interface/targets.json")
            for kind, value in target["targets"].items():
                self.assertEqual(sum(a["capacity"][kind] for a in lanes), value["remaining"])

    def test_competing_writers(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(self.claim, [f"user{i}" for i in range(12)]))
        self.assertEqual(len(set(x["scope"] for x in results)), 12)
        self.assertEqual(len(set(x["case"] for x in results)), 12)
        with self.assertRaises(sqlite3.IntegrityError):
            self.claim("user1")
        with self.assertRaises(ValueError):
            self.claim("other", results[0]["case"])
        with self.assertRaises(ValueError):
            self.claim("../../escape")

    def test_cli_resume_reproduces_exact_packet(self):
        command = [sys.executable, "-Bm", "docs.engineering.research.knowledge",
                   "--db", str(self.path)]
        issued = subprocess.check_output([*command, "next", "newcomer"], cwd=reg.ROOT)
        packet = json.loads(issued)
        resumed = subprocess.check_output(
            [*command, "resume", packet["case"], "newcomer", str(packet["attempt"])],
            cwd=reg.ROOT,
        )
        self.assertEqual(issued, resumed)
        self.assertEqual(packet.pop("assignment"), ledger.digest(packet))

    def test_interruption(self):
        with patch.object(ledger.time, "time", return_value=1):
            first = self.claim()
            with ledger.transaction(self.path) as db:
                ledger.reserve(db, first["case"], "operator", 1, metadata())
        after = self.claim("replacement")
        self.assertEqual(first["case"], after["case"])
        self.assertNotEqual(first["scope"], after["scope"])
        self.assertEqual(after["reserved"], ["forge-example/fixture"])
        with ledger.transaction(self.path) as db:
            with self.assertRaises(ValueError):
                ledger.leased(db, first["case"], "operator", 1)

    def test_collisions(self):
        a = self.claim("one")["case"]
        b = self.claim("two")["case"]
        with ledger.transaction(self.path) as db:
            ledger.reserve(db, a, "one", 1, metadata())
            for other in (metadata("forge-example/renamed"), metadata("Forge-Example/FIXTURE.git", 77),
                          dict(metadata(), fork=True), dict(metadata(), mirror_url="mirror"),
                          dict(metadata(), private=True), metadata("networkx/networkx", 890377)):
                with self.assertRaises(ValueError):
                    ledger.reserve(db, b, "two", 1, other)
            operations.abandon(db, a, "one", 1, "forge-example/fixture", "mistaken reservation")
            ledger.reserve(db, b, "two", 1, metadata())

    def test_wrong_scope(self):
        p = self.claim()
        where = self.root / p["scope"]
        where.parent.mkdir(parents=True)
        where.symlink_to(self.path)
        with self.assertRaises(ValueError):
            review.read_scope(self.root, p["case"], "operator", 1)

    def result(self, packet):
        doc = operations.template(packet)["result"]
        doc["source"] = "SRC-1241"
        doc["benchmark"].update(observed=18.86796, control="unknown correlation rejected",
                                method="Quadrature of independent contributions")
        return doc

    def send(self, packet, doc):
        path = self.root / packet["scope"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(ledger.encode(doc))
        with ledger.transaction(self.path) as db:
            return review.submit(db, packet["case"], packet["worker"], packet["attempt"],
                                 self.root, self.root)

    def test_failed_controls_correction_and_revalidation(self):
        p = self.claim("alpha", "W03-16")
        valid = self.result(p)
        for field, value in (("observed", 26), ("control", "accepted"), ("unit", "kg")):
            bad = copy.deepcopy(valid)
            bad["benchmark"][field] = value
            self.assertEqual(self.send(p, bad)["status"], "failed")
        version = self.send(p, valid)["version"]
        note = dict(case=p["case"], version=version, decision="correct", observed=18.86796, unit="g",
                    comparison="Use the first order model.", provenance="Inspect paired sample IDs.",
                    negative="Check invalid r.", rights="Review terms separately.", limits="State independence.")
        with ledger.transaction(self.path) as db:
            with self.assertRaises(ValueError):
                review.verdict(db, "alpha", note)
            with self.assertRaises(ValueError):
                review.consolidate(db, p["case"], self.root)
            review.verdict(db, "second", note)
        q = self.claim("alpha", p["case"])
        self.assertEqual(q["correction"], note)
        self.assertEqual(self.send(q, valid)["status"], "failed")
        doc = self.result(q)
        doc["benchmark"]["method"] += " with documented zero correlation"
        corrected = self.send(q, doc)["version"]
        self.assertNotEqual(corrected, version)
        with ledger.transaction(self.path) as db:
            with self.assertRaises(ValueError):
                review.verdict(db, "second", note)
            review.verdict(db, "second", dict(note, version=corrected, decision="accept"))
            first = review.consolidate(db, q["case"], self.root)
            self.assertEqual(first, review.consolidate(db, q["case"], self.root))
            with patch.object(review, "rules", return_value={}):
                with self.assertRaises(ValueError):
                    review.consolidate(db, q["case"], self.root)
            review.reopen(db, q["case"], corrected, "upstream change")
            self.assertFalse(db.execute("SELECT 1 FROM accepted").fetchall())
            self.assertEqual(operations.status(db)["events"]["failed"], 4)
            self.assertEqual(len([r for r in operations.history(db, q["case"])
                                  if r["action"] == "submitted"]), 2)

    def test_planner_hold_and_manual_evidence(self):
        p = self.claim("worker", "W09-14")
        self.assertIn("EXP-0105", p["withdrawn"]["experiments"])
        bad = self.result(p)
        bad["benchmark"]["method"] = "Count revolutions over a documented speed interval"
        bad["source"] = "EXP-0105"
        self.assertEqual(self.send(p, bad)["status"], "failed")
        bad["source"] = "SRC-1010"
        self.assertEqual(self.send(p, bad)["status"], "failed")

    def test_sync_learns_ids_and_keeps_aliases_without_duplicate_reservations(self):
        slug, alias, rid = "mozman/steputils", "example/alias", 99887766
        with patch.object(ledger, "repositories", return_value={
                slug: ("SRC-0002", rid), alias: ("SRC-0002", rid)}):
            operations.sync(self.path)
            operations.sync(self.path)
        p = self.claim()
        with ledger.transaction(self.path) as db:
            self.assertEqual(dict(db.execute("SELECT slug,rid FROM sources WHERE record='SRC-0002'")),
                             {slug: rid, alias: None})
            with self.assertRaisesRegex(ValueError, "renamed"):
                ledger.reserve(db, p["case"], "operator", 1, metadata("example/renamed", rid))
        with patch.object(ledger, "repositories", return_value={"other/repo": ("SRC-0001", rid)}):
            with self.assertRaisesRegex(ValueError, "another source"):
                operations.sync(self.path)

    def test_sync_preserves_other_work(self):
        p, q = self.claim("one"), self.claim("two")
        with ledger.transaction(self.path) as db:
            db.execute("UPDATE jobs SET spec='{}' WHERE id=?", (p["case"],))
            db.execute("UPDATE inputs SET digest='older'")
        with self.assertRaises(ValueError):
            self.claim("three")
        self.assertEqual(operations.sync(self.path)["invalidated"], [p["case"]])
        with ledger.transaction(self.path) as db:
            ledger.leased(db, q["case"], "two", 1)
            with self.assertRaises(ValueError):
                ledger.leased(db, p["case"], "one", 1)


class Discovery(unittest.TestCase):
    def test_review_repairs_partial_cache_and_seal(self):
        src = dict(version="a"*40, tree="b"*40, github_repository_id=888666444,
                   symbol="heat", license="MIT")
        raw = b"def heat(): pass"
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()
        for role, field in sources.ROLES.items():
            src[role] = "https://github.com/forge-example/fixture/blob/" + src["version"] + "/test.py"
            src[field] = blob
        commit = dict(sha=src["version"], tree=dict(sha=src["tree"]))
        with (TemporaryDirectory() as folder, patch.object(sources.time, "sleep"),
              patch.object(sources, "fetch", side_effect=[metadata(), commit]*3),
              patch.object(sources.verify_links, "fetch", return_value=raw)):
            root = Path(folder)
            saved = sources.proof(src, root, online=True)
            for file in root.iterdir():
                file.write_bytes(b"partial")
            with self.assertRaisesRegex(ValueError, "blob drift"):
                sources.proof(src, root)
            self.assertEqual(saved, sources.proof(src, root, online=True))
            self.assertEqual(saved, sources.proof(src, root))
            with patch.object(sources.verify_links, "fetch", return_value=b"bad"):
                with self.assertRaisesRegex(ValueError, "blob drift"):
                    sources.proof(src, root, online=True)
            self.assertEqual(saved, sources.proof(src, root))

    def test_documents_and_cards(self):
        doi = "10.1000/example"
        first = list(sources.leads("crossref", {"message": {"items": [{"title": ["Heat"],
                      "DOI": doi.upper()}]}}, {}))
        second = list(sources.leads("openalex", {"results": [{"title": "Heat", "doi": "https://doi.org/"+doi}]}, {}))
        third = list(sources.leads("zenodo", {"hits": {"hits": [{"metadata": {"title": "Heat", "doi": doi}}]}}, {}))
        self.assertEqual([x["state"] for x in sources.changes(first+second+third)],
                         ["new", "duplicate", "duplicate"])
        self.assertEqual(next(sources.changes(first, first))["state"], "unchanged")
        for platform in ("dataset", "model"):
            row = dict(id="author/demo", gated=True, sha="b"*40,
                       siblings=[{"rfilename": "model.bin"}], cardData={"license": "unknown"})
            item = next(sources.leads(platform, row, {}))
            self.assertEqual(item["risky"], 1)
            self.assertTrue(item["gated"])
            self.assertEqual(item["payload"], "uninspected")
            new = dict(item, revision="a"*40)
            self.assertEqual(next(sources.changes([new], [item]))["state"], "review change")

    def test_provider_decisions(self):
        project = dict(id=313, visibility="public", path_with_namespace="org/solver", mirror=True)
        self.assertEqual(next(sources.leads("gitlab", project, {}))["relation"], "fork or mirror")
        self.assertEqual(next(sources.leads("github", metadata(), {}))["decision"], "unreviewed lead")
        self.assertIn("manual", sources.license_action("MIT OR GPL-3.0-only"))
        self.assertIn("copyleft", sources.license_action("GPL-3.0-only"))

    def test_read_without_execution(self):
        info = sources.describe("sample.py", b"import abc\nraise RuntimeError()\ndef heat(): pass")
        self.assertEqual(info["definitions"], {"heat": 3})
        self.assertEqual(sources.describe("pyproject.toml", b'[project]\ndependencies=["abc"]')["runtime"], ["abc"])
        with TemporaryDirectory() as d:
            path = Path(d)/"bad"
            for bad in ('{"a":0,"a":1}', '{"x":NaN}'):
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    ledger.load(path)

    def test_archived_bundles(self):
        for binding in reg.read("knowledge/bindings.json"):
            doc = reg.read("knowledge/rehearsal/"+binding["case"]+".json")
            src = admission.admit(doc, binding)
            self.assertEqual(src["id"], binding["id"])
            sources.identity(src)
            with self.assertRaises(ValueError):
                sources.identity(dict(src, version="main"))
            with self.assertRaises(ValueError):
                sources.identity(dict(src, terms=src["terms"].replace("/blob/", "/blob/../")))
            doc["report"]["limits"] = "overwritten"
            with self.assertRaises(ValueError):
                admission.admit(doc, binding)

    def test_material_controls(self):
        result = controls.controls()
        self.assertAlmostEqual(result["mixed_min"], 0.544763712)
        self.assertAlmostEqual(result["mixed_max"], 0.541968992)
        for pair in [((1, 0), (0, -1)), ((0, 1), (-.8, .6)), ((float("nan"), 0), (0, 1))]:
            with self.assertRaises(ValueError):
                benchmarks.compliance_modulus(*pair)
        for r in [None, True, -1.2, 1.2, float("nan")]:
            with self.assertRaises(ValueError):
                benchmarks.mass_sd(r)
        for item in (0.02, (24, "V"), (False, "m")):
            with self.assertRaises(ValueError):
                benchmarks.quantity(dict(id="x", family="bearing", bore=item))

    def test_pinned_discovery(self):
        from . import acquire
        with patch.object(acquire.verify_links, "fetch", return_value=b"def cooling(): pass") as call:
            for value in ["../source.py", "LICENSE/../x", "weights.pt", "//proxy/x.py"]:
                with self.assertRaises(ValueError):
                    acquire.inspect("sample/tool", "b"*40, [value])
            with self.assertRaises(ValueError):
                acquire.inspect("sample/tool", "main", ["x.py"])
            call.assert_not_called()
            file = acquire.inspect("sample/tool", "b"*40, ["x.py"])["files"][0]
            self.assertEqual(file["declarations"]["definitions"], {"cooling": 1})

    def test_registered_returns(self):
        for name, key in [("W21-03", "parallel_128"), ("W21-04", "UA_kW_K"), ("W21-05", "mixed_max")]:
            bundle = reg.read("knowledge/rehearsal/" + name + ".json")
            recorded = bundle["submission"]["evidence"]
            self.assertEqual(ledger.digest(bundle["submission"]), bundle["report"]["version"])
            self.assertTrue(bundle["report"]["independent_replay"] and bundle["report"]["negative_passed"])
            self.assertNotEqual(bundle["worker"], bundle["reviewer"])
            self.assertEqual(recorded["source"], "SRC-1242")
            self.assertAlmostEqual(controls.controls()[key], recorded["benchmark"]["observed"], delta=1e-5)
