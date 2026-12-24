"""Cross the actual CAD Python and React TypeScript V1 codecs in fresh processes."""

import json
import subprocess
import unittest
from pathlib import Path

from cad_service.part_contract import (
    PartContractError,
    load_part_contract,
    update_occurrence_placement,
    validate_part_contract,
    verify_fixture_results,
)

ROOT = Path(__file__).resolve().parents[3]
CLI = ROOT / "experimental/core_engineering/ui/cli.mjs"


def bridge(payload, mode="contract"):
    run = subprocess.run(
        ["node", str(CLI), mode], cwd=ROOT, text=True, capture_output=True,
        input=json.dumps(payload, ensure_ascii=False, allow_nan=False), timeout=30,
    )
    if run.returncode:
        raise ValueError(json.loads(run.stderr)["error"])
    return json.loads(run.stdout)


class TestInterop(unittest.TestCase):
    def test_shared_fixture(self):
        contract = load_part_contract()
        verify_fixture_results(contract)
        first, second = contract["occurrences"]
        move = {**first["placement"], "unit": "m",
                "translation": {"x": 0.150, "y": -1e-8, "z": 1.23456789012345}}
        edited = update_occurrence_placement(contract, first["instanceId"], move)
        edited["definitions"][0]["name"] = "齿轮 ⚙ – 100 μm"
        edited["occurrences"][0]["instanceId"] = "9007199254740993"
        observed = validate_part_contract(bridge(edited))
        self.assertEqual(observed, edited)
        self.assertEqual(observed["occurrences"][1], second)
        verify_fixture_results(observed)

    def test_optional_and_null(self):
        contract = load_part_contract()
        contract["definitions"][0]["material"] = {"materialId": None, "revision": 1}
        contract["results"] = []
        self.assertEqual(validate_part_contract(bridge(contract)), contract)

    def test_prohibited_contracts(self):
        contract = load_part_contract()
        first = contract["occurrences"][0]
        for invalid, message in [
            ({"contractVersion": 2}, "unsupported"),
            ({**contract, "defaultUnit": "inch"}, "defaultUnit"),
            ({**contract, "occurrences": [first, first]}, "duplicate instanceId"),
            ({**contract, "definitions": []}, "does not match"),
        ]:
            with self.subTest(message=message):
                with self.assertRaisesRegex(PartContractError, message):
                    validate_part_contract(invalid)
                with self.assertRaisesRegex(ValueError, message):
                    bridge(invalid)

    def test_reject_lossy_boundaries(self):
        # Both codecs must reject integers that cannot round-trip through JS.
        contract = load_part_contract()
        contract["definitions"][0]["shapeRevision"] = 2**53 + 1
        with self.assertRaisesRegex(PartContractError, "safe integer"):
            validate_part_contract(contract)
        with self.assertRaisesRegex(ValueError, "safe integers"):
            bridge(contract)
        for density in ("7850", None, False, 0, -1):
            contract = load_part_contract()
            contract["definitions"][0]["material"]["densityKgM3"] = density
            with self.subTest(density=density):
                with self.assertRaisesRegex(PartContractError, "densityKgM3"):
                    validate_part_contract(contract)
                with self.assertRaisesRegex(ValueError, "densityKgM3"):
                    bridge(contract)

    def test_projection(self):
        block = {
            "dimensionsMm": [100, 20, 10], "density": 7850, "definitionId": "block",
            "shapeRevision": 3, "documentRevision": 4, "materialRevision": 2,
            "documentId": "doc-3", "materialId": "synthetic",
            "occurrences": [{"id": "a", "positionMm": [0, 0, 0]},
                            {"id": "b", "positionMm": [350, 0, 0], "revision": 2}],
        }
        self.assertEqual(bridge(block, "block"), block)
        for change, message in [
            ({"dimensionsMm": [-100, 20, 10]}, "positive"),
            ({"density": None}, "density"),
            ({"unit": "inch"}, "unsupported"),
        ]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                bridge({**block, **change}, "block")
