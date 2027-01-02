"""Source-only selection tests, plus rollback and carry controls. Never import a mutation."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import evidence as ev, profiles, register as reg
from .trials import revalidate
from .trials.products import owner


class ProfileSelection(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve(strict=True)
        self.key = "EXP-0231"
        self.rules = reg.read(profiles.REVIEW)
        for name in [profiles.ROOTS[self.key][0], *profiles.REQUIRED[self.key]]:
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes((reg.ROOT / name).read_bytes())
        self.path = self.root / profiles.ROOTS[self.key][0]
        self.original = self.path.read_text()
        self.known = self.choose()
        self.assertIn(self.known, {"historical-interference", "fixed-placement"})

    def choose(self):
        return profiles.identify(self.root, self.key, reg.HERE, self.rules)

    def test_inert_addition_still_requires_new_receipt(self):
        before = reg.fingerprint(self.path)
        self.path.write_text(
            self.original
            + "\nCATALOGUE_EDITION = 7\ndef label_only():\n    return 'M8'\n"
        )
        self.assertEqual(self.choose(), self.known)
        self.assertNotEqual(reg.fingerprint(self.path), before)
        suite, case = ev.definitions()[self.key]
        prior = ev.select()
        with patch.object(reg, "ROOT", self.root):
            now = ev.inventory({self.key: (suite, case)})
        # Isolate the changed module, keeping runner identities from the real checkout.
        self.assertEqual(
            now["hashes"][profiles.ROOTS[self.key][0]], reg.fingerprint(self.path)
        )
        with patch.object(reg, "fingerprint", side_effect=self.fingerprint):
            live = ev.inventory({self.key: (suite, case)})
        self.assertEqual(ev.classify(self.key, suite, case, live, prior), "outdated")

    def fingerprint(self, path):
        from hashlib import sha256

        return sha256(
            (self.path if path.name == "standard_parts.py" else path).read_bytes()
        ).hexdigest()

    def test_mixed_fault_helper_and_binding_mutations(self):
        for bad in [
            self.original.replace("theta2 =", "theta2 = 0.25 +", 1),
            self.original.replace("n_flank = 12", "n_flank = 11", 1),
            self.original.replace(
                "extrude_polygon(poly, float(height))",
                "extrude_polygon(poly, 2*height)",
            ),
            self.original.replace("import math\n", "import cmath as math\n", 1),
            self.original + "\ngear_polygon = None\n",
            self.original + "\ndef unrelated(x=gear_metadata(1,1,1)):\n    return x\n",
            self.original + "\ndef build_gear_pair(): pass\n",
            self.original + "\nif\n",
        ]:
            with self.subTest(tail=bad[-45:]):
                self.assertNotEqual(self.original, bad)
                self.path.write_text(bad)
                self.assertEqual(self.choose(), "unqualified")

    def test_sketch_route_rebinding(self):
        key = "EXP-0232"
        for name in [profiles.ROOTS[key][0], *profiles.REQUIRED[key], "cad_service/main.py"]:
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes((reg.ROOT / name).read_bytes())
        clean = path.read_text(encoding="utf-8")

        def choose(extra):
            path.write_text(clean + "\n" + extra + "\n", encoding="utf-8")
            return profiles.identify(self.root, key, reg.HERE, self.rules)

        baseline = choose("")
        self.assertIn(baseline, {"historical-duplicate", "duplicate-reported"})
        self.assertEqual(choose("# unrelated comment"), baseline)
        for extra in (
            "_HAS_KERNEL_SKETCH = False", "_solve_kernel_sketch = None",
            "del _KernelSketch", "import math as _InvalidProfile", "from math import *",
            "try:\n    raise RuntimeError()\nexcept RuntimeError as _KernelSketch:\n    pass",
            "match 1:\n    case _KernelSketch: pass",
            "match []:\n    case [*_KernelSketch]: pass",
            "match {}:\n    case {**_KernelSketch}: pass",
        ):
            with self.subTest(binding=extra):
                self.assertEqual(choose(extra), "unqualified")

    def test_unknown_not_run_or_carried(self):
        prior = ev.select()
        (self.root / "cad_service/__init__.py").write_text("CONFIG=1\n")
        self.assertEqual(self.choose(), "unqualified")
        base = reg.read("trials/mechanics/cases.json")[0]
        with patch.object(reg, "ROOT", self.root):
            case = ev.variant(base)
        self.assertEqual(case["variant"], "unqualified")
        with patch.object(revalidate, "run_one") as runner:
            got = revalidate.replay({self.key: ("mechanics", case)}, prior)
        runner.assert_not_called()
        self.assertEqual(got["results"][self.key]["status"], "unqualified")
        self.assertFalse(got["carried"])

    def test_repair_cannot_downgrade_to_counterexample(self):
        historical = ev.approved(ev.BASE)
        repaired = ev.approved(ev.REPAIR)
        combined = ev.approved("691965f599d3b6839b78db01a04bebcb4a583ca1")
        self.assertEqual(repaired["variants"], combined["variants"])
        self.assertNotEqual(
            repaired["hashes"]["cad_service/standard_parts.py"],
            combined["hashes"]["cad_service/standard_parts.py"],
        )
        for key in profiles.ROOTS:
            case = deepcopy(ev.definitions()[key][1])
            case["variant"] = historical["variants"][key]
            # Optional product modules must resolve from the rollback tree.
            with patch.object(
                reg, "valid_path", side_effect=historical["hashes"].__contains__
            ):
                self.assertEqual(
                    ev.classify(key, "mechanics", case, historical, repaired),
                    "incompatible" if key == "EXP-0232" else "regressed",
                )
            # The old sketch receipt lacks the route's full dependency set.
            # A rollback with all inputs present must still detect both regressions.
            rollback = ev.inventory({key: ("mechanics", case)})
            self.assertEqual(ev.classify(key, "mechanics", case, rollback, repaired),
                             "regressed")
        self.assertGreater(
            historical["results"][self.key]["actual"]["installed_peak"], 10
        )
        self.assertEqual(set(combined["results"][self.key]["actual"].values()), {0})
        self.assertTrue(combined["results"][self.key]["negative_passed"])

    def test_ambiguous_signature_fails_closed(self):
        self.rules[self.key] *= 2
        self.assertEqual(self.choose(), "unqualified")

    def test_combined_and_owner_evidence(self):
        scopes = reg.read(ev.PRODUCTS + "diagnostics.json")["products"]
        for revision in (
            "ff73ca64526cb29b796ae9584efe8f7393f80638",
            "691965f599d3b6839b78db01a04bebcb4a583ca1",
            "18867c4aeb29e6c5cf91f1c3c017e1b2154c5723",
            "58975eff27ca11dc01a7a463d7f63740a73b70bb",
            owner.OWNER,
        ):
            scope = scopes[revision]
            previous = ev.approved(scope["relative_to"])
            current = ev.approved(revision)
            with self.subTest(product=revision):
                for field, label in (("inputs", "rerun"), ("hashes", "changed_paths")):
                    a, b = previous[field], current[field]
                    delta = sorted(
                        k for k in a.keys() | b.keys() if a.get(k) != b.get(k)
                    )
                    self.assertEqual(delta, scope[label])
                self.assertEqual(current["variants"], previous["variants"])
                self.assertFalse(current["carried"])
                self.assertEqual(current["results"].keys(), previous["results"].keys())
                for key, obs in current["results"].items():
                    self.assertEqual(obs["status"], "pass")
                    if "rejection" in obs:
                        self.assertTrue(obs["rejection"].strip())
                    else:
                        self.assertTrue(obs["negative_passed"])
                    ignored = {"duration_ns", "peak_bytes", "python_peak_bytes"}
                    self.assertEqual(
                        {k: v for k, v in obs.items() if k not in ignored},
                        {
                            k: v
                            for k, v in previous["results"][key].items()
                            if k not in ignored
                        },
                    )
                if revision.startswith("ff73"):
                    self.assertEqual(
                        scope["rerun"],
                        [f"EXP-{n:04}" for n in (201, 202, 232, 243, 273, 277)],
                    )
                elif revision.startswith("6919"):
                    self.assertEqual(list(scope["pre_update_failed"]), ["EXP-0231"])
                else:
                    probes = scope["assembly_probes"]
                    self.assertEqual(set(probes), {"mesh", "exact"})
                    for field in (
                        "mass_kg",
                        "volume_mm3",
                        "center_mm",
                        "inertia_kg_m2",
                    ):
                        self.assertEqual(probes["mesh"][field], probes["exact"][field])
                    for report in probes.values():
                        self.assertTrue(report["all_refused"])
                        observations = report["observations"]
                        self.assertEqual(
                            set(observations),
                            {"mass_kg", "volume_mm3", "center_of_mass_mm"},
                        )
                        self.assertTrue(
                            all(v["status"] == 422 for v in observations.values())
                        )

    def test_dependency_manifest_drift_is_unqualified(self):
        research = self.root / "research"
        (research / "trials").mkdir(parents=True)
        for name in ("requirements.txt", "trials/environment.json"):
            (research / name).write_bytes((reg.HERE / name).read_bytes())
        for name in ("requirements.txt", "trials/environment.json"):
            path = research / name
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            self.assertEqual(
                profiles.identify(self.root, self.key, research, self.rules),
                "unqualified",
            )
            path.write_bytes(original)
            self.assertEqual(
                profiles.identify(self.root, self.key, research, self.rules), self.known
            )

    def test_owner_disagreement_requires_investigation(self):
        receipt = ev.approved(owner.OWNER)
        inputs = {
            path: digest
            for path, digest in receipt["hashes"].items()
            if not path.startswith(reg.PREFIX + "/")
        }
        # A synthetic, offline record tests the comparison. The CLI uses only pinned Git bytes.
        primary = dict(list(inputs.items())[:83])
        observations = {
            key: deepcopy(row["actual"]) for key, row in receipt["results"].items()
        }
        fixture = dict(
            productInputs=primary,
            environment=reg.fingerprint(reg.HERE / "trials/environment.json"),
            observations=observations,
        )
        expected = set(observations)
        self.assertEqual(owner.compare(receipt, fixture, expected)["inputs"], 83)
        wrong = dict(primary)
        wrong[next(iter(primary))] = "0" * 64
        with self.assertRaisesRegex(ValueError, "owner input"):
            owner.compare(receipt, dict(fixture, productInputs=wrong), expected)
        with self.assertRaisesRegex(ValueError, "owner case set"):
            owner.compare(receipt, fixture, expected - {self.key})
        observations[self.key]["installed_peak"] = 1.0
        with self.assertRaisesRegex(ValueError, "owner outcome EXP-0231"):
            owner.compare(receipt, fixture, expected)
