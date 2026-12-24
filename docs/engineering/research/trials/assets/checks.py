"""Negative controls and dimensional checks for the two reviewed asset fixtures."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ai_service.assets import simready
from . import provider, run


class Inputs(unittest.TestCase):
    def test_revision_is_part_of_asset_identity(self):
        original = simready.NVIDIA_BEARING_URL
        second = original.replace(simready.NVIDIA_BEARING_REVISION, "a" * 40)
        result = provider.inventory(f"{original}\n{second}\n".encode())
        self.assertEqual(result["names"], 1)
        self.assertEqual(result["revisions"], 2)
        self.assertEqual(result["prior_versions_lost_by_name"], 1)
        self.assertIsNone(result["asset_level"])

    def test_reject_repeated_or_ambiguous_locator(self):
        original = simready.NVIDIA_BEARING_URL
        for second in (
            original,
            original.replace("nvidia/simready-assets", "owned/elsewhere"),
            original.replace(simready.NVIDIA_BEARING_REVISION, "main"),
        ):
            with self.subTest(other=second), self.assertRaises(ValueError):
                provider.inventory(f"{original}\n{second}".encode())

    def test_local_file_budget_and_digest(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "input"
            path.write_bytes(b"x")
            digest = sha256(b"x").hexdigest()
            self.assertEqual(run.checked_bytes(path, 1, digest), b"x")
            with self.assertRaisesRegex(ValueError, "digest"):
                provider.supplier(path)
            path.write_bytes(b"xy")
            with self.assertRaisesRegex(ValueError, "budget"):
                run.checked_bytes(path, 1, digest)

    def test_nonmatching_frame(self):
        layers = {p: (run.PACKAGE / p).read_text() for p in (run.LAYER, run.CHILD)}
        frame = {"metres_per_unit": 0.01, "up": "Z", "hand": "right"}
        self.assertEqual(run.closure(layers), 1)
        self.assertEqual(run.dimensions(layers, frame), [0.01, 0.01, 0])
        for changes in (dict(metres_per_unit=1), dict(hand="left"), dict(up="Y")):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                run.dimensions(layers, {**frame, **changes})

    def test_layer_closure(self):
        original = (run.PACKAGE / run.LAYER).read_text()
        for changed in (original.replace("payloads/", "other/"), original + "@extra@"):
            with self.assertRaises(ValueError):
                run.closure({run.CHILD: "", run.LAYER: changed})
        with self.assertRaisesRegex(ValueError, "nested"):
            run.closure({run.CHILD: "@new.usd@", run.LAYER: original})

    def test_scoped_replay(self):
        self.assertEqual(set(run.run()), {"EXP-0221", "EXP-0222"})
        self.assertEqual(set(run.run("EXP-0222")), {"EXP-0222"})
        with self.assertRaisesRegex(ValueError, "unknown asset experiment"):
            run.run("EXP-0001")

    def test_permissions_and_qualification(self):
        result = run.owned()
        self.assertEqual(result["properties"], 0)
        self.assertEqual(result["package_bytes"], 1568)
        self.assertEqual(result["bundle_transfer"], "unknown")

    def test_collision_has_own_dimensions(self):
        self.assertEqual(run.disc()["unresolved"], 3)
        with self.assertRaisesRegex(ValueError, "inertia disagree"):
            run.disc(run.SAMPLE.replace(b"0.0392125", b"0.01960625"))


if __name__ == "__main__":
    unittest.main()
