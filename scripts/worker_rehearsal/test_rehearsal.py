"""Run only against reviewed control code. No remote or working branch operations."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import annual, annual_schedule, returns
from scripts.worker_rehearsal import guidance, lab, preflight, recovery


class Bundle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.group = next(annual.generate())
        cls.snapshot = lab.fixture(cls.root, cls.group)
        cls.bundle = cls.snapshot["bundle"]

    def test_differential_faults_and_no_persistent_authority(self):
        for name, damaged, options in recovery.challenges(self.snapshot):
            with self.subTest(name=name):
                a, b = [preflight.rehearsal(self.root, self.group, damaged, flag, **options)
                        for flag in (False, True)]
                self.assertEqual(a, b)
                self.assertEqual(a["result"], "hold")
                self.assertEqual(a["branch"], "fixture/" + a["id"])
                self.assertTrue(a["repair"])
                self.assertNotIn("checked", a)
        self.assertFalse(lab.git(self.root, "for-each-ref"))
        self.assertFalse(lab.git(self.root, "remote"))

    def test_valid_equivalence_and_request_cost(self):
        costs = [Counter(), Counter()]
        a, b = [preflight.rehearsal(self.root, self.group, self.snapshot, bool(i), cost=costs[i])
                for i in range(2)]
        self.assertEqual(a, b)
        self.assertEqual(len(a["checked"]), 21)
        self.assertEqual(costs[1]["pages"], 2)
        self.assertEqual(costs[1]["roles"], 1)
        self.assertLess(sum(costs[1].values()), sum(costs[0].values()))
        denied = recovery.refresh(self.root, self.group, [], permission="read")[0]
        self.assertEqual(denied["result"], "hold")
        again, duplicates = recovery.refresh(self.root, self.group, ["late", "early", "early"])
        self.assertEqual(duplicates, 2)
        self.assertEqual(again, a)

    def test_bundle_data_only_and_immutable_recheck(self):
        head = self.snapshot["entries"][-1]["head"]
        self.assertEqual(len(preflight.inspect_workers(self.root, self.group, self.bundle, candidate=head)), 20)
        for change in ("duplicate", "short", "stale", "missing", "extra", "branch", "bool"):
            damaged = deepcopy(self.bundle)
            workers = damaged["workers"]
            if change == "duplicate":
                workers["68.002"][1] = workers["68.001"][1]
            elif change == "short":
                workers["68.001"][1] = head[:8]
            elif change == "stale":
                damaged["base"] = head
            elif change == "missing":
                workers.pop("68.001")
            elif change == "extra":
                workers["unrelated"] = [40, head]
            elif change == "branch":
                workers["68.001"][1] = "origin/main"
            else:
                workers["68.001"][0] = True
            with self.subTest(change=change), self.assertRaises(ValueError):
                preflight.inspect_workers(self.root, self.group, damaged)
        self.assertEqual(len(preflight.inspect_workers(self.root, self.group, self.bundle)), 20)

    def test_overlap_and_dropped_claim(self):
        group = deepcopy(self.group)
        group[1]["scope"].append(group[0]["scope"][0].upper() + "/nested")
        with self.assertRaisesRegex(ValueError, "Conflict"):
            annual_schedule.shared_paths(group)
        damaged = deepcopy(self.snapshot)
        damaged["entries"].pop(9)
        self.assertEqual(preflight.rehearsal(self.root, self.group, damaged)["result"], "hold")

    def test_cleanup_and_package(self):
        self.assertEqual(set(recovery.graph(self.root)), {"cleanup", "package", "fork"})

    def test_no_local_cursor_after_restart(self):
        # Interrupt in another temporary directory, then restore Git plus the durable evidence.
        with TemporaryDirectory() as folder:
            root = Path(folder)
            snapshot = lab.fixture(root, self.group)
            path = root / ".git/snapshot.json"
            raw = path.read_bytes()
            self.assertEqual(snapshot, returns.parse(raw))
            path.write_bytes(raw[:len(raw)//2])
            with self.assertRaises(ValueError):
                recovery.refresh(root, self.group, [])
            path.write_bytes(raw)
            (root / ".git/untrusted-cursor").write_text("complete")
            result, _ = recovery.refresh(root, self.group, [])
            self.assertEqual(result["checked"], [r["id"] for r in self.group])
            self.assertEqual(path.read_bytes(), raw)


class Guidance(unittest.TestCase):
    def test_masks_and_mutation(self):
        row = next(annual.generate())[0]
        self.assertEqual(guidance.combinations(row)["masks"], {"missing": 15, "guidance only": 1})

        def mutate(r):
            r["scope"].clear()
            return guidance.synthetic(r, "skills")

        with self.assertRaisesRegex(ValueError, "mutated"):
            guidance.advice(row, "skills", mutate)
        self.assertTrue(row["scope"])
        for change in (dict(limits=[" "]), dict(evidence=["a"*4097]), dict(steps=["\ud800"])):
            with self.assertRaises(ValueError):
                guidance.validate(row, "checks", guidance.synthetic(row, "checks") | change)

    def test_witness_and_sample_roles(self):
        groups = list(annual.generate())
        picks = guidance.samples(groups)
        self.assertEqual(len(picks), 38)
        self.assertEqual(len({r["track"] for _, r in picks}), 9)
        self.assertEqual(guidance.all_rows(groups, {})["core"], 10400)
        self.assertNotEqual(guidance.contract(groups[:1]), guidance.contract(groups[1:2]))
