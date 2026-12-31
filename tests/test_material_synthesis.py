import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ai_service"))

from material_synthesis import MaterialSynthesisEngine


class MaterialSynthesisTests(unittest.TestCase):
    def test_synthesis_retains_input_but_refuses_unvalidated_assessment(self):
        result = MaterialSynthesisEngine.synthesize({
            "name": "Synth Alpha Alloy",
            "family": "alloy",
            "target_application": "lightweight bracket",
            "manufacturing_process": "CNC machining",
            "constituents": [
                {"symbol": "Al", "fraction": 0.86},
                {"symbol": "Mg", "fraction": 0.08},
                {"symbol": "Si", "fraction": 0.06},
            ],
        })

        self.assertEqual(result["status"], "unavailable")
        self.assertIsNone(result["viable"])
        self.assertIsNone(result["material"])
        self.assertIsNone(result["scores"]["manufacturing"])
        self.assertIsNone(result["scores"]["performance"])
        self.assertIsNone(result["scores"]["confidence"])
        self.assertEqual(result["property_status"], "unavailable")
        self.assertEqual(result["recommendations"], [])
        self.assertEqual(
            sum(item["percent"] for item in result["input"]["constituents"]),
            100.0,
        )

    def test_missing_composition_is_not_replaced_with_a_default_alloy(self):
        result = MaterialSynthesisEngine.synthesize({"name": "No composition"})
        self.assertEqual(result["input"]["constituents"], [])
        self.assertIsNone(result["material"])

    def test_composition_normalization_retains_submitted_symbols(self):
        result = MaterialSynthesisEngine.synthesize({
            "constituents": [
                {"symbol": "al", "percent": 85},
                {"element": "Mg", "fraction": 14},
                {"name": "CustomPhase", "fraction": 1},
            ],
        })
        self.assertEqual(
            result["input"]["constituents"],
            [
                {"symbol": "Al", "fraction": 0.85, "percent": 85.0},
                {"symbol": "Mg", "fraction": 0.14, "percent": 14.0},
                {"symbol": "Customphase", "fraction": 0.01, "percent": 1.0},
            ],
        )
        self.assertIsNone(result["material"])


if __name__ == "__main__":
    unittest.main()
