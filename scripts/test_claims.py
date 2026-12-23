"""Offline tests for concurrent AI assignment ownership. No production writes."""
import json
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from scripts import claims


def make_bare_remote(root):
    bare = Path(root) / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    return bare


class ClaimLogicTests(unittest.TestCase):
    def setUp(self):
        self.mgr = claims.ClaimManager(claims.MemoryStore(), ttl_seconds=100)

    def test_claim_blocks_second_session_and_same_session_is_idempotent(self):
        first = self.mgr.claim("11.001", session_id="s1", holder="agent-a",
                               branch="arena/a", now=1000.0)
        self.assertEqual(self.mgr.claim("11.001", session_id="s1", holder="agent-a",
                                        branch="arena/a", now=1001.0)["token"], first["token"])
        with self.assertRaises(claims.ClaimConflict):
            self.mgr.claim("11.001", session_id="s2", holder="agent-b",
                           branch="arena/b", now=1001.0)

    def test_shared_github_login_distinguished_by_session(self):
        # Two agents, one login: session_id still prevents double-claim.
        self.mgr.claim("11.002", session_id="s1", holder="Enigmaticzain", branch="a", now=0)
        with self.assertRaises(claims.ClaimConflict):
            self.mgr.claim("11.002", session_id="s2", holder="Enigmaticzain", branch="b", now=1)

    def test_expiry_allows_reclaim_and_stale_heartbeat_fails(self):
        first = self.mgr.claim("11.003", session_id="s1", holder="a", branch="a", now=0)
        with self.assertRaises(claims.ClaimError):
            self.mgr.heartbeat("11.003", session_id="s1", token="wrong", now=10)
        with self.assertRaises(claims.ClaimError):
            self.mgr.heartbeat("11.003", session_id="s1", token=first["token"], now=200)  # expired
        second = self.mgr.claim("11.003", session_id="s2", holder="b", branch="b", now=200)
        self.assertNotEqual(second["session_id"], first["session_id"])

    def test_heartbeat_extends_and_transfer_rotates_token(self):
        first = self.mgr.claim("11.004", session_id="s1", holder="a", branch="a", now=0)
        hb = self.mgr.heartbeat("11.004", session_id="s1", token=first["token"], now=90)
        self.assertEqual(hb["expires_at"], 190)
        moved = self.mgr.transfer("11.004", session_id="s1", token=first["token"],
                                  to_session_id="s2", to_holder="b", now=100)
        self.assertEqual(moved["session_id"], "s2")
        self.assertNotEqual(moved["token"], first["token"])
        with self.assertRaises(claims.ClaimError):
            self.mgr.heartbeat("11.004", session_id="s1", token=first["token"], now=110)
        with self.assertRaises(claims.ClaimError):
            self.mgr.release("11.004", session_id="s2", token=first["token"], now=110)
        self.assertTrue(self.mgr.release("11.004", session_id="s2", token=moved["token"], now=110))

    def test_overlapping_file_scope_blocks_different_assignment(self):
        self.mgr.claim("11.005", session_id="s1", holder="a", branch="a",
                       files=["src/a.py"], now=0)
        with self.assertRaises(claims.ClaimConflict):
            self.mgr.claim("11.006", session_id="s2", holder="b", branch="b",
                           files=["src/a.py", "src/b.py"], now=1)
        self.mgr.claim("11.006", session_id="s2", holder="b", branch="b",
                       files=["src/b.py"], now=1)

    def test_reconcile_releases_published_and_flags_orphans(self):
        self.mgr.claim("11.007", session_id="s1", holder="a", branch="gone", now=0)
        self.mgr.claim("11.008", session_id="s2", holder="b", branch="keep", now=0)
        report = self.mgr.reconcile(published=["11.007"], known_branches=["keep"],
                                    known_prs=[], now=10)
        self.assertEqual(report["released_published"], ["11.007"])
        self.assertEqual(report["orphans"], [])
        self.assertIsNone(self.mgr.get("11.007"))
        gone = self.mgr.reconcile(known_branches=["other"], known_prs=[], now=11)
        self.assertEqual(gone["orphans"], ["11.008"])
        self.assertIsNotNone(self.mgr.get("11.008"))  # Reported for a person to check, never dropped.


class ConcurrentClaimTests(unittest.TestCase):
    def _race(self, mgr, n=50):
        def attempt(i):
            try:
                mgr.claim("11.009", session_id=f"s{i}", holder=f"agent-{i}",
                          branch=f"arena/{i}", now=1000.0)
                return "ok"
            except claims.ClaimConflict:
                return "conflict"
        with ThreadPoolExecutor(max_workers=n) as pool:
            return list(pool.map(attempt, range(n)))

    def test_50_simultaneous_file_store_claims_one_winner(self):
        with tempfile.TemporaryDirectory() as tmp:
            mgr = claims.ClaimManager(claims.FileStore(Path(tmp) / "claims.json"), ttl_seconds=100)
            results = self._race(mgr)
            self.assertEqual(results.count("ok"), 1, results)
            self.assertEqual(results.count("conflict"), 49)
            self.assertEqual(len(mgr.store.all()), 1)

    def test_50_simultaneous_git_store_claims_one_winner(self):
        with tempfile.TemporaryDirectory() as tmp:
            bare = make_bare_remote(tmp)
            mgr = claims.ClaimManager(claims.GitStore(str(bare)), ttl_seconds=100)
            results = self._race(mgr)
            self.assertEqual(results.count("ok"), 1, results)
            self.assertEqual(results.count("conflict"), 49)
            self.assertEqual(len(mgr.store.all()), 1)

    def test_git_store_heartbeat_and_release_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            mgr = claims.ClaimManager(claims.GitStore(str(make_bare_remote(tmp))), ttl_seconds=100)
            first = mgr.claim("11.010", session_id="s1", holder="a", branch="a", now=0)
            hb = mgr.heartbeat("11.010", session_id="s1", token=first["token"], now=90)
            self.assertEqual(hb["expires_at"], 190)
            self.assertTrue(mgr.release("11.010", session_id="s1", token=first["token"], now=100))
            self.assertIsNone(mgr.get("11.010"))


if __name__ == "__main__":
    unittest.main()
