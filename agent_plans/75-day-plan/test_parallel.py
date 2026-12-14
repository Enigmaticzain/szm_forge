"""Fast checks of review handoffs. No network or changes to a checkout."""
from io import BytesIO
import re
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import build_kit
import parallel as p


class ParallelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards, cls.release = p.read_plan()
        cls.text = (p.ROOT / "PARALLEL.md").read_text(encoding="utf-8")

    def test_rounds_and_width(self):
        levels, width = p.size_graph(self.cards)
        self.assertEqual((len(set(levels.values())), max(p.Counter(levels.values()).values()), width),
                         (57, 7, 12))
        index = (p.ROOT / "WORK_SETS.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| (\d\d) \| ([^|]+)\|", index, re.M)
        ids = [(n, int(i)) for i, column in rows for n in re.findall(r"\b\d{3}\b", column)]
        self.assertEqual(sorted(ids), sorted(levels.items()))
        self.assertEqual(len(re.findall(r"^## SET \d+ ", index, re.M)), 17)

    def test_transitive_dependency_between_different_rounds(self):
        graph = {k: {"Prerequisite IDs": v} for k, v in
                 (("a", ""), ("b", "a"), ("c", "b"), ("d", "b"), ("e", "a"), ("f", "a"))}
        self.assertEqual(p.size_graph(graph)[1], 4)
        self.assertEqual(p.size_graph(dict(list(graph.items())[:3]))[1], 1)

    def test_each_job_has_a_separate_output_and_fixed_target(self):
        jobs = p.parse_jobs(self.text, self.cards)
        self.assertEqual(len(jobs), 24)
        for key, item in jobs.items():
            with self.subTest(job=key):
                prompt = p.brief(key, item, self.cards, self.release, "Keep progress unchanged.")
                self.assertIn(p.TARGETS[item[1]], prompt)
                self.assertIn(f"{key}/{item[2]}", prompt)
                self.assertIn("Keep progress unchanged.", prompt)

    def test_reject_duplicate_output_or_invalid_parent(self):
        for before, after in (("workflows.md", "routing.diff"), ("| 007 |", "| 999 |"),
                              ("| P11 |", "| P10 |"), ("| #51 |", "| #99 |")):
            with self.subTest(before=before), self.assertRaises(ValueError):
                p.parse_jobs(self.text.replace(before, after, 1), self.cards)

    def test_refuse_unverified_or_changed_records(self):
        with self.assertRaises(ValueError):
            p.verify_snapshot(self.cards, dict(self.release, approved_base=None))
        with patch.object(p.subprocess, "run") as run:
            run.return_value.returncode = 1
            with self.assertRaises(ValueError):
                p.verify_snapshot(self.cards, self.release)
            run.side_effect = [p.subprocess.CompletedProcess([], 0), p.subprocess.CompletedProcess([], 1)]
            with self.assertRaises(ValueError):
                p.verify_snapshot(self.cards, self.release)

    def test_offline_handoff(self):
        output = BytesIO()
        with ZipFile(output, "w") as archive:
            build_kit.build(archive)
        with ZipFile(output) as archive:
            names = archive.namelist()
            self.assertEqual(len(set(names)), len(names))
            self.assertEqual(sum(n.startswith("assignments/") for n in names), 150)
            for name in build_kit.REVIEW_FILES:
                self.assertEqual(archive.read(name), (p.ROOT / name).read_bytes())
            self.assertIn('href="PARALLEL.md"', archive.read("index.html").decode())
            self.assertIn("evidence/001-002-independent-review-2026-12-14.md", names)


if __name__ == "__main__":
    unittest.main()
