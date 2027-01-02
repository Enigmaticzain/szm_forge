"""Offline evidence checks. Run with python3.12 -B -m unittest docs.engineering.research.lookup_checks."""
from hashlib import sha1, sha256
import json
import os
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import catalog, history, lookup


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

    def test_lookup_keeps_metadata_after_product_edit_but_replay_refuses(self):
        original = Path.read_bytes
        path = lookup.ROOT / "cad_service/standard_parts.py"

        def edited(file):
            return original(file) + (b"\n# changed product\n" if file == path else b"")

        with patch.object(Path, "read_bytes", edited):
            book = lookup.Lookup()
            for key in ("14.001", "14B.001", "78.002"):
                packet = book.find(key)
                self.assertEqual(packet["replay"]["affected"]["EXP-0007"], "outdated")
                self.assertTrue(packet["negative"])
            self.assertNotIn("receipt", book.records["EXP-0007"])
            self.assertEqual(len(book.queue()), 645)
            with self.assertRaisesRegex(ValueError, "boundary drift"):
                lookup.reg.register()

    def test_pilot_changes_block_carry(self):
        evidence = lookup.evidence
        cases = evidence.definitions()
        prior = evidence.approved(lookup.CONTROL)
        for key, directory, count in (("EXP-0002", "step_replay", 2),
                                      ("EXP-0003", "simready_manifest", 6),
                                      ("EXP-0221", "simready_manifest", 6)):
            suite, case = cases[key]
            inputs = [p for p in evidence.dependencies(suite, case)
                      if p.startswith("tests/fixtures/" + directory + "/")]
            self.assertEqual(len(inputs), count)
            for name in inputs:
                with self.subTest(path=name):
                    real = lookup.reg.fingerprint
                    with patch.object(lookup.reg, "fingerprint", lambda p:
                                      "0" * 64 if p == lookup.ROOT / name else real(p)):
                        now = evidence.inventory({key: cases[key]})
                    self.assertEqual(evidence.classify(key, suite, case, now, prior), "outdated")
                    now["hashes"][name] = None
                    self.assertEqual(evidence.classify(key, suite, case, now, prior), "incompatible")

    def test_missing_product_fixtures_preserve_metadata_only(self):
        missing = {lookup.ROOT / "tests/fixtures" / p for p in
                   ("step_replay/plate_100x60x6_h9.step", "simready_manifest/policy.json")}
        is_file, read_bytes = Path.is_file, Path.read_bytes

        def read(path):
            if path in missing:
                raise FileNotFoundError(path)
            return read_bytes(path)

        with (patch.object(Path, "is_file", lambda p: p not in missing and is_file(p)),
              patch.object(Path, "read_bytes", read)):
            book = lookup.Lookup()
            for job in ("14.003", "14.001", "78.002"):
                packet = book.find(job)
                for exp in ("EXP-0002", "EXP-0201", "EXP-0003", "EXP-0221"):
                    self.assertEqual(packet["replay"]["affected"][exp], "incompatible")
                self.assertTrue(packet["fallback"])
            with self.assertRaisesRegex(ValueError, "boundary drift"):
                lookup.evidence.select()

    def test_windows_default_encoding(self):
        read = Path.read_text

        def windows(path, encoding=None, errors=None):
            return read(path, encoding=encoding or "cp1252", errors=errors)

        lookup.python_symbols.cache_clear()
        lookup.location.cache_clear()
        with patch.object(Path, "read_text", windows):
            book = lookup.Lookup()
            self.assertTrue(book.find("14.001")["callers"])
            self.assertEqual(len(book.find("14B.001")["workers"]), 4)

    def test_shared_dependencies_invalidate_each_consumer(self):
        ev = lookup.evidence
        prior = ev.approved(lookup.CONTROL)
        cases = ev.definitions()
        for name, expected in (
            ("ai_service/assets/permissions.py", {"EXP-0003", "EXP-0221"}),
            ("ai_service/solvers/linalg.py", {"EXP-0211", "EXP-0212"}),
        ):
            original = lookup.reg.fingerprint
            with patch.object(lookup.reg, "fingerprint", lambda p:
                              "0" * 64 if p == lookup.ROOT / name else original(p)):
                now = ev.inventory(cases)
            for key in expected:
                self.assertEqual(ev.classify(key, *cases[key], now, prior), "outdated")

    def test_route_helpers_invalidate_all_six_consumers(self):
        ev = lookup.evidence
        cases = {k: v for k, v in ev.definitions().items() if "cad_service/main.py" in v[1]["forge"]}
        self.assertEqual(set(cases), {"EXP-" + n for n in ("0201", "0202", "0232", "0243", "0273", "0277")})
        prior = ev.approved(lookup.CONTROL)
        fingerprint = lookup.reg.fingerprint
        for module in ("plate", "bounds", "contact_classification", "assembly_report",
                       "capability", "thread_records", "input_guard", "material_trace"):
            path = lookup.ROOT / "cad_service" / (module + ".py")
            for digest, reason in (("0" * 64, "outdated"), (None, "incompatible")):
                with self.subTest(module=module, reason=reason), patch.object(
                    lookup.reg, "fingerprint", lambda p: digest if p == path else fingerprint(p)
                ):
                    now = ev.inventory(cases)
                    for key, (suite, case) in cases.items():
                        self.assertEqual(ev.classify(key, suite, case, now, prior), reason)

    def test_historical_git_environment_and_tree_access(self):
        with (patch.dict(os.environ, dict.fromkeys(history.LOCAL_GIT, "/foreign")),
              patch.object(history.subprocess, "check_output", return_value=b"") as call):
            history.git("ls-tree", "HEAD")
            env = call.call_args.kwargs["env"]
            self.assertFalse(history.LOCAL_GIT.intersection(env))
            self.assertEqual(env["GIT_NO_LAZY_FETCH"], "1")
            history.git("ls-tree", "HEAD", fetch_trees=True)
            self.assertEqual(call.call_args.kwargs["env"]["GIT_NO_LAZY_FETCH"], "0")

    def test_architecture_urls_use_posix_paths_on_windows(self):
        arc = lookup.reg.read("manifest.json")["architecture_review"]
        with (patch.object(catalog, "Path", PureWindowsPath),
              patch.object(catalog, "git_bytes", side_effect=RuntimeError("reached git")) as call,
              self.assertRaisesRegex(RuntimeError, "reached git")):
            catalog.check_architecture(arc)
        self.assertNotIn(chr(92), call.call_args.args[1])

    def test_checkpoint_restart_has_its_own_tolerance(self):
        from .trials.transients import run
        loads = json.loads

        def rounded(text):
            state = loads(text)
            state["y"] = round(state["y"], 8)
            return state

        self.assertLessEqual(run.checkpoint()["delta"], 1e-10)
        with patch.object(run.json, "loads", rounded), self.assertRaisesRegex(AssertionError, "replay drift"):
            run.checkpoint()
        ev = lookup.evidence
        receipt = ev.approved(lookup.CONTROL)["results"]["EXP-0299"]
        receipt["actual"]["delta"] = 2e-10
        with self.assertRaisesRegex(ValueError, "observation delta"):
            lookup.reg.check_result(ev.definitions()["EXP-0299"][1], receipt)
