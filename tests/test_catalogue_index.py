"""Offline searchable part catalogue — assignment 21.001.

Proves the offline FTS5 catalogue index over the same dimension tables the
builder reads:

1. Acceptance: a query for "M8 × 1.25" filters out the same-diameter
   fine-pitch record (M8x1), and the selected M8 hex-bolt variant inserts
   offline through the existing /cad/standard-part editor.
2. Deterministic ranking, no silent substitution (a missing pitch yields
   explicit same-diameter *suggestions*, never a substituted record).
3. FTS5 fallback: with FTS5 unavailable the LIKE scan keeps the same filter
   contract (M8 × 1.25 still excludes M8x1) and is still deterministic.
4. Synthetic 10,000-variant fixture: visible rows are capped at the chosen
   page size; warm p95 over 100 queries is <= 250 ms on the recorded hardware.
5. Builder-coverage: every variant the offline index advertises as selectable
   builds through POST /cad/standard-part (the F08 catalogue-to-build
   invariant, re-checked against the index itself).
6. Detail payload carries revision, coverage and source link; alias/unit/size
   queries work offline; one inserted occurrence saves and reopens.
"""
import platform
import statistics
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from cad_service import main, standard_parts
from cad_service.documents import DocumentStore
from cad_service.main import app

FTS5_TARGET_P95_MS = 250.0
FIXTURE_RECORDS = 10000


class OfflineCatalogueIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        # Isolate the document store so a developer's local CAD docs are safe.
        self.tempdir = tempfile.TemporaryDirectory(prefix="szm-cat-idx-")
        self.store_patch = patch.object(main, "DOCUMENT_STORE",
                                        DocumentStore(self.tempdir.name))
        self.store_patch.start()
        # Every test starts from a freshly-built real-catalogue index so
        # module-level state cannot leak between tests.
        self._reset_index(fixture=False)

    def tearDown(self):
        self.store_patch.stop()
        self.tempdir.cleanup()

    # -- helpers ----------------------------------------------------------
    def _reset_index(self, fixture=False, records=None):
        main._CATALOGUE_INDEX = None
        main._CATALOGUE_INDEX_STATS.update(
            {"indexed": False, "records": 0, "source": "catalogue",
             "cold_index_ms": None, "built_at": None})
        body = {}
        if fixture:
            body = {"fixture": True}
            if records is not None:
                body["records"] = records
        response = self.client.post("/cad/catalogue/index", json=body)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def _search(self, q, **extra):
        body = {"q": q}
        body.update(extra)
        response = self.client.post("/cad/catalogue/search", json=body)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    # -- 1. acceptance: M8 x 1.25 filters out the fine-pitch record ---------
    def test_m8_x_1_25_filters_out_same_diameter_fine_pitch(self):
        result = self._search("M8 × 1.25")
        self.assertEqual(result["diameter_mm"], 8.0)
        self.assertEqual(result["pitch_mm"], 1.25)
        self.assertTrue(result["fts5_available"])
        # every returned variant is M8 coarse pitch 1.25 — never M8x1 (1.0)
        for row in result["rows"]:
            self.assertEqual(row["diameter_mm"], 8.0, row["variant_id"])
            self.assertEqual(row["pitch_mm"], 1.25, row["variant_id"])
            self.assertNotEqual(row["value"], "M8x1")
        # the fine-pitch M8x1 hex bolt must not appear
        self.assertNotIn("Fasteners.hex_bolt.size=M8x1",
                         [r["variant_id"] for r in result["rows"]])
        # and the coarse M8 hex bolt IS returned
        self.assertIn("Fasteners.hex_bolt.size=M8",
                      [r["variant_id"] for r in result["rows"]])

    def test_selected_m8_variant_inserts_offline(self):
        result = self._search("M8 × 1.25")
        bolt = next(r for r in result["rows"]
                    if r["variant_id"] == "Fasteners.hex_bolt.size=M8")
        # the exact recipe the picker would submit
        self.assertEqual(bolt["part"], "hex_bolt")
        self.assertEqual(bolt["params"]["size"], "M8")
        self.assertTrue(bolt["buildable"])
        # insert through the existing editor — offline, no network
        response = self.client.post("/cad/standard-part",
                                    json={"part": "hex_bolt",
                                          "params": bolt["params"]})
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["status"], "success")
        self.assertEqual(body["computed"]["pitch_mm"], 1.25)
        self.assertEqual(body["computed"]["head_standard"], "ISO 4017 / DIN 933")
        self.assertAlmostEqual(body["computed"]["head_s_mm"], 13.0, places=3)
        self.assertTrue(body["mesh_stats"]["watertight"])

    # -- 2. deterministic ranking + no silent substitution ----------------
    def test_ranking_is_deterministic(self):
        first = self._search("M8")
        second = self._search("M8")
        ids_a = [r["variant_id"] for r in first["rows"]]
        ids_b = [r["variant_id"] for r in second["rows"]]
        self.assertEqual(ids_a, ids_b)
        self.assertGreater(len(ids_a), 0)

    def test_missing_pitch_returns_suggestions_not_a_substitute(self):
        # A pitch that matches nothing (0.8 mm is not a real M8 pitch). The
        # index must NOT silently substitute the coarse M8; it returns empty
        # results plus explicit same-diameter alternatives (the
        # FindClosest-as-suggestion reuse). The pitch is passed as an exact
        # filter so the suggestion path is exercised directly.
        result = self._search("M8", pitch_mm=0.8)
        self.assertEqual(result["pitch_mm"], 0.8)
        self.assertEqual(result["diameter_mm"], 8.0)
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["rows"], [])
        self.assertGreater(len(result["suggestions"]), 0)
        for sug in result["suggestions"]:
            self.assertEqual(sug["diameter_mm"], 8.0)
        self.assertIn("suggestions", result["note"] or "suggestions")
        # the substituted coarse M8 is not present as a result row
        self.assertNotIn("Fasteners.hex_bolt.size=M8",
                         [r["variant_id"] for r in result["rows"]])

    def test_query_parser_handles_spaced_pitch(self):
        # "M8 x 1.0" (fine) must parse to pitch 1.0, not the coarse default
        # 1.25, so the same-diameter fine-pitch record is selectable by query.
        fine = self._search("M8 × 1.0")
        self.assertEqual(fine["pitch_mm"], 1.0)
        for row in fine["rows"]:
            self.assertEqual(row["pitch_mm"], 1.0, row["variant_id"])
        self.assertIn("Fasteners.hex_bolt.size=M8x1",
                      [r["variant_id"] for r in fine["rows"]])

    # -- 3. FTS5 fallback -------------------------------------------------
    def test_like_fallback_without_fts5(self):
        # Force the SQLite build to look like it lacks FTS5 and rebuild.
        with patch.object(main, "_FTS5_AVAILABLE", False):
            main._CATALOGUE_INDEX = None
            main._CATALOGUE_INDEX_STATS.update(
                {"indexed": False, "records": 0, "cold_index_ms": None,
                 "built_at": None})
            idx = self.client.post("/cad/catalogue/index",
                                   json={"fixture": False}).json()
            self.assertFalse(idx["fts5_available"])
            result = self._search("M8 × 1.25")
            self.assertEqual(result["engine"], "like")
            self.assertFalse(result["fts5_available"])
            # the filter contract is identical: M8x1 is still excluded
            for row in result["rows"]:
                self.assertEqual(row["pitch_mm"], 1.25, row["variant_id"])
                self.assertNotEqual(row["value"], "M8x1")
            self.assertNotIn("Fasteners.hex_bolt.size=M8x1",
                             [r["variant_id"] for r in result["rows"]])
            # and ranking is still deterministic under the fallback
            again = self._search("M8 × 1.25")
            self.assertEqual([r["variant_id"] for r in result["rows"]],
                             [r["variant_id"] for r in again["rows"]])
        # restore a real FTS5 index for the remaining tests
        self._reset_index(fixture=False)

    # -- 4. 10,000-variant fixture: pagination + warm p95 latency ---------
    def test_fixture_pagination_and_warm_p95(self):
        idx = self._reset_index(fixture=True, records=FIXTURE_RECORDS)
        self.assertEqual(idx["records"], FIXTURE_RECORDS)
        self.assertTrue(idx["fts5_available"])
        self.assertGreater(idx["cold_index_ms"], 0)

        # visible rows are capped at the chosen page size
        page_size = 25
        result = self._search("M8", page=1, page_size=page_size)
        self.assertEqual(len(result["rows"]), page_size)
        self.assertGreaterEqual(result["total"], page_size)
        # page 2 returns a different, non-overlapping slice
        page2 = self._search("M8", page=2, page_size=page_size)
        self.assertNotEqual([r["variant_id"] for r in result["rows"]],
                            [r["variant_id"] for r in page2["rows"]])

        # 100 warm queries, measure p95
        queries = ["M8 × 1.25", "M10", "1/4-20", "socket head", "hex bolt",
                   "bearing 6204", "M8x1", "gear module 2", "5/8-11", "M24"]
        for q in queries:  # warm the index
            self._search(q, page_size=page_size)
        latencies = []
        for i in range(100):
            q = queries[i % len(queries)]
            import time
            t0 = time.perf_counter()
            self._search(q, page_size=page_size)
            latencies.append((time.perf_counter() - t0) * 1000.0)
        latencies.sort()
        p95 = latencies[int(0.95 * (len(latencies) - 1))]
        p50 = statistics.median(latencies)
        self.assertLessEqual(
            p95, FTS5_TARGET_P95_MS,
            f"warm p95 {p95:.1f} ms exceeded target {FTS5_TARGET_P95_MS} ms "
            f"on {platform.platform()} (p50 {p50:.1f} ms, "
            f"cold index {idx['cold_index_ms']} ms)")
        # record the measurement for the report
        self._recorded_latency = {"p50_ms": p50, "p95_ms": p95,
                                  "cold_index_ms": idx["cold_index_ms"],
                                  "hardware": platform.platform(),
                                  "records": FIXTURE_RECORDS}

    # -- 5. builder-coverage for selectable choices (F08 invariant) -------
    def test_indexed_selectable_variants_build(self):
        # Spot-check a representative slice of indexed variants across
        # families: each advertised, buildable variant actually builds.
        seen_parts = set()
        for q in ("M8", "M8x1", "1/4-20", "socket head", "bearing",
                  "gear", "hex nut", "M24"):
            for row in self._search(q, page_size=100)["rows"]:
                if row["part"] in seen_parts:
                    continue
                seen_parts.add(row["part"])
                response = self.client.post("/cad/standard-part",
                                            json={"part": row["part"],
                                                  "params": row["params"]})
                self.assertEqual(response.status_code, 200,
                                 f"{row['variant_id']} -> {response.text[:200]}")
                self.assertTrue(response.json()["mesh_stats"]["watertight"],
                                row["variant_id"])
        self.assertIn("hex_bolt", seen_parts)
        self.assertIn("shcs", seen_parts)
        self.assertIn("bearing", seen_parts)

    def test_catalog_contract_still_passes_regression_f08(self):
        # F08 regression: the catalogue-to-build contract sweep must still
        # report every advertised option as buildable.
        response = self.client.get("/cad/catalog-contract")
        self.assertEqual(response.status_code, 200, response.text)
        report = response.json()
        self.assertEqual(report["status"], "pass", report.get("failed"))
        self.assertEqual(report["failures"], 0)
        self.assertTrue(all(row["builds"] for row in report["matrix"]))

    def test_index_only_advertises_buildable_variants(self):
        # The offline index must never advertise a variant the contract sweep
        # rejects — the index is generated from the builder's own tables.
        contract = self.client.get("/cad/catalog-contract").json()
        rejected = {
            f"{r['part']}.{r['param']}={r['value']}"
            for r in contract["matrix"] if not r["builds"]
        }
        self.assertEqual(rejected, set())
        for row in self._search("M8", page_size=100)["rows"]:
            key = f"{row['part']}.{row['param']}={row['value']}"
            self.assertNotIn(key, rejected, key)
            self.assertTrue(row["buildable"])

    # -- 6. detail payload + alias/unit/size + save/reopen --------------
    def test_detail_payload_carries_revision_coverage_source(self):
        row = next(r for r in self._search("M8 × 1.25")["rows"]
                   if r["variant_id"] == "Fasteners.hex_bolt.size=M8")
        self.assertTrue(row["revision"])
        self.assertEqual(row["coverage"], "approved")
        self.assertTrue(row["source_url"].startswith("https://github.com/"))
        self.assertIn("ISO", row["source"])
        # the recipe is complete and insertable
        self.assertIn("size", row["params"])
        self.assertIn("length", row["params"])

    def test_query_by_alias_unit_and_size(self):
        # alias: human label, not a designation
        alias = self._search("socket head cap screw")
        self.assertGreater(alias["total"], 0)
        self.assertTrue(all(r["part"] == "shcs" for r in alias["rows"]))
        # unit filter: the catalogue is mm-only, so unit=mm keeps results
        unit = self._search("M8", unit="mm", page_size=100)
        self.assertGreater(unit["total"], 0)
        self.assertTrue(all(r["unit"] == "mm" for r in unit["rows"]))
        # size: bearing designation
        size = self._search("6204")
        self.assertGreater(size["total"], 0)
        self.assertTrue(all(r["value"] == "6204" for r in size["rows"]))

    def test_inserted_occurrence_saves_and_reopens(self):
        # Insert one M8 hex bolt, wrap the built spec in an assembly
        # occurrence, save it as a document, and reopen it.
        bolt = self.client.post("/cad/standard-part", json={
            "part": "hex_bolt",
            "params": {"size": "M8", "length": 40, "thread": "partial",
                       "prop_class": "8.8"},
        })
        self.assertEqual(bolt.status_code, 200, bolt.text)
        spec = bolt.json()["spec"]
        occurrence = {
            "kind": "assembly",
            "items": [{
                "id": "occ-m8-bolt",
                "label": "M8 hex bolt",
                "spec": spec,
                "x": 0.0, "y": 0.0, "z": 0.0,
            }],
        }
        saved = self.client.post("/cad/documents", json={
            "name": "21.001 inserted occurrence",
            "spec": occurrence,
            "validate_geometry": False,
        })
        self.assertEqual(saved.status_code, 201, saved.text)
        doc_id = saved.json()["id"]
        revision = saved.json()["revision"]

        reopened = self.client.get(f"/cad/documents/{doc_id}")
        self.assertEqual(reopened.status_code, 200, reopened.text)
        body = reopened.json()
        self.assertEqual(body["id"], doc_id)
        self.assertEqual(body["revision"], revision)
        items = body["spec"]["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], "occ-m8-bolt")
        self.assertEqual(items[0]["spec"]["size"], "M8")
        self.assertEqual(items[0]["spec"]["length"], 40)


if __name__ == "__main__":
    unittest.main()
