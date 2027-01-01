"""Exercise the supplier boundary without retrieving or evaluating supplier content."""

from decimal import Decimal
import unittest
from unittest.mock import patch

from . import dependencies as dep


class Dependencies(unittest.TestCase):
    def test_manifest_roles_and_declared_mass(self):
        data = dep.reg.read(dep.REPORT)
        summary = dep.summary(data)
        self.assertEqual(summary["mass_kg"], "17.451901")
        self.assertEqual(summary["meshes"], 67)
        self.assertEqual(summary["roles"], {"visual": 56, "collision": 12})
        self.assertEqual(summary["bytes_listed"], 34292713)
        self.assertEqual(summary["release_bytes"], 11439079201)
        panda = data["DAT-0004"]
        self.assertEqual(
            panda["meshes"]["finger_0.obj"]["roles"], ["collision", "visual"]
        )
        self.assertNotIn(panda["readme_exclusion"], panda["xml_exclusions"])
        self.assertEqual(panda["joint_ranges"]["joint1"]["units"], "rad")
        self.assertEqual(panda["joint_ranges"]["finger_joint1"]["units"], "m")

    def test_unreviewed_xml_rejected_before_parse(self):
        with patch.object(dep.ET, "fromstring") as parse:
            with self.assertRaisesRegex(ValueError, "content drift"):
                dep.panda(b"<mujoco/>", [], b"")
            parse.assert_not_called()

    def test_inertia_requires_both_conditions(self):
        zero = [Decimal(0)] * 3
        diag = [Decimal(1)] * 3
        dep.tensor(diag, zero)
        with self.assertRaisesRegex(ValueError, "indefinite"):
            dep.tensor(diag, [Decimal(2), *zero[:2]])
        with self.assertRaisesRegex(ValueError, "impossible"):
            dep.tensor([Decimal(3), *diag[:2]], zero)
        # Positive diagonal and eigenvalues, but a large xy product violates the triangle.
        with self.assertRaisesRegex(ValueError, "impossible"):
            dep.tensor(diag, [Decimal("0.75"), *zero[:2]])

    def test_release_parts_and_provider_digests(self):
        data = dep.reg.read(dep.REPORT)["DAT-0020"]
        files = data["archives"]
        table = "\n".join(f"| {name} | {n} |" for name, n in data["categories"].items())
        rows = [
            dict(
                id=f["asset_id"],
                name=name,
                size=f["bytes"],
                digest=f["provider_digest"],
                state="uploaded",
            )
            for name, f in files.items()
        ]

        def review(assets):
            release = dict(
                id=dep.RELEASE,
                tag_name=data["tag"],
                draft=False,
                prerelease=False,
                assets=assets,
            )
            return dep.materials(table.encode(), dict(sha=dep.MATERIALS_PIN), release)

        # Synthetic table text exercises the release logic without storing the README.
        with patch.object(dep, "pinned", side_effect=lambda name, raw: raw):
            self.assertEqual(review(rows), data)
            with self.assertRaisesRegex(ValueError, "archive parts"):
                review([r for r in rows if r["name"] != "Leather.z01"])
            for mutated in [
                rows + [rows[0]],
                [dict(rows[0], digest=None), *rows[1:]],
                [dict(rows[0], name="../Metal.zip"), *rows[1:]],
                [dict(rows[0], size=True), *rows[1:]],
            ]:
                with self.assertRaisesRegex(ValueError, "archive metadata"):
                    review(mutated)
