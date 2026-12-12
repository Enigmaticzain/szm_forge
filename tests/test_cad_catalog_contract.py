"""Catalogue-to-build contract for the CAD standard-parts library.

Assignment 011 / mistakes register F08. The catalogue used to advertise thread
designations that the builder rejected: `1/4-20` was offered for hex bolts and
POSTing it returned HTTP 422 because the head table only covered metric sizes.

What this suite proves against the real service (no mocks of the builders):

1. Every select option the catalogue advertises for every family builds through
   POST /cad/standard-part with the part's default parameters. The same sweep is
   available to reviewers as GET /cad/catalog-contract.
2. Every advertised hex-bolt size builds *with its own head data* — the head
   across-flats/height reported by the builder must match the published table
   (ISO 4017 for metric, ASME B18.2.1 for inch), not a fallback.
3. Imperial threaded-rod sizes stay available (no over-correction): 1/4-20,
   5/16-18, 3/8-16, 1/2-13 and 1-8 rods all still build.
4. An unadvertised designation returns an actionable 422: a machine-readable
   error code, the rejected parameter, and the nearest offered values.
5. Numeric windows in the catalogue match the builder's acceptance window.
6. The generated option sets are the ones the UI schema renders (no second
   hand-maintained list can drift back in).

Reference dimensions used by check 2 (basic/nominal values, mm):
  ASME B18.2.1 finished hex cap screws: 1/4 = 0.438 in A/F, 0.163 in head;
  5/16 = 0.500 / 0.211; 3/8 = 0.562 / 0.243; 7/16 = 0.625 / 0.291;
  1/2 = 0.750 / 0.323; 5/8 = 0.938 / 0.403; 3/4 = 1.125 / 0.483; 1 = 1.500 / 0.627.
  ISO 4017: M8 = 13 / 5.3; M10 = 16 / 6.4; M16 = 24 / 10; M36 = 55 / 23.
"""
import math
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from cad_service import main, standard_parts
from cad_service.documents import DocumentStore
from cad_service.main import app

# Published head data, used only as an independent cross-check of the tables.
ASME_B18_2_1_HEAD_MM = {
    "1/4": (11.113, 4.140), "5/16": (12.700, 5.359), "3/8": (14.288, 6.172),
    "7/16": (15.875, 7.391), "1/2": (19.050, 8.204), "5/8": (23.813, 10.236),
    "3/4": (28.575, 12.268), "7/8": (33.338, 14.300), "1": (38.100, 15.926),
}
ISO_4017_HEAD_MM = {
    "M3": (5.5, 2.4), "M4": (7.0, 2.8), "M5": (8.0, 3.5), "M6": (10.0, 4.0),
    "M8": (13.0, 5.3), "M10": (16.0, 6.4), "M12": (18.0, 7.5), "M14": (21.0, 8.8),
    "M16": (24.0, 10.0), "M18": (27.0, 11.5), "M20": (30.0, 12.5), "M22": (32.0, 14.0),
    "M24": (36.0, 15.0), "M27": (41.0, 17.0), "M30": (46.0, 19.0), "M33": (50.0, 21.0),
    "M36": (55.0, 23.0),
}
IMPERIAL_ROD_SIZES = ["1/4-20", "5/16-18", "3/8-16", "1/2-13", "1-8"]


def _inch_nominal(designation: str) -> str:
    """'1/4-20' -> '1/4', '1-8' -> '1'."""
    return designation.split("-")[0].replace('"', "").strip()


class CatalogContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        # The build route does not touch documents, but the service module
        # expects a store; isolate it so a developer's local CAD docs are safe.
        self.tempdir = __import__("tempfile").TemporaryDirectory(prefix="szm-cat-")
        self.store_patch = patch.object(main, "DOCUMENT_STORE",
                                        DocumentStore(self.tempdir.name))
        self.store_patch.start()

    def tearDown(self):
        self.store_patch.stop()
        self.tempdir.cleanup()

    # -- helpers ----------------------------------------------------------
    def catalog(self) -> dict:
        response = self.client.get("/cad/standard-parts")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    @staticmethod
    def part_entry(catalog: dict, part: str) -> dict:
        for entries in catalog["catalog"].values():
            for entry in entries:
                if entry["part"] == part:
                    return entry
        raise AssertionError(f"{part} missing from catalogue")

    @staticmethod
    def options(entry: dict, key: str) -> list:
        for prm in entry["params"]:
            if prm["key"] == key:
                return [o["value"] for o in prm["options"]]
        raise AssertionError(f"{key} missing from {entry['part']}")

    @staticmethod
    def defaults(entry: dict) -> dict:
        return {prm["key"]: prm["default"] for prm in entry["params"]}

    def build(self, part: str, params: dict):
        return self.client.post("/cad/standard-part", json={"part": part, "params": params})

    # -- 1. every advertised option builds ---------------------------------
    def test_every_advertised_select_option_builds(self):
        catalog = self.catalog()
        checked = 0
        failures = []
        for entries in catalog["catalog"].values():
            for entry in entries:
                base = self.defaults(entry)
                for prm in entry["params"]:
                    if prm["type"] != "select":
                        continue
                    for option in prm["options"]:
                        params = dict(base)
                        params[prm["key"]] = option["value"]
                        checked += 1
                        response = self.build(entry["part"], params)
                        if response.status_code != 200:
                            failures.append(
                                f"{entry['part']}.{prm['key']}={option['value']} -> "
                                f"{response.status_code} {response.text[:160]}"
                            )
        self.assertGreater(checked, 300, "catalogue shrank unexpectedly; check the sweep")
        self.assertEqual(failures, [], "\n".join(failures))

    def test_catalog_contract_endpoint_reports_the_same_matrix(self):
        response = self.client.get("/cad/catalog-contract")
        self.assertEqual(response.status_code, 200, response.text)
        report = response.json()
        self.assertEqual(report["status"], "pass", report.get("failed"))
        self.assertEqual(report["failures"], 0, report.get("failed"))
        self.assertGreater(report["combinations_checked"], 300)
        self.assertTrue(all(row["builds"] for row in report["matrix"]))

    # -- 2. hex-bolt sizes build with their own head data ------------------
    def test_hex_bolt_sizes_build_with_published_head_data(self):
        entry = self.part_entry(self.catalog(), "hex_bolt")
        sizes = self.options(entry, "size")
        self.assertIn("1/4-20", sizes)
        self.assertIn("M8", sizes)
        # ISO 4017 head heights stay below 2 x nominal diameter down to M3;
        # below M5 the default 40 mm under-head length would exceed the
        # builder's 8..400 mm window only if it were shorter than 8 mm, so a
        # 20 mm bolt is used to keep every size inside one comparable fixture.
        fixture_length = 20.0
        for size in sizes:
            response = self.build("hex_bolt", {
                "size": size, "length": fixture_length, "thread": "partial",
                "prop_class": "8.8",
            })
            self.assertEqual(response.status_code, 200, f"{size}: {response.text[:200]}")
            body = response.json()
            computed = body["computed"]
            if size.upper().startswith("M"):
                nominal = size.upper().split("X")[0]
                expected = ISO_4017_HEAD_MM.get(nominal)
                expected_standard = "ISO 4017 / DIN 933"
            else:
                nominal = _inch_nominal(size)
                expected = ASME_B18_2_1_HEAD_MM.get(nominal)
                expected_standard = "ASME B18.2.1"
            self.assertIsNotNone(expected, f"no published head row for {size}")
            self.assertEqual(computed["head_standard"], expected_standard, size)
            self.assertAlmostEqual(computed["head_s_mm"], expected[0], places=3, msg=size)
            self.assertAlmostEqual(computed["head_k_mm"], expected[1], places=3, msg=size)
            # the head must actually be in the mesh, not only in the metadata:
            # a hex prism is widest across corners (2/√3 x across flats, plus
            # the arc chord of the discretised hex), and the over-all height is
            # the under-head length plus the head height.
            bbox = body["mesh_stats"]["bbox_mm"]
            width_y = bbox["max"][1] - bbox["min"][1]
            height_z = bbox["max"][2] - bbox["min"][2]
            across_corners = expected[0] * 2.0 / math.sqrt(3.0)
            self.assertAlmostEqual(width_y, across_corners, delta=max(0.05, expected[0] * 0.01),
                                   msg=f"{size} head across-corners in mesh")
            self.assertAlmostEqual(height_z, fixture_length + expected[1],
                                   delta=0.2, msg=f"{size} over-all height")
            self.assertTrue(body["mesh_stats"]["watertight"], size)

    def test_quarter_twenty_resolves_to_unc_pitch_and_head(self):
        d_mm, p_mm = standard_parts.thread_diameter_pitch("1/4-20")
        self.assertAlmostEqual(d_mm, 6.350, places=3)
        self.assertAlmostEqual(p_mm, 25.4 / 20.0, places=6)
        response = self.build("hex_bolt", {"size": "1/4-20", "length": 40})
        self.assertEqual(response.status_code, 200, response.text)
        computed = response.json()["computed"]
        self.assertAlmostEqual(computed["pitch_mm"], 1.27, places=3)
        self.assertAlmostEqual(computed["head_s_mm"], 11.113, places=3)
        # ISO 4017 has no 1/4-20 head; a metric fallback would be a false pass.
        self.assertNotEqual(computed["head_s_mm"], 13.0)

    # -- 3. imperial rods stay available -----------------------------------
    def test_imperial_threaded_rods_stay_available(self):
        entry = self.part_entry(self.catalog(), "threaded_rod")
        sizes = self.options(entry, "size")
        for size in IMPERIAL_ROD_SIZES:
            self.assertIn(size, sizes, f"{size} must stay selectable for threaded rod")
            response = self.build("threaded_rod", {"size": size, "length": 60,
                                                   "profile": "iso", "left_hand": False})
            self.assertEqual(response.status_code, 200, f"{size}: {response.text[:200]}")
            d_mm, _ = standard_parts.thread_diameter_pitch(size)
            bbox = response.json()["mesh_stats"]["bbox_mm"]
            width = bbox["max"][0] - bbox["min"][0]
            self.assertAlmostEqual(width, d_mm, delta=0.05, msg=f"{size} major diameter")
            self.assertTrue(response.json()["mesh_stats"]["watertight"], size)

    def test_m8_hex_bolt_and_quarter_twenty_rod_are_the_reference_case(self):
        bolt = self.build("hex_bolt", {"size": "M8", "length": 40, "thread": "partial",
                                       "prop_class": "8.8"})
        rod = self.build("threaded_rod", {"size": "1/4-20", "length": 60})
        self.assertEqual(bolt.status_code, 200, bolt.text)
        self.assertEqual(rod.status_code, 200, rod.text)
        self.assertEqual(bolt.json()["computed"]["head_standard"], "ISO 4017 / DIN 933")
        self.assertTrue(bolt.json()["mesh_stats"]["watertight"])
        self.assertTrue(rod.json()["mesh_stats"]["watertight"])

    # -- 4. bad requests are actionable ------------------------------------
    def test_unsupported_designation_returns_actionable_error(self):
        response = self.build("hex_bolt", {"size": "1/4-19", "length": 40})
        self.assertEqual(response.status_code, 422, response.text)
        detail = response.json()["detail"]
        self.assertEqual(detail["error"], "unsupported_option")
        self.assertEqual(detail["part"], "hex_bolt")
        self.assertIn("1/4-19", detail["message"])
        hint = detail["hints"][0]
        self.assertEqual(hint["parameter"], "size")
        self.assertFalse(hint["advertised"])
        self.assertIn("1/4-20", hint["offered"])
        self.assertIn("1/4-20", hint["suggested"])
        # the error must name supported alternatives, not just refuse
        self.assertIn("Did you mean", detail["message"])
        self.assertEqual([h["parameter"] for h in detail["hints"]], ["size"])

    def test_out_of_window_length_is_clamped_and_explained(self):
        entry = self.part_entry(self.catalog(), "hex_bolt")
        limit = entry["length_window_mm"]["length"][1]
        response = self.build("hex_bolt", {"size": "M8", "length": limit + 50})
        self.assertEqual(response.status_code, 422, response.text)
        detail = response.json()["detail"]
        self.assertEqual(detail["hints"][0]["parameter"], "length")
        self.assertEqual(detail["hints"][0]["suggested"], limit)
        too_short = self.build("hex_bolt", {"size": "M8", "length": 2})
        self.assertEqual(too_short.status_code, 422)
        self.assertEqual(too_short.json()["detail"]["hints"][0]["suggested"],
                         entry["length_window_mm"]["length"][0])

    def test_malformed_body_and_unknown_part_are_distinct_errors(self):
        malformed = self.client.post("/cad/standard-part", json={"part": "hex_bolt",
                                                                 "params": "M8"})
        self.assertEqual(malformed.status_code, 422)
        unknown = self.build("hex_bolt", {"size": "M8", "nonsense": 1})
        # unknown params are ignored (documented behaviour), not fatal
        self.assertEqual(unknown.status_code, 200, unknown.text)
        missing = self.client.post("/cad/standard-part", json={"part": "widget"})
        self.assertEqual(missing.status_code, 404)
        non_numeric = self.build("hex_bolt", {"size": "M8", "length": "long"})
        self.assertEqual(non_numeric.status_code, 422, non_numeric.text)
        detail = non_numeric.json()["detail"]
        self.assertEqual(detail["error"], "invalid_parameters")

    def test_oversize_bore_and_tslot_centre_bore_explain_the_limit(self):
        """Coupled limits must name the limit, not surface a shapely error.

        Before the fix a gear bore larger than the rim reached shapely as an
        open section and the route answered "extrude error: Vertices must be
        (n,2)"; a T-slot centre bore past the web answered "MultiPolygon object
        has no attribute exterior". Both are still refused, now with the limit.
        """
        gear = self.build("gear", {"bore": 200})
        self.assertEqual(gear.status_code, 422, gear.text)
        self.assertEqual(gear.json()["detail"]["error"], "unbuildable_combination")
        self.assertIn("rim radius", gear.json()["detail"]["message"])
        self.assertIn("52 mm", gear.json()["detail"]["message"])

        sprocket = self.build("sprocket", {"bore": 100})
        self.assertEqual(sprocket.status_code, 422, sprocket.text)
        self.assertIn("sprocket bore", sprocket.json()["detail"]["message"])
        self.assertNotIn("Vertices", sprocket.json()["detail"]["message"])

        tslot = self.build("tslot", {"size": "4040", "center_bore": 30})
        self.assertEqual(tslot.status_code, 422, tslot.text)
        self.assertIn("centre bore 30 mm is too large", tslot.json()["detail"]["message"])
        self.assertNotIn("MultiPolygon", tslot.json()["detail"]["message"])

        # and the valid neighbours still build unchanged
        self.assertEqual(self.build("gear", {"bore": 10}).status_code, 200)
        self.assertEqual(self.build("tslot", {"size": "4040", "center_bore": 8}).status_code, 200)

    # -- 5. catalogue windows match the builder ----------------------------
    def test_length_windows_match_builder_acceptance(self):
        catalog = self.catalog()
        for part, key in (("hex_bolt", "fastener.hex_bolt.length"),
                          ("shcs", "fastener.shcs.length"),
                          ("set_screw", "fastener.set_screw.length"),
                          ("threaded_rod", "fastener.threaded_rod.length")):
            entry = self.part_entry(catalog, part)
            window = entry["length_window_mm"]["length"]
            self.assertEqual(window, [catalog["parameter_ranges"][key]["min"],
                                      catalog["parameter_ranges"][key]["max"]], part)
            base = self.defaults(entry)
            at_min = dict(base, length=window[0])
            at_max = dict(base, length=window[1])
            self.assertEqual(self.build(part, at_min).status_code, 200,
                             f"{part} at catalogue minimum")
            self.assertEqual(self.build(part, at_max).status_code, 200,
                             f"{part} at catalogue maximum")
            below = dict(base, length=window[0] - 1)
            above = dict(base, length=window[1] + 1)
            self.assertEqual(self.build(part, below).status_code, 422, f"{part} below window")
            self.assertEqual(self.build(part, above).status_code, 422, f"{part} above window")

    # -- 6. one source of truth -------------------------------------------
    def test_options_are_generated_from_the_dimension_tables(self):
        catalog = self.catalog()
        generated = catalog["option_sets"]
        entry = self.part_entry(catalog, "hex_bolt")
        self.assertEqual(self.options(entry, "size"), generated["fastener.hex_bolt.size"])
        # a head-table row without a pitch row would be an unbuildable option
        for size in self.options(entry, "size"):
            standard_parts.thread_diameter_pitch(size)  # raises if unresolvable
            with self.subTest(size=size):
                self.assertTrue(standard_parts.thread_base_designation(size))
        # the endpoint copy and the module generator cannot diverge
        self.assertEqual(generated, standard_parts.catalog_option_sets())
        self.assertEqual(catalog["parameter_ranges"],
                         standard_parts.catalog_parameter_ranges())

    def test_option_metadata_counts_match_rendered_options(self):
        catalog = self.catalog()
        for entries in catalog["catalog"].values():
            for entry in entries:
                for prm in entry["params"]:
                    if prm["type"] != "select":
                        continue
                    meta = entry["option_sets"][prm["key"]]
                    self.assertEqual(meta["count"], len(prm["options"]),
                                     f"{entry['part']}.{prm['key']}")


def entry_length(entry: dict) -> float:
    for prm in entry["params"]:
        if prm["key"] == "length":
            return float(prm["default"])
    raise AssertionError("catalogue entry has no length parameter")


if __name__ == "__main__":
    unittest.main()
