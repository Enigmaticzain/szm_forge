import unittest

from scripts import plan
from scripts.worker_rehearsal.legacy import diagnosis, SAMPLES


class Legacy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs, cls.record = plan.load()
        cls.products = plan.working_products(cls.jobs)

    def test_absent_historical_source(self):
        result = diagnosis("11.001", self.jobs, self.record, {})
        self.assertIsNone(result["product"])
        self.assertEqual(result["missing"], "10B.001")
        self.assertIn("unverified", result["status"])
        self.assertIn("CONTROL", result["owner"])
        self.assertIn("--context 11.001", result["verify"])
        actual = diagnosis("11.001", self.jobs, self.record, self.products)
        self.assertEqual(actual["product"], plan.flow.SOURCE)
        self.assertEqual(actual["package"], plan.flow.ARCHIVE)

    def test_recovery(self):
        rows = [diagnosis(k, self.jobs, self.record, self.products) for k in SAMPLES]
        self.assertEqual(rows[-1]["inputs"], list(SAMPLES[:-1]))
        self.assertEqual(rows[-2]["batch"], 14)
        self.assertEqual(len(rows[-2]["proposals"]), 2)
        for row in rows:
            self.assertTrue(row["preview"])
            self.assertEqual(row["product"], self.products[13])
            self.assertIn("lookup.py " + row["id"], row["lookup"])
        for row in (rows[2], rows[-1]):
            self.assertIn("laptop", row["where"].lower())
            self.assertIn("supplier", row["hold"])
