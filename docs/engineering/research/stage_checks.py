"""Cross-check worker coverage, scoped trials and pinned evidence."""

from copy import deepcopy
import csv
import io
import json
import unittest
from unittest.mock import patch

from . import annual, evidence as ev, library, register as reg
from .trials import revalidate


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
                self.assertTrue(
                    all(
                        context[key]
                        for key in (
                            "requirement",
                            "comparator",
                            "negative",
                            "procedure",
                            "route",
                            "boundary",
                            "limitations",
                        )
                    )
                )
                self.assertNotIn(task, seen)
                seen.add(task)
            self.assertEqual(task, row["last_worker"])
        self.assertEqual(len(seen), 10400)
        self.assertEqual(len(seen.intersection(self.plan["assignments"])), 22)

    def test_gap_and_invalid_id(self):
        proposal = library.packet(self.records, self.plan, "68.005")
        self.assertEqual(proposal["annual_case"]["status"], "partial")
        self.assertEqual(proposal["annual_case"]["planner_status"], "gap")
        self.assertEqual(set(proposal["evidence"]), {"SRC-1235", "SKL-0021"})
        packet = library.packet(self.records, self.plan, "68.012")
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
        self.assertEqual(old["assignments"]["436.011"], ["CAP-0012"])
        old["assignments"]["436.011"] = ["CAP-0022"]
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
        for key in ("DAT-0004", "DAT-0009", "DAT-0020"):
            for field in self.records[key]["eligibility"]:
                record = deepcopy(self.records[key])
                record["eligibility"][field] = True
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    reg.validate({**self.records, key: record})

    def test_metadata_inventory_is_not_an_implementation(self):
        for key in ("DAT-0004", "DAT-0020"):
            row = self.records[key]
            self.assertEqual(self.records[row["provider_id"]]["maturity"], "R1")
            for field in ("manifest_sha256", "inspector_sha256", "terms_blob"):
                record = dict(row, **{field: "0" * len(row[field])})
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    reg.validate({**self.records, key: record})

    def test_partition(self):
        totals = json.loads(annual.documents(self.records)[annual.SUMMARY])
        self.assertEqual(totals["cases"], 1040)
        self.assertEqual(sum(totals["status"].values()), 1040)
        self.assertEqual(totals["status"]["full"], 0)
        for field in ("implementation", "experiment"):
            counts = totals["cases_with"]
            self.assertEqual(counts[field + "s"] + counts["missing_" + field], 1040)

    def test_rotor_and_selected_modules(self):
        rotor = self.plan["capabilities"]["CAP-0022"]
        self.assertEqual(rotor["primary_source_id"], "SRC-0209")
        self.assertIn("Inertia.mo#", rotor["module_overrides"]["SRC-0209"]["source"])
        self.assertEqual(
            self.plan["annual_modules"]["W37-11"]["symbol"],
            rotor["module_overrides"]["SRC-0209"]["symbol"],
        )
        for name in ["W37-11", "CAP-0022", *(f"{s}.011" for s in range(436, 446))]:
            packet = library.packet(self.records, self.plan, name)
            data = packet["evidence"]
            self.assertIn("Inertia.mo#", data["SRC-0209"]["source"])
            self.assertNotIn("EXP-0116", data)
            self.assertNotIn("EXP-0117", data)
            self.assertNotIn("IdealGear", str(data["SRC-0209"]))
            row = data["EXP-0251"]
            for k, value in dict(acceleration=4, speed=12, angle=18, work=36).items():
                self.assertAlmostEqual(row["receipt"]["actual"][k], value)
            self.assertIn("zero inertia", row["negative"])
        for i, s, symbol in [
            (4, 202, "solve"),
            (9, 202, "linregress"),
            (13, 1201, "mahalanobis"),
            (14, 205, "obsv"),
            (16, 8, "root_mean_squared_error"),
            (17, 202, "svdvals"),
        ]:
            packet = library.packet(self.records, self.plan, f"W37-{i:02}")
            key = f"SRC-{s:04}"
            self.assertEqual(packet["evidence"][key]["symbol"], symbol)
            self.assertEqual(packet["annual_case"]["evidence_levels"][key], "R2")
        data = deepcopy(self.records["EXP-0251"])
        data["module_review"]["version"] = "1" * 40
        with self.assertRaises(ValueError):
            annual.module_source({**self.records, "EXP-0251": data}, "EXP-0251")

    def test_direct_transient_controls(self):
        for n in range(1, 21):
            row = annual.lookup(self.records, f"W24-{n:02}", self.ctx)
            self.assertEqual(row["experiments"], [f"EXP-{280 + n:04}"])
            self.assertEqual(self.records[row["experiments"][0]]["annual_case"], row["case"])
        life = library.packet(self.records, self.plan, "W38-14")
        self.assertIn("EXP-0233", life["evidence"])
        self.assertNotIn("SRC-0008", life["evidence"])


class Evidence(unittest.TestCase):
    def test_classification(self):
        prior = ev.select()
        key = "EXP-0251"
        suite, case = ev.definitions()[key]
        now = ev.inventory({key: (suite, case)})

        def state():
            return ev.classify(key, suite, case, now, prior)

        self.assertEqual(state(), "valid")
        prior["results"][key]["actual"]["speed"] = 0
        self.assertEqual(state(), "failed")
        prior["results"][key]["status"] = "unavailable"
        self.assertEqual(state(), "unavailable")
        now["inputs"][key] = "0" * 64
        self.assertEqual(state(), "outdated")
        now["hashes"][case["forge"][0]] = None
        self.assertEqual(state(), "incompatible")

    def test_select_rejects_change(self):
        current = ev.inventory(ev.definitions())
        for path in ["ai_service/solvers/jobs.py", reg.PREFIX + "/trials/revalidate.py"]:
            bad = deepcopy(current)
            bad["hashes"][path] = "0" * 64
            with (
                patch.object(ev, "inventory", return_value=bad),
                self.assertRaisesRegex(ValueError, "boundary drift"),
            ):
                ev.select()
        with self.assertRaises(ValueError):
            ev.approved("0" * 40)
        with (
            patch.object(reg, "fingerprint", return_value="0" * 64),
            self.assertRaisesRegex(ValueError, "receipt digest"),
        ):
            ev.approved(ev.BASE)

    def test_replay_only_changed_cases(self):
        cases = {k: v for k, v in ev.definitions().items() if k in ("EXP-0251", "EXP-0252")}
        prior = ev.select()
        prior["inputs"]["EXP-0252"] = "0" * 64
        with patch.object(
            revalidate, "run_one", side_effect=ModuleNotFoundError("missing")
        ) as runner:
            result = revalidate.replay(cases, prior)
            self.assertEqual(runner.call_count, 1)
            self.assertEqual(result["carried"], ["EXP-0251"])
            self.assertEqual(result["results"]["EXP-0252"]["status"], "unavailable")
        with patch.object(revalidate, "run_one", side_effect=AssertionError("wrong answer")):
            result = revalidate.replay(cases, prior)
            self.assertEqual(result["results"]["EXP-0252"]["status"], "failed")

    def test_versioned_observations(self):
        original = ev.approved(ev.BASE)
        for product, changed in [(ev.PREVIOUS, set()), (ev.REPAIR, {"EXP-0231", "EXP-0232"})]:
            newer = ev.approved(product)
            self.assertEqual(newer["results"].keys(), original["results"].keys())
            different = {
                key
                for key, val in newer["results"].items()
                if val["actual"] != original["results"][key]["actual"]
            }
            self.assertEqual(different, changed)
            for key in different:
                self.assertNotEqual(newer["inputs"][key], original["inputs"][key])


class Discovery(unittest.TestCase):
    def test_metadata_only(self):
        from . import discover

        record = {
            "id": 73,
            "full_name": "Lab/Shaft",
            "fork": False,
            "private": False,
            "disabled": False,
            "archived": False,
            "html_url": "https://github.com/Lab/Shaft",
        }
        data = {
            "SRC-9999": {"repository": "https://github.com/lab/shaft", "github_repository_id": 73}
        }
        self.assertEqual(next(discover.classify(data, [record]))["decision"], "registered")
        self.assertEqual(
            next(discover.classify(data, [dict(record, id=98)]))["decision"], "identity conflict"
        )
        candidates = [record, record, dict(record, fork=True), dict(record, archived=True)]
        self.assertEqual(
            [v["decision"] for v in discover.classify({}, candidates)],
            ["unreviewed lead", "duplicate response", "fork or mirror", "inactive"],
        )
        for change in [
            dict(private=True),
            dict(id=True),
            dict(html_url="https://invalid.example"),
            dict(full_name="lab/../x"),
        ]:
            with self.assertRaises(ValueError):
                list(discover.classify({}, [dict(record, **change)]))
        for raw in [b'{"items":[],"items":[]}', b" " * 524289]:
            with self.assertRaises(ValueError):
                discover.read(io.BytesIO(raw))

    def test_scoped_supplement(self):
        records = reg.register()
        case = library.packet(records, library.planning(records), "W38-14")
        self.assertIn("ecdf", case["evidence"]["SRC-0202"]["symbol"])
        self.assertEqual(case["evidence"]["SRC-0202"]["maturity"], "R3")
        self.assertEqual(records["SRC-0202"]["maturity"], "R4")
        review = reg.read("registry/annual.json")
        review["W38"]["cases"]["14"].remove("SRC-0202")
        with self.assertRaises(ValueError):
            annual.science(records, review)

    def test_main_and_original_asset_outcomes(self):
        # Current main requires the complete identity and evidence for use.
        main = ev.approved("87d74bdfa2f33cd3582ba32a1b3a93b7569efb97")
        initial = ev.approved(ev.BASE)
        for key in ("EXP-0221", "EXP-0266"):
            self.assertNotEqual(main["inputs"][key], initial["inputs"][key])
            self.assertEqual(main["results"][key]["actual"], initial["results"][key]["actual"])
        self.assertEqual(main["results"]["EXP-0221"]["actual"]["bundle_transfer"], "unknown")
        self.assertEqual(main["results"]["EXP-0266"]["actual"], {"admitted": 200, "excluded": 100})
        for revision, scope in reg.read("trials/products/diagnostics.json")["products"].items():
            receipt = ev.approved(revision)
            changed = {key for key, v in receipt["inputs"].items() if initial["inputs"][key] != v}
            self.assertEqual(changed, set(scope["changed_inputs"]))
            observations = {
                k
                for k, v in receipt["results"].items()
                if v["actual"] != initial["results"][k]["actual"]
            }
            self.assertEqual(observations, set(scope["changed_observations"]))

    def test_repair_validation_inputs(self):
        revision = "a32664bf323eac3d0cce969742111b00a366c751"
        scope = reg.read("trials/products/diagnostics.json")["products"][revision]
        previous = ev.approved(scope["relative_to"])
        current = ev.approved(revision)
        for field, label in (
            ("inputs", "changed_since_prior_repair"),
            ("hashes", "changed_paths_since_prior_repair"),
        ):
            names = previous[field].keys() | current[field].keys()
            self.assertEqual(
                sorted(k for k in names if previous[field].get(k) != current[field].get(k)),
                scope[label],
            )
        self.assertTrue(
            {
                "ai_service/solvers/integrity.py",
                "cad_service/bom_validation.py",
                "cad_service/measurement_validation.py",
            }.issubset(scope["changed_paths_since_prior_repair"])
        )
        self.assertIn("EXP-0279", scope["changed_since_prior_repair"])
        for key, value in current["results"].items():
            self.assertEqual(value["actual"], previous["results"][key]["actual"], key)
            self.assertEqual(value["status"], "pass", key)
