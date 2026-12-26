"""Unit tests for the versioned family generator (Assignment 14.001)."""

from __future__ import annotations

import unittest

from cad_service.family_generator import (
    FAMILY_RECIPES,
    FamilyValidationError,
    ShapeCache,
    generate_variant,
    regenerate_variants,
)


class TestFamilyGenerator(unittest.TestCase):
    def test_two_families_registered_with_persistent_ids(self) -> None:
        self.assertIn("family.fastener.hex_bolt", FAMILY_RECIPES)
        self.assertIn("family.fastener.washer", FAMILY_RECIPES)
        self.assertEqual(len(FAMILY_RECIPES), 2)

    def test_deterministic_generation_and_deduplication(self) -> None:
        cache = ShapeCache()
        requests = [
            {"family_id": "family.fastener.hex_bolt", "params": {"size": "M8", "length": 30.0}},
            {"family_id": "family.fastener.hex_bolt", "params": {"size": "M12", "length": 50.0}},
            {"family_id": "family.fastener.washer", "params": {"size": "M8"}},
            {"family_id": "family.fastener.washer", "params": {"size": "M12"}},
        ]
        run1 = regenerate_variants(requests, cache=cache)
        run2 = regenerate_variants(requests, cache=cache)

        self.assertEqual(
            sorted(r["recipe_hash"] for r in run1),
            sorted(r["recipe_hash"] for r in run2),
        )
        self.assertEqual(
            [r["bounds_mm"] for r in run1],
            [r["bounds_mm"] for r in run2],
        )
        self.assertTrue(all(not r["cache_hit"] for r in run1))
        self.assertTrue(all(r["cache_hit"] for r in run2))
        self.assertEqual(cache.misses, 4)
        self.assertEqual(cache.hits, 4)
        self.assertEqual(len(cache), 4)

    def test_unit_conversion_preserves_authored_parameters(self) -> None:
        v_mm = generate_variant(
            "family.fastener.hex_bolt",
            {"size": "M8", "length": 30.0},
            units={"length": "mm"},
        )
        v_cm = generate_variant(
            "family.fastener.hex_bolt",
            {"size": "M8", "length": 3.0},
            units={"length": "cm"},
        )
        v_m = generate_variant(
            "family.fastener.hex_bolt",
            {"size": "M8", "length": 0.03},
            units={"length": "m"},
        )
        self.assertEqual(v_mm["recipe_hash"], v_cm["recipe_hash"])
        self.assertEqual(v_mm["recipe_hash"], v_m["recipe_hash"])
        self.assertEqual(v_mm["bounds_mm"], v_cm["bounds_mm"])
        self.assertEqual(v_cm["authored_parameters"]["length"], {"value": 3.0, "unit": "cm"})
        self.assertEqual(v_m["authored_parameters"]["length"], {"value": 0.03, "unit": "m"})
        self.assertEqual(v_cm["canonical_parameters_mm"]["length"], 30.0)

    def test_pitch_edit_invalidates_cache_key(self) -> None:
        v_coarse = generate_variant(
            "family.fastener.hex_bolt",
            {"size": "M8", "length": 30.0, "pitch": 1.25},
        )
        v_fine = generate_variant(
            "family.fastener.hex_bolt",
            {"size": "M8", "length": 30.0, "pitch": 1.0},
        )
        self.assertNotEqual(v_coarse["recipe_hash"], v_fine["recipe_hash"])
        self.assertNotEqual(v_coarse["cache_key"], v_fine["cache_key"])

    def test_kernel_version_and_mode_invalidate_cache_key(self) -> None:
        v1 = generate_variant(
            "family.fastener.washer",
            {"size": "M8"},
            kernel_version="manifold-1",
            representation_mode="simplified",
        )
        v2 = generate_variant(
            "family.fastener.washer",
            {"size": "M8"},
            kernel_version="manifold-2",
            representation_mode="simplified",
        )
        v3 = generate_variant(
            "family.fastener.washer",
            {"size": "M8"},
            kernel_version="manifold-1",
            representation_mode="helical",
        )
        self.assertEqual(v1["recipe_hash"], v2["recipe_hash"])
        self.assertEqual(v1["recipe_hash"], v3["recipe_hash"])
        self.assertNotEqual(v1["cache_key"], v2["cache_key"])
        self.assertNotEqual(v1["cache_key"], v3["cache_key"])

    def test_validation_errors_before_builder(self) -> None:
        called = False

        def sentinel_builder(recipe, canonical):
            nonlocal called
            called = True
            return {}

        with self.assertRaises(FamilyValidationError) as ctx:
            generate_variant("family.fastener.hex_bolt", {"size": "M99", "length": 30.0}, builder=sentinel_builder)
        self.assertEqual(ctx.exception.code, "unsupported_size")
        self.assertFalse(called)

        with self.assertRaises(FamilyValidationError) as ctx:
            generate_variant("family.fastener.hex_bolt", {"size": "M8", "length": 2.0}, builder=sentinel_builder)
        self.assertEqual(ctx.exception.code, "out_of_range")
        self.assertFalse(called)

        with self.assertRaises(FamilyValidationError) as ctx:
            generate_variant("family.fastener.hex_bolt", {"size": "M8", "length": 500.0}, builder=sentinel_builder)
        self.assertEqual(ctx.exception.code, "out_of_range")
        self.assertFalse(called)

        with self.assertRaises(FamilyValidationError) as ctx:
            generate_variant("family.fastener.unknown", {"size": "M8"}, builder=sentinel_builder)
        self.assertEqual(ctx.exception.code, "unknown_family")
        self.assertFalse(called)

        with self.assertRaises(FamilyValidationError) as ctx:
            generate_variant(
                "family.fastener.hex_bolt",
                {"size": "M8", "length": 30.0},
                units={"length": "furlong"},
                builder=sentinel_builder,
            )
        self.assertEqual(ctx.exception.code, "unsupported_unit")
        self.assertFalse(called)


if __name__ == "__main__":
    unittest.main()
