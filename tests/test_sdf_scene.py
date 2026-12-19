"""Reserved checks for 10.018 — separate Gazebo visual, inertial and collision geometry.

Runs from the product root with the project environment:

    python3 -B -m pytest -q tests/test_sdf_scene.py

Fixture policy: one small owned fixture under tests/fixtures/sdf_scene (authored in
this repository). Provider payloads (Gazebo gear_part) are never committed; the
provider checks activate only when SZM_SDF_PROVIDER_ROOT points at a reviewed,
read-only provider model root and are counted as skips otherwise.
"""

import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_service.assets import sdf  # noqa: E402

FIXTURE_ROOT = REPO_ROOT / "tests" / "fixtures" / "sdf_scene"
FIXTURE_MODEL = FIXTURE_ROOT / "owned_offset_scene" / "model.sdf"
PROVIDER_ROOT_ENV = "SZM_SDF_PROVIDER_ROOT"

YAW90 = 1.5707963267948966


def _load_owned():
    return sdf.load_scene(
        FIXTURE_MODEL,
        FIXTURE_ROOT,
        provider="owned",
        package_id="owned_offset_scene",
        revision="r1",
        rights={"view": "allowed", "redistribute": "allowed"},
        attribution={"notice": "SZM Forge owned fixture authored for 10.018", "license": "repository terms"},
    )


def _occurrence(record, path):
    for occ in record["occurrences"]:
        if occ["path"] == path:
            return occ
    raise AssertionError(f"no occurrence {path!r} in {[o['path'] for o in record['occurrences']]}")


class ExchangeContractTests(unittest.TestCase):
    """The record matches the asset contract exchange shape."""

    @classmethod
    def setUpClass(cls):
        cls.record = _load_owned()

    def test_record_matches_exchange_shape(self):
        for key in sdf.EXCHANGE_KEYS:
            self.assertIn(key, self.record)
        self.assertEqual(self.record["provider"], "owned")
        self.assertEqual(self.record["package_id"], "owned_offset_scene")
        self.assertEqual(self.record["revision"], "r1")
        # SHA-256 of the actual fixture bytes (the contract forbids placeholders).
        expected = hashlib.sha256(FIXTURE_MODEL.read_bytes()).hexdigest()
        self.assertEqual(self.record["sha256"], expected)
        self.assertRegex(self.record["sha256"], r"^[0-9a-f]{64}$")
        # Source units are stored, metres normalize exactly once at this boundary.
        self.assertEqual(self.record["source"], {"metres_per_unit": 1.0, "up": "Z", "hand": "right"})
        self.assertIsInstance(self.record["diagnostics"], list)

    def test_record_is_json_serializable(self):
        text = json.dumps(self.record)
        self.assertEqual(json.loads(text)["package_id"], "owned_offset_scene")

    def test_capability_flags_cover_contract_actions(self):
        eligible = self.record["eligible"]
        for key in ("preview", "collision", "dynamics", "manufacture", "redistribution"):
            self.assertIn(key, eligible)
        self.assertTrue(eligible["preview"])
        self.assertTrue(eligible["collision"])
        # broken declares an invalid inertia -> no scene-level dynamics claim.
        self.assertFalse(eligible["dynamics"])
        self.assertFalse(eligible["manufacture"])
        self.assertTrue(eligible["redistribution"])  # rights.redistribute == allowed

    def test_stable_project_ids(self):
        again = _load_owned()
        first = [(o["path"], o["prototype"], o["parent"]) for o in self.record["occurrences"]]
        second = [(o["path"], o["prototype"], o["parent"]) for o in again["occurrences"]]
        self.assertEqual(first, second)
        self.assertIn(("/owned_offset_scene/plate", "link:owned_offset_scene:plate", "/owned_offset_scene"), first)


class PoseAndUnitTests(unittest.TestCase):
    """Proof: a 0.1 m local offset rotated 90 degrees gives a 100 mm perpendicular shift."""

    @classmethod
    def setUpClass(cls):
        cls.record = _load_owned()
        cls.world = sdf.world_transforms(cls.record)

    def test_local_offset_rotated_90_degrees_is_100_mm_perpendicular(self):
        plate = _occurrence(self.record, "/owned_offset_scene/plate")
        # Stored exactly once, in metres, as authored.
        self.assertEqual(plate["translation_m"], [0.1, 0.0, 0.0])
        self.assertEqual(plate["parent"], "/owned_offset_scene")

        model_world = self.world["/owned_offset_scene"]
        self.assertAlmostEqual(model_world["rotation_xyzw"][2], math.sin(YAW90 / 2), places=12)
        self.assertAlmostEqual(model_world["rotation_xyzw"][3], math.cos(YAW90 / 2), places=12)

        shift = self.world["/owned_offset_scene/plate"]["translation_m"]
        # Parent (model) rotation carries the local +X offset to +Y.
        self.assertAlmostEqual(shift[0], 0.0, places=12)
        self.assertAlmostEqual(shift[1], 0.1, places=12)
        self.assertAlmostEqual(shift[2], 0.0, places=12)
        # 0.1 m displayed in engineering units is 100 mm, perpendicular to +X.
        self.assertAlmostEqual(sdf.to_mm(shift[1]), 100.0, places=9)
        self.assertAlmostEqual(shift[0], 0.0, places=12)  # no residual along the local axis
        magnitude = math.sqrt(sum(c * c for c in shift))
        self.assertAlmostEqual(magnitude, 0.1, places=12)
        self.assertAlmostEqual(sdf.to_mm(magnitude), 100.0, places=9)

    def test_single_pose_translation_lives_in_parent_frame(self):
        manifest = (
            b'<sdf version="1.6"><model name="case"><link name="l">'
            b"<pose>0.1 0 0 0 0 1.5707963267948966</pose>"
            b"</link></model></sdf>"
        )
        record = sdf.load_scene_from_bytes(manifest, FIXTURE_ROOT, provider="owned", package_id="case")
        world = sdf.world_transforms(record)
        # SDF semantics: the pose translation is expressed in the parent frame and
        # is not rotated by the pose's own rotation (rotation is about the frame origin).
        self.assertAlmostEqual(world["/case/l"]["translation_m"][0], 0.1, places=12)
        self.assertAlmostEqual(world["/case/l"]["translation_m"][1], 0.0, places=12)
        rot = world["/case/l"]["rotation_xyzw"]
        self.assertAlmostEqual(rot[2], math.sin(YAW90 / 2), places=12)
        self.assertAlmostEqual(rot[3], math.cos(YAW90 / 2), places=12)

    def test_pose_order_is_xyz_roll_pitch_yaw_radians(self):
        t, q = sdf.parse_pose("1 2 3 0 0 1.5707963267948966")
        self.assertEqual(t, [1.0, 2.0, 3.0])
        # yaw-only quaternion, scalar last
        self.assertAlmostEqual(q[2], math.sin(YAW90 / 2), places=12)
        self.assertAlmostEqual(q[3], math.cos(YAW90 / 2), places=12)
        t2, q2 = sdf.parse_pose("0 0 0 1.5707963267948966 0 0")
        self.assertAlmostEqual(q2[0], math.sin(YAW90 / 2), places=12)  # roll about X
        self.assertAlmostEqual(q2[3], math.cos(YAW90 / 2), places=12)
        with self.assertRaises(ValueError):
            sdf.parse_pose("1 2 3")


class SeparationTests(unittest.TestCase):
    """Visual, inertial and collision geometry stay separate; mass is used once."""

    @classmethod
    def setUpClass(cls):
        cls.record = _load_owned()

    def test_owned_mesh_with_primitive_collider_uses_mass_once(self):
        plate = _occurrence(self.record, "/owned_offset_scene/plate")
        self.assertEqual(plate["display_mesh"]["approximation"], "mesh")
        self.assertEqual(plate["display_mesh"]["status"], "resolved")
        self.assertEqual(plate["collider"]["approximation"], "primitive_box")
        self.assertEqual(plate["collider"]["status"], "resolved")
        self.assertEqual(plate["collider"]["size_m"], [0.2, 0.1, 0.01])
        # Separate fields: the collider is not the display mesh.
        self.assertIsNot(plate["display_mesh"], plate["collider"])
        self.assertNotEqual(plate["display_mesh"].get("resolved"), plate["collider"].get("resolved"))
        # The declared inertial is the single mass source for this link.
        self.assertEqual(plate["mass_kg"]["value"], 2.0)
        self.assertEqual(plate["mass_kg"]["source"], "declared")
        self.assertEqual(plate["mass_kg"]["status"], "valid")
        self.assertEqual(plate["inertia_kgm2"]["status"], "valid")
        self.assertEqual(plate["com_m"]["frame"], "link")

        links = [o for o in self.record["occurrences"] if o["kind"] == "link"]
        for occ in links:
            # No mass record is ever derived from a display mesh or collider.
            self.assertIn(occ["mass_kg"]["source"], ("declared", "missing"))
        dynamics_mass = sum(
            occ["mass_kg"]["value"]
            for occ in links
            if occ["mass_kg"]["status"] == "valid" and occ["inertia_kgm2"]["status"] == "valid"
        )
        # plate contributes 2.0 kg exactly once even with a mesh AND a collider.
        self.assertEqual(dynamics_mass, 2.0)
        plate_mass_records = [occ["mass_kg"] for occ in links if occ["path"] == "/owned_offset_scene/plate"]
        self.assertEqual(len(plate_mass_records), 1)

    def test_each_approximation_and_origin_kept_in_metadata(self):
        plate = _occurrence(self.record, "/owned_offset_scene/plate")
        roles = {(a["role"], a["approximation"], a["origin"], a["status"]) for a in plate["approximations"]}
        self.assertIn(("display_mesh", "mesh", "declared", "resolved"), roles)
        self.assertIn(("collider", "primitive_box", "declared", "resolved"), roles)
        broken = _occurrence(self.record, "/owned_offset_scene/broken")
        broken_roles = {(a["role"], a["approximation"], a["status"]) for a in broken["approximations"]}
        self.assertIn(("collider", "mesh", "unavailable"), broken_roles)

    def test_missing_uri_and_invalid_inertia_produce_diagnostics(self):
        codes = {d["code"] for d in self.record["diagnostics"]}
        self.assertIn("missing_uri", codes)
        self.assertIn("invalid_inertia", codes)
        missing = [d for d in self.record["diagnostics"] if d["code"] == "missing_uri"]
        self.assertTrue(any("missing_collider.stl" in d["message"] for d in missing))
        self.assertTrue(any("missing_visual.stl" in d["message"] for d in missing))
        for entry in self.record["diagnostics"]:
            if entry["code"] in ("missing_uri", "invalid_inertia"):
                self.assertEqual(entry["severity"], "error")

        broken = _occurrence(self.record, "/owned_offset_scene/broken")
        self.assertEqual(broken["inertia_kgm2"]["status"], "invalid")
        self.assertEqual(broken["inertia_kgm2"]["value"]["izz"], 3.0)  # 1 + 1 < 3
        self.assertFalse(self.record["eligible"]["dynamics"])

        ghost = _occurrence(self.record, "/owned_offset_scene/ghost")
        self.assertEqual(ghost["display_mesh"]["status"], "unavailable")
        self.assertEqual(ghost["mass_kg"]["status"], "unknown")  # missing stays unknown
        self.assertIsNone(ghost["mass_kg"]["value"])

    def test_missing_collision_is_not_replaced_by_display_mesh(self):
        broken = _occurrence(self.record, "/owned_offset_scene/broken")
        self.assertEqual(broken["display_mesh"]["status"], "resolved")
        self.assertEqual(broken["collider"]["status"], "unavailable")
        self.assertIsNone(broken["collider"].get("resolved"))
        self.assertIsNone(broken["collider"].get("sha256"))
        # The missing collider must not borrow the display mesh payload.
        self.assertNotEqual(broken["collider"].get("uri"), broken["display_mesh"].get("uri"))
        notes = [d for d in self.record["diagnostics"] if d["code"] == "collision_unavailable"]
        self.assertTrue(notes)
        self.assertIn("NOT substituted", notes[0]["message"])
        # Scene collision eligibility comes from plate's own primitive only.
        resolved_colliders = [
            occ["path"]
            for occ in self.record["occurrences"]
            if occ["kind"] == "link" and occ["collider"]["status"] == "resolved"
        ]
        self.assertEqual(resolved_colliders, ["/owned_offset_scene/plate"])

    def test_uniform_scale_preserved_non_uniform_rejected(self):
        template = (
            b'<sdf version="1.6"><model name="scaled"><link name="l"><visual name="v"><geometry><mesh>'
            b"<uri>model://owned_offset_scene/meshes/plate.stl</uri><scale>{scale}</scale>"
            b"</mesh></geometry></visual></link></model></sdf>"
        )
        good = sdf.load_scene_from_bytes(template.replace(b"{scale}", b"0.25 0.25 0.25"), FIXTURE_ROOT, provider="owned", package_id="scaled")
        entry = _occurrence(good, "/scaled/l")["display_mesh"]
        self.assertEqual(entry["status"], "resolved")
        self.assertEqual(entry["scale"], [0.25, 0.25, 0.25])

        bad = sdf.load_scene_from_bytes(template.replace(b"{scale}", b"1 2 1"), FIXTURE_ROOT, provider="owned", package_id="scaled")
        entry = _occurrence(bad, "/scaled/l")["display_mesh"]
        self.assertEqual(entry["status"], "rejected")  # non-rigid transform rejected explicitly
        self.assertIn("non_uniform_scale_rejected", {d["code"] for d in bad["diagnostics"]})


class ResolverTests(unittest.TestCase):
    """Offline resolver: allowlisted model root, explicit rejections."""

    def test_rejects_escapes_and_foreign_schemes(self):
        cases = [
            "model://owned_offset_scene/../../etc/passwd",
            "model://../outside/x.stl",
            "model:///etc/passwd",
            "/etc/passwd",
            "http://example.com/a.stl",
            "https://example.com/a.stl",
            "file:///etc/passwd",
            "fuel://example/a.stl",
            "",
        ]
        for uri in cases:
            result = sdf.resolve_model_uri(uri, FIXTURE_ROOT)
            self.assertNotEqual(result["status"], "resolved", uri)
            self.assertIsNone(result["resolved"], uri)

    def test_missing_payload_is_unavailable_not_rejected(self):
        result = sdf.resolve_model_uri("model://owned_offset_scene/meshes/nope.stl", FIXTURE_ROOT)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["code"], "missing_uri")
        self.assertEqual(result["path"], "owned_offset_scene/meshes/nope.stl")

    def test_resolved_file_records_digest(self):
        result = sdf.resolve_model_uri("model://owned_offset_scene/meshes/plate.stl", FIXTURE_ROOT)
        self.assertEqual(result["status"], "resolved")
        expected = hashlib.sha256((FIXTURE_ROOT / "owned_offset_scene/meshes/plate.stl").read_bytes()).hexdigest()
        self.assertEqual(result["sha256"], expected)

    def test_source_outside_allowlisted_root_is_rejected_input(self):
        with tempfile.TemporaryDirectory(prefix="szm-sdf-outside-") as tmp:
            outside = Path(tmp) / "outside.sdf"
            outside.write_bytes(b'<sdf version="1.6"><model name="x"></model></sdf>')
            with self.assertRaises(ValueError):
                sdf.load_scene(outside, FIXTURE_ROOT, provider="owned", package_id="x")

    def test_malformed_xml_never_returns_partial_record(self):
        before = _load_owned()
        with self.assertRaises(ValueError):
            sdf.load_scene(b"<sdf", FIXTURE_ROOT, provider="owned", package_id="x")
        with self.assertRaises(ValueError):
            sdf.load_scene(b"<world><physics/></world>", FIXTURE_ROOT, provider="owned", package_id="x")
        # Prior work is untouched by the rejected inputs.
        self.assertEqual(before, _load_owned())


class DependencyTests(unittest.TestCase):
    """Cross-package references keep their own path, digest and permission record."""

    def test_dependencies_recorded_and_unavailable_stays_visible(self):
        manifest = (
            b'<sdf version="1.6"><model name="dep"><link name="l"><visual name="v"><geometry><mesh>'
            b"<uri>model://owned_offset_scene/meshes/plate.stl</uri></mesh></geometry>"
            b"<material><script><uri>model://arm_part/materials/scripts</uri>"
            b"<uri>model://arm_part/materials/textures</uri><name>ArmPart/Diffuse</name></script></material>"
            b"</visual></link></model></sdf>"
        )
        record = sdf.load_scene_from_bytes(manifest, FIXTURE_ROOT, provider="owned", package_id="dep")
        self.assertEqual(len(record["dependencies"]), 2)
        for dep in record["dependencies"]:
            self.assertIn("path", dep)
            self.assertIn("sha256", dep)
            self.assertEqual(dep["rights"], {"view": "unknown", "redistribute": "unknown"})
            self.assertIn(dep["status"], ("resolved", "unavailable", "rejected"))
        # arm_part is absent from the owned root: the gap stays visible in the verdict.
        statuses = {d["status"] for d in record["dependencies"]}
        self.assertIn("unavailable", statuses)
        self.assertIn("unresolved_dependency", {d["code"] for d in record["diagnostics"]})


class ReopenInAnotherProcessTests(unittest.TestCase):
    """Persisted record evidence survives a fresh interpreter (state reopen check)."""

    def test_record_round_trips_through_json_in_new_process(self):
        record = _load_owned()
        with tempfile.TemporaryDirectory(prefix="szm-sdf-roundtrip-") as tmp:
            path = Path(tmp) / "record.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            script = (
                "import json, math, sys\n"
                "sys.path.insert(0, sys.argv[2])\n"
                "from ai_service.assets import sdf\n"
                "record = json.load(open(sys.argv[1], encoding='utf-8'))\n"
                "shift = sdf.world_transforms(record)['/owned_offset_scene/plate']['translation_m']\n"
                "assert abs(shift[1] - 0.1) < 1e-9, shift\n"
                "assert abs(sdf.to_mm(shift[1]) - 100.0) < 1e-6, shift\n"
                "assert record['eligible']['dynamics'] is False\n"
                "print('round-trip ok')\n"
            )
            proc = subprocess.run(
                [sys.executable, "-B", "-c", script, str(path), str(REPO_ROOT)],
                capture_output=True,
                text=True,
                timeout=60,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("round-trip ok", proc.stdout)


@unittest.skipUnless(
    os.environ.get(PROVIDER_ROOT_ENV),
    f"provider payload not present; set {PROVIDER_ROOT_ENV} to a reviewed gazebo_models checkout",
)
class ProviderGearPartTests(unittest.TestCase):
    """Separate provider result: the pinned Gazebo gear_part scene (payload never committed)."""

    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ[PROVIDER_ROOT_ENV]).resolve()
        cls.record = sdf.load_scene(
            cls.root / "gear_part" / "model.sdf",
            cls.root,
            provider="gazebo_models",
            package_id="gear_part",
            revision="8163eb4b5e7e21985c6591d1c0bfb56468c0093f",
            rights={"view": "allowed", "redistribute": "unknown"},
            attribution={
                "notice": "Gazebo model database gear_part, Copyright 2012 Nathan Koenig",
                "license": "CC-BY-3.0",
                "note": "nested mesh attribution unconfirmed; redistribution unknown",
            },
        )

    def test_gear_part_separates_visual_inertial_and_collision(self):
        link = _occurrence(self.record, "/gear_part/link")
        self.assertEqual(link["display_mesh"]["approximation"], "mesh")
        self.assertEqual(link["display_mesh"]["uri"], "model://gear_part/meshes/gear.dae")
        self.assertEqual(link["display_mesh"]["scale"], [0.25, 0.25, 0.25])
        self.assertEqual(link["collider"]["approximation"], "primitive_cylinder")
        self.assertEqual(link["collider"]["status"], "resolved")
        self.assertAlmostEqual(link["collider"]["radius_m"], 0.0392125, places=12)
        self.assertAlmostEqual(link["collider"]["length_m"], 0.012, places=12)
        self.assertIsNot(link["display_mesh"], link["collider"])
        # Declared mass 0.5 kg appears exactly once and is never re-derived.
        self.assertEqual(link["mass_kg"]["value"], 0.5)
        self.assertEqual(link["mass_kg"]["source"], "declared")
        self.assertEqual(link["mass_kg"]["status"], "valid")
        self.assertAlmostEqual(link["com_m"]["value"][2], 0.005875, places=12)

    def test_declared_inertia_witnesses_the_collision_cylinder_not_the_mesh(self):
        link = _occurrence(self.record, "/gear_part/link")
        inertia = link["inertia_kgm2"]
        self.assertEqual(inertia["status"], "valid")
        self.assertEqual(inertia["frame"], "inertial")
        mass = 0.5
        radius = 0.0392125
        length = 0.012
        # Solid-cylinder tensor about the declared inertial frame.
        self.assertAlmostEqual(inertia["value"]["izz"], 0.5 * mass * radius**2, places=9)
        self.assertAlmostEqual(inertia["value"]["ixx"], mass / 12.0 * (3 * radius**2 + length**2), places=9)
        self.assertAlmostEqual(inertia["value"]["iyy"], inertia["value"]["ixx"], places=12)

    def test_gear_stays_a_scene_reference_without_invented_parameters(self):
        self.assertFalse(self.record["eligible"]["manufacture"])
        for forbidden in ("teeth", "tooth_count", "module", "pitch_radius"):
            self.assertNotIn(forbidden, self.record["properties"])
        # Redistribution stays unknown until mesh attribution is witnessed.
        self.assertFalse(self.record["eligible"]["redistribution"])
        self.assertEqual(self.record["rights"]["redistribute"], "unknown")
        self.assertTrue(self.record["eligible"]["dynamics"])
        self.assertTrue(self.record["eligible"]["collision"])

    def test_material_dependency_of_other_package_is_visible(self):
        uris = {d["uri"] for d in self.record["dependencies"]}
        self.assertIn("model://arm_part/materials/scripts", uris)
        self.assertIn("model://arm_part/materials/textures", uris)
        for dep in self.record["dependencies"]:
            self.assertEqual(dep["rights"], {"view": "unknown", "redistribute": "unknown"})
        if not (self.root / "arm_part").exists():
            self.assertIn("unresolved_dependency", {d["code"] for d in self.record["diagnostics"]})


if __name__ == "__main__":
    unittest.main()
