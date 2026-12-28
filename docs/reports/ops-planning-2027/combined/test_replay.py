"""Offline checks for the combined-tree replay evidence. Does not invoke product code."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

import replay


def check(doc):
    if doc["pins"] != replay.PINS or doc["planning_basis"] != replay.PLAN:
        raise ValueError("Review changed revision")
    for label in ("main+157", "234+156", "234+158", "main+160"):
        item = doc["pairs"][label]
        expected = [replay.CAD] if label == "main+160" else []
        if item["conflicts"] != expected or item.get("regions", 0) != (4 if expected else 0):
            raise ValueError("Unreviewed conflict")
    r = doc["research"]
    gear = r["gear"]
    metrics = {"installed_peak", "odd_peak", "fixed_center_peak", "refinement_delta"}
    if not (
        r["full"] == 108
        and r["carried"] == 89
        and len(r["rerun"]) == len(set(r["rerun"])) == 19
        and r["changed_paths"] == ["cad_service/main.py", "cad_service/measurement_validation.py"]
        and r["normalized_sha256"] == "afd77118e760e9011e999f2a889499dfe0d2cc19dd6dc0552d6b639c2be64946"
        and r["prior"] == replay.PRIOR
        and r["historical_failure"]["status"] == "failed"
        and r["variant"] == "fixed-placement"
        and r["changed_variant"] == "unqualified"
        and gear["status"] == "pass"
        and gear["negative_passed"]
        and set(gear["actual"]) == metrics
        and all(value == 0 for value in gear["actual"].values())
    ):
        raise ValueError("Research disagreement")
    for name, representation, passed, skipped, subtests in (
        ("mesh", "triangulated_solid", 575, 12, 302),
        ("exact", "exact_brep", 586, 1, 307),
    ):
        row = doc["cad"][name]
        probe = row["probe"]
        if not (
            row["counts"] == {"passed": passed, "skipped": skipped, "subtests passed": subtests}
            and ("cadquery" in row["versions"]) == (name == "exact")
            and probe["representation"] == representation
            and probe["center_mm"] == [0, 0, 0]
            and abs(probe["volume_mm3"] - 72000) < 1e-6
            and abs(probe["mass_kg"] - 0.54) < 1e-12
            and probe["all_refused"]
            and len(probe["observations"]) == 3
            and {key: v["injected"] for key, v in probe["observations"].items()}
            == {"center_of_mass_mm": [1100, 0, 0], "mass_kg": 80, "volume_mm3": 1}
            and all(
                v["status"] == 422 and v["calls"] == 1 and not v["matches_clean"]
                for v in probe["observations"].values()
            )
        ):
            raise ValueError("CAD evidence changed")


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(Path(__file__).with_name("observed.json").read_text())

    def test_recorded(self):
        check(self.doc)

    def test_unreviewed_input_and_false_pass(self):
        for path, value in (
            (["pins", "refs/pull/158/head"], "0" * 40),
            (["pairs", "main+160", "regions"], 3),
            (["research", "variant"], "historical"),
            (["research", "changed_variant"], "fixed-placement"),
            (["research", "gear", "negative_passed"], False),
            (["research", "carried"], 90),
            (["research", "normalized_sha256"], "0" * 64),
            (["cad", "mesh", "counts", "skipped"], 13),
            (["cad", "exact", "probe", "observations", "mass_kg", "status"], 200),
            (["cad", "mesh", "probe", "mass_kg"], 5),
            (["cad", "exact", "probe", "all_refused"], False),
        ):
            doc = deepcopy(self.doc)
            parent = doc
            for key in path[:-1]:
                parent = parent[key]
            parent[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                check(doc)


if __name__ == "__main__":
    unittest.main()
