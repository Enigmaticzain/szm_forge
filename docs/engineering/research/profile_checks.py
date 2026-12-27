"""Source-only selection tests, plus rollback and carry controls. Never import a mutation."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import evidence as ev, profiles, register as reg
from .trials import revalidate


class ProfileSelection(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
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
            self.original + "\nCATALOGUE_EDITION = 7\ndef label_only():\n    return 'M8'\n"
        )
        self.assertEqual(self.choose(), self.known)
        self.assertNotEqual(reg.fingerprint(self.path), before)
        suite, case = ev.definitions()[self.key]
        prior = ev.select()
        with patch.object(reg, "ROOT", self.root):
            now = ev.inventory({self.key: (suite, case)})
        # Isolate the changed module, keeping runner identities from the real checkout.
        self.assertEqual(now["hashes"][profiles.ROOTS[self.key][0]], reg.fingerprint(self.path))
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
                "extrude_polygon(poly, float(height))", "extrude_polygon(poly, 2*height)"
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
            self.assertEqual(ev.classify(key, "mechanics", case, historical, repaired), "regressed")
        self.assertGreater(historical["results"][self.key]["actual"]["installed_peak"], 10)
        self.assertEqual(set(combined["results"][self.key]["actual"].values()), {0})
        self.assertTrue(combined["results"][self.key]["negative_passed"])

    def test_ambiguous_signature_fails_closed(self):
        self.rules[self.key] *= 2
        self.assertEqual(self.choose(), "unqualified")
