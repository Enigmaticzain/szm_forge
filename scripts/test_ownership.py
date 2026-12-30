"""Shared ownership across real processes, checkouts and remotes. Everything is temporary and local."""
import contextlib
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from scripts import claims

TOOL = Path(claims.__file__).resolve()
AGENTS = 50


def clean_env(**extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SZM_OWNERSHIP_")}
    return dict(env, **extra)


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class Remote:
    """One bare remote and independent repositories that only share that remote."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.bare = self.folder / "remote.git"
        git("init", "-q", "--bare", str(self.bare))

    def checkout(self, name):
        path = self.folder / name
        git("init", "-q", str(path))
        git("remote", "add", "origin", str(self.bare), cwd=path)
        return path

    def refs(self):
        return git("for-each-ref", "--format=%(refname)", cwd=self.bare).splitlines()

    def ledger(self):
        return json.loads(git("show", f"{claims.LEDGER_REF}:{claims.LEDGER_FILE}", cwd=self.bare))


def start(checkout, *args, **env):
    return subprocess.Popen([sys.executable, "-B", str(TOOL), *args], cwd=checkout, env=clean_env(**env),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def finish(proc):
    out, err = proc.communicate(timeout=240)
    return proc.returncode, out, err


def run(checkout, *args, **env):
    return finish(start(checkout, *args, **env))


def claim_args(assignment, agent, *files):
    args = ["claim", assignment, "--holder", f"agent-{agent}", "--branch", f"arena/{agent}",
            "--session-id", f"s-{agent}"]
    for file in files:
        args += ["--file", file]
    return args


class RemoteCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.remote = Remote(tmp.name)

    def manager(self, store=None, **kw):
        kw.setdefault("ttl_seconds", 100)
        return claims.ClaimManager(store or claims.GitStore(str(self.remote.bare)), **kw)


class CrossEnvironmentTests(RemoteCase):
    def test_default_command_coordinates_two_repositories(self):
        a, b = self.remote.checkout("a"), self.remote.checkout("b")
        code, out, err = run(a, *claim_args("11.001", "a", "src/x.cpp"))
        self.assertEqual(code, 0, err)
        code, _, err = run(b, *claim_args("11.001", "b", "src/other.cpp"))
        self.assertEqual(code, 3, err)
        self.assertIn("conflict: 11.001 is actively claimed by agent-a", err)
        self.assertEqual(self.remote.refs(), [claims.LEDGER_REF])
        # Nothing appeared in either working tree or ref namespace.
        for repo in (a, b):
            self.assertEqual(git("status", "--porcelain", cwd=repo), "")
            self.assertEqual(git("for-each-ref", cwd=repo), "")

    def test_named_remote_is_resolved_in_the_calling_repository(self):
        a = self.remote.checkout("a")
        git("remote", "rename", "origin", "upstream", cwd=a)
        code, _, err = run(a, "--backend", "git", "--remote", "upstream", *claim_args("11.001", "a"))
        self.assertEqual(code, 0, err)
        self.assertIn("11.001", self.remote.ledger()["claims"])

    def test_relative_remote_and_subdirectory(self):
        a = self.remote.checkout("a")
        git("remote", "set-url", "origin", "../remote.git", cwd=a)
        (a / "deep/er").mkdir(parents=True)
        self.assertEqual(run(a / "deep/er", *claim_args("11.001", "a"))[0], 0)
        self.assertEqual(self.remote.refs(), [claims.LEDGER_REF])

    def test_shallow_worktree_and_mirror_configuration_keep_the_repository_unchanged(self):
        a = self.remote.checkout("a")
        git("config", "remote.origin.fetch", "+refs/*:refs/*", cwd=a)
        hook = a / ".git/hooks/pre-push"
        hook.write_text("#!/bin/sh\ntouch hook-ran\nexit 1\n")
        hook.chmod(0o755)
        git("-c", "user.name=T", "-c", "user.email=t@example.org", "commit", "--allow-empty", "-qm", "x", cwd=a)
        git("worktree", "add", "-q", "--detach", "../w", cwd=a)
        before = git("for-each-ref", cwd=a), git("count-objects", cwd=a)
        code, _, err = run(self.remote.folder / "w", *claim_args("11.001", "a"))
        self.assertEqual(code, 0, err)
        # The credential is shared with the main worktree of the same checkout.
        self.assertEqual(run(a, "heartbeat", "11.001", "--session-id", "s-a")[0], 0)
        self.assertEqual((git("for-each-ref", cwd=a), git("count-objects", cwd=a)), before)
        self.assertFalse(list(self.remote.folder.rglob("hook-ran")))

    def test_no_tracking_ref_even_when_git_matches_the_remote(self):
        """Pushing by name makes every Git version behave like recent ones do for a URL."""
        a = self.remote.checkout("a")
        git("config", "remote.origin.fetch", "+refs/*:refs/*", cwd=a)
        store = claims.GitStore("origin", a)
        store.push_url = "origin"
        self.manager(store).claim("11.001", holder="a", branch="a")
        self.assertEqual(self.remote.refs(), [claims.LEDGER_REF])
        self.assertEqual(git("for-each-ref", cwd=a), "")
        git("fsck", "--strict", cwd=a)

    def test_unavailable_coordination_never_falls_back_to_local_ownership(self):
        a = self.remote.checkout("a")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            closed = probe.getsockname()[1]
        for url, word in ((f"http://127.0.0.1:{closed}/r.git", "Cannot reach"),
                          (str(self.remote.folder / "gone.git"), "missing or not accessible")):
            git("remote", "set-url", "origin", url, cwd=a)
            before = sorted(p for p in a.rglob("*") if ".git" not in p.parts)
            code, out, err = run(a, *claim_args("11.001", "a"))
            self.assertEqual((code, out), (5, ""), err)
            self.assertIn("coordination unavailable", err)
            self.assertIn(word, err)
            self.assertNotIn("claimed", err)
            self.assertEqual(sorted(p for p in a.rglob("*") if ".git" not in p.parts), before)
        git("remote", "remove", "origin", cwd=a)
        code, _, err = run(a, *claim_args("11.001", "a"))
        self.assertEqual(code, 5)
        self.assertIn("Cannot resolve the ownership remote 'origin'", err)

    def test_file_backend_must_be_chosen_and_says_it_is_local(self):
        a = self.remote.checkout("a")
        self.assertEqual(run(a, "--backend", "file", *claim_args("11.001", "a"))[0], 5)
        code, _, err = run(a, "--backend", "file", "--store-path", str(self.remote.folder / "c.json"),
                           *claim_args("11.001", "a"))
        self.assertEqual(code, 0)
        self.assertIn("Other environments cannot see it", err)
        self.assertEqual(self.remote.refs(), [])

    def test_split_fetch_and_push_remotes_are_refused(self):
        a = self.remote.checkout("a")
        git("remote", "set-url", "--push", "origin", str(self.remote.folder / "fork.git"), cwd=a)
        code, _, err = run(a, *claim_args("11.001", "a"))
        self.assertEqual(code, 5)
        self.assertIn("one shared repository", err)

    def test_production_needs_owner_activation(self):
        self.assertEqual({claims.repository_of(url) for url in (
            "https://github.com/Enigmaticzain/szm_forge.git", "git@github.com:Enigmaticzain/szm_forge.git",
            "ssh://git@github.com/enigmaticzain/szm_forge", "https://x:y@github.com/Enigmaticzain/szm_forge/")},
            {claims.PRODUCTION_REPOSITORY})
        self.assertIsNone(claims.repository_of("https://example.org/Enigmaticzain/szm_forge"))
        self.assertIsNone(claims.repository_of("https://github.com.example.org/Enigmaticzain/szm_forge"))
        store = claims.GitStore(str(self.remote.bare))
        store.gated = True
        with self.assertRaises(claims.NotActivated):
            self.manager(store).claim("11.001", holder="a", branch="a")
        self.assertEqual(self.remote.refs(), [])
        self.assertIn("not activated", claims.notice(store))
        store.write(claims._empty(), None, activate=True)
        self.manager(store).claim("11.001", holder="a", branch="a")
        self.assertEqual(claims.notice(store), "")

    def test_only_local_paths_start_without_activation(self):
        for url in ("/tmp/r.git", "../r.git", "file:///tmp/r.git", "/tmp/a:b.git"):
            self.assertTrue(claims.is_local(url), url)
        for url in ("https://github.com/a/b", "http://127.0.0.1:9/git/szm_forge", "git@host:a/b", "host:a/b",
                    "ssh://h/a", "ext::sh -c x"):
            self.assertFalse(claims.is_local(url), url)
            self.assertTrue(claims.GitStore(url).gated)

    def test_doctor_changes_nothing(self):
        a = self.remote.checkout("a")
        code, out, _ = run(a, "doctor")
        self.assertEqual(code, 0)
        self.assertEqual((json.loads(out)["push_authorized"], self.remote.refs()), (True, []))


class FailureKindTests(RemoteCase):
    """Only a real owner is reported as a conflict."""

    def serve(self, status):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(status)
                if status == 401:
                    self.send_header("WWW-Authenticate", 'Basic realm="x"')
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *_):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://user:hunter2secret@127.0.0.1:{server.server_port}/r.git"

    def test_http_failures_are_told_apart_and_redacted(self):
        for status, kind in ((401, claims.StoreAuthError), (403, claims.StorePermissionError),
                             (404, claims.StoreConfigError), (503, claims.StoreUnavailable)):
            with self.subTest(status=status), self.assertRaises(claims.StoreError) as caught:
                self.manager(claims.GitStore(self.serve(status)), attempts=1).claim("11.001", holder="a", branch="a")
            self.assertIs(type(caught.exception), kind, caught.exception)
            self.assertNotIsInstance(caught.exception, claims.ClaimConflict)
            self.assertNotIn("hunter2secret", str(caught.exception))

    def test_policy_rejection_is_permission_not_ownership(self):
        hook = self.remote.bare / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\necho 'ownership refs are closed' >&2\nexit 1\n")
        hook.chmod(0o755)
        with self.assertRaises(claims.StorePermissionError):
            self.manager().claim("11.001", holder="a", branch="a")
        hook.unlink()
        git("config", "receive.hideRefs", "refs/claims", cwd=self.remote.bare)
        with self.assertRaises(claims.StorePermissionError):
            self.manager().claim("11.001", holder="a", branch="a")
        self.assertEqual(self.remote.refs(), [])

    def test_hanging_server_times_out_without_a_claim(self):
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen(8)
            store = claims.GitStore(f"http://127.0.0.1:{server.getsockname()[1]}/r.git", timeout=0.5)
            began = time.monotonic()
            with self.assertRaises(claims.StoreUnavailable):
                self.manager(store, attempts=2).claim("11.001", holder="a", branch="a")
            self.assertLess(time.monotonic() - began, 15)

    def test_damaged_ledger_is_never_read_as_free(self):
        work = self.remote.checkout("w")
        self.manager().claim("11.001", holder="a", branch="a")
        state = self.remote.ledger()
        leaked = json.loads(json.dumps(state))
        # An unexpected field alone invalidates the record. Never persist a live claim token.
        leaked["claims"]["11.001"]["token"] = "synthetic-invalid-field"
        for content in ("{", "[]", json.dumps({**state, "schema": "other/9"}), json.dumps(leaked)):
            (work / claims.LEDGER_FILE).write_text(content)
            git("add", claims.LEDGER_FILE, cwd=work)
            git("-c", "user.name=T", "-c", "user.email=t@example.org", "commit", "-qm", "x", cwd=work)
            git("push", "-q", "-f", "origin", f"HEAD:{claims.LEDGER_REF}", cwd=work)
            with self.assertRaises(claims.StoreCorrupt):
                self.manager().claim("11.002", holder="b", branch="b")
            with self.assertRaises(claims.StoreCorrupt):
                self.manager().active_claims()
        broken = self.remote.folder / "claims.json"
        broken.write_text("{")
        with self.assertRaises(claims.StoreCorrupt):
            self.manager(claims.FileStore(broken)).claim("11.001", holder="a", branch="a")


class ScopeTests(RemoteCase):
    def test_paths_are_normalized_and_kept_inside_the_repository(self):
        for raw, expected in (("./src//a.cpp", "src/a.cpp"), ("src\\ui\\x.ts", "src/ui/x.ts"), ("src/", "src"),
                              ("src/../docs/x", "docs/x"), ("src/**/*.cpp", "src"), ("*.md", "."), (" a/b ", "a/b")):
            self.assertEqual(claims.normalize_scope(raw), expected)
        for bad in ("", "  ", "../x", "a/../../x", "/etc/passwd", "C:\\x", None, 7, "a\0b"):
            with self.subTest(bad=bad), self.assertRaises(claims.ClaimError):
                claims.normalize_scope(bad)
        with self.assertRaises(claims.ClaimError):
            self.manager().claim("11.001", holder="a", branch="a", files="src/a.cpp")

    def test_equal_folder_and_case_variants_overlap(self):
        for left, right in (("src/a", "src/a"), ("src", "src/a/b.cpp"), ("src/a/b.cpp", "./src/"), (".", "x"),
                            ("SRC/A.cpp", "src/a.cpp"), ("docs/e\u0301.md", "docs/\u00e9.md"), ("src/*.cpp", "src/z.h")):
            pair = claims.normalize_scope(left), claims.normalize_scope(right)
            self.assertTrue(claims.paths_overlap(*pair) and claims.paths_overlap(*reversed(pair)), pair)
        for left, right in (("src/a", "src/ab"), ("src/a.cpp", "src/a.cpp.md"), ("a/src", "src")):
            self.assertFalse(claims.paths_overlap(left, right))

    def test_tracked_symlink_reserves_the_real_folder(self):
        a = self.remote.checkout("a")
        (a / "real").mkdir()
        (a / "alias").symlink_to("real")
        self.assertEqual(claims.repository_scope(["alias/x.cpp"], a), ["alias/x.cpp", "real/x.cpp"])

    def test_simultaneous_assignments_cannot_share_a_file(self):
        """Both workers have validated the same inventory before either one writes."""
        for left, right in (("src/shared.cpp", "src/shared.cpp"), ("src", "src/shared.cpp"),
                            ("./src//shared.cpp", "SRC/shared.cpp")):
            with self.subTest(left=left, right=right), tempfile.TemporaryDirectory() as folder:
                remote, barrier, results = Remote(folder), threading.Barrier(2), {}

                class Synchronized(claims.GitStore):
                    waited = False

                    def write(self, *args, **kw):
                        if not self.waited:
                            self.waited = True
                            barrier.wait(30)
                        return super().write(*args, **kw)

                def work(key, file):
                    try:
                        self.manager(Synchronized(str(remote.bare))).claim(key, holder=key, branch=key, files=[file])
                        results[key] = "claimed"
                    except claims.ClaimConflict as exc:
                        results[key] = str(exc)
                threads = [threading.Thread(target=work, args=pair)
                           for pair in (("11.003", left), ("11.004", right))]
                [t.start() for t in threads]
                [t.join(60) for t in threads]
                self.assertEqual(sorted(v == "claimed" for v in results.values()), [False, True], results)
                self.assertTrue(any("overlaps" in v for v in results.values()))
                self.assertEqual(len(remote.ledger()["claims"]), 1)

    def test_same_session_can_extend_its_scope_only_into_free_paths(self):
        m = self.manager()
        m.claim("11.001", session_id="a", holder="a", branch="a", files=["src/a"], now=0)
        m.claim("11.002", session_id="b", holder="b", branch="b", files=["src/b"], now=0)
        m.claim("11.001", session_id="a", holder="a", branch="a", files=["src/c"], now=1)
        self.assertEqual(m.get("11.001")["files"], ["src/a", "src/c"])
        with self.assertRaises(claims.ClaimConflict):
            m.claim("11.001", session_id="a", holder="a", branch="a", files=["src/b/x"], now=2)
        self.assertEqual(m.get("11.001")["files"], ["src/a", "src/c"])

    def test_integration_and_workers_exclude_each_other(self):
        m = self.manager()
        m.claim("11.001", session_id="a", holder="a", branch="a", exclusive_with=["11B.001"], now=0)
        with self.assertRaisesRegex(claims.ClaimConflict, "11B.001 cannot start while 11.001"):
            m.claim("11B.001", holder="i", branch="i", exclusive_with=["11.001", "11.002"], now=1)
        m.release("11.001", session_id="a", now=2)
        m.claim("11B.001", holder="i", branch="i", exclusive_with=["11.001", "11.002"], now=3)
        with self.assertRaises(claims.ClaimConflict):
            m.claim("11.002", holder="b", branch="b", exclusive_with=["11B.001"], now=4)


def stores(folder):
    """The same guarantees hold for every store."""
    remote = Remote(folder)
    return {"git": lambda: claims.GitStore(str(remote.bare)),
            "file": lambda: claims.FileStore(Path(folder) / "claims.json"),
            "memory": (lambda one: lambda: one)(claims.MemoryStore())}


class StaleTransitionTests(unittest.TestCase):
    """A decision made on an old revision must not touch newer ownership."""

    def interrupted(self, store, action):
        """Run *action* after the ledger was read and validated, just before the write."""
        real, done = store.write, []

        def write(*args, **kw):
            if not done:
                done.append(1)
                action()
            return real(*args, **kw)
        store.write = write
        return store

    def each_store(self):
        for name in ("git", "file", "memory"):
            with self.subTest(store=name), tempfile.TemporaryDirectory() as folder:
                make = stores(folder)[name]
                admin = claims.ClaimManager(make(), ttl_seconds=100)
                first = admin.claim("11.005", session_id="A", holder="A", branch="a", files=["src/a"], now=0)
                yield make, admin, first

    def test_delayed_operation_cannot_undo_a_transfer(self):
        operations = {
            "heartbeat": lambda m, t: m.heartbeat("11.005", session_id="A", token=t, now=50),
            "release": lambda m, t: m.release("11.005", session_id="A", token=t, now=50),
            "transfer": lambda m, t: m.transfer("11.005", session_id="A", token=t, to_session_id="C",
                                                to_holder="C", now=50),
            "extend": lambda m, t: m.claim("11.005", session_id="A", token=t, holder="A", branch="a",
                                           files=["src/more"], now=50),
        }
        for name, operation in operations.items():
            with self.subTest(operation=name):
                for make, admin, first in self.each_store():
                    moved = {}

                    def handover():
                        moved.update(admin.transfer("11.005", session_id="A", token=first["token"],
                                                    to_session_id="B", to_holder="B", now=40))
                    delayed = claims.ClaimManager(self.interrupted(make(), handover), ttl_seconds=100)
                    with self.assertRaises(claims.ClaimError) as caught:
                        operation(delayed, first["token"])
                    self.assertNotIsInstance(caught.exception, claims.StoreError)
                    now = admin.get("11.005")
                    self.assertEqual((now["session_id"], now["heartbeat_at"], now["files"]), ("B", 40, ["src/a"]))
                    admin.heartbeat("11.005", session_id="B", token=moved["token"], now=60)

    def test_delayed_operation_cannot_undo_a_release_and_new_claim(self):
        for make, admin, first in self.each_store():
            def replaced():
                admin.release("11.005", session_id="A", token=first["token"], now=10)
                admin.claim("11.005", session_id="B", holder="B", branch="b", now=11)
            delayed = claims.ClaimManager(self.interrupted(make(), replaced), ttl_seconds=100)
            with self.assertRaisesRegex(claims.ClaimError, "stale owner"):
                delayed.heartbeat("11.005", session_id="A", token=first["token"], now=12)
            self.assertEqual(admin.get("11.005")["session_id"], "B")

    def test_expired_claim_race_has_one_new_owner(self):
        for make, admin, first in self.each_store():
            rival = self.interrupted(make(), lambda: admin.claim("11.005", session_id="B", holder="B",
                                                                 branch="b", now=200))
            with self.assertRaises(claims.ClaimConflict):
                claims.ClaimManager(rival, ttl_seconds=100).claim("11.005", session_id="C", holder="C",
                                                                  branch="c", now=200)
            self.assertEqual(admin.get("11.005")["session_id"], "B")

    def test_heartbeat_wins_over_a_takeover_that_saw_the_old_expiry(self):
        for make, admin, first in self.each_store():
            rival = self.interrupted(make(), lambda: admin.heartbeat("11.005", session_id="A",
                                                                     token=first["token"], now=99))
            with self.assertRaises(claims.ClaimConflict):
                claims.ClaimManager(rival, ttl_seconds=100).claim("11.005", session_id="B", holder="B",
                                                                  branch="b", now=101)
            self.assertEqual(admin.get("11.005")["session_id"], "A")

    def test_reconcile_uses_the_revision_it_reports(self):
        for make, admin, first in self.each_store():
            late = self.interrupted(make(), lambda: admin.claim("11.006", session_id="N", holder="N",
                                                                branch="n", now=5))
            report = claims.ClaimManager(late, ttl_seconds=100).reconcile(published=["11.005"], now=6)
            self.assertEqual(report["released_published"], ["11.005"])
            self.assertEqual(sorted(admin.store.all()), ["11.006"])

    def test_every_transition_of_a_stale_or_expired_owner_is_refused(self):
        for make, admin, first in self.each_store():
            for call in (lambda: admin.heartbeat("11.005", session_id="A", token="guess", now=1),
                         lambda: admin.release("11.005", session_id="B", token=first["token"], now=1),
                         lambda: admin.heartbeat("11.005", session_id="A", token=first["token"], now=100),
                         lambda: admin.transfer("11.005", session_id="A", token=first["token"],
                                                to_session_id="B", to_holder="B", now=100)):
                before = admin.store.all()
                with self.assertRaises(claims.ClaimError):
                    call()
                self.assertEqual(admin.store.all(), before)

    def test_clock_grace_protects_the_owner_and_dispatch_agrees(self):
        m = claims.ClaimManager(claims.MemoryStore(), ttl_seconds=1000, clock_grace=claims.CLOCK_GRACE)
        m.claim("11.001", session_id="a", holder="a", branch="a", now=0)
        with self.assertRaises(claims.ClaimConflict):
            m.claim("11.001", session_id="b", holder="b", branch="b", now=1049)
        self.assertEqual(m.active_assignments(now=1049), {"11.001"})
        self.assertEqual(m.active_assignments(now=1050), set())
        m.claim("11.001", session_id="b", holder="b", branch="b", now=1050)


class CredentialTests(RemoteCase):
    def everything_shared(self):
        """Every object the remote has ever received, reachable or not."""
        names = git("cat-file", "--batch-all-objects", "--batch-check=%(objectname)", "--unordered",
                    cwd=self.remote.bare).split()
        return "".join(git("cat-file", "-p", name, cwd=self.remote.bare) for name in names)

    def test_tokens_stay_on_the_machine_that_created_them(self):
        a, b, c = (self.remote.checkout(n) for n in "abc")
        said = []

        def tool(repo, *args, code=0):
            result = run(repo, *args)
            self.assertEqual(result[0], code, result[2])
            said.extend(result[1:])
            return result[1]
        tool(a, *claim_args("11.001", "a", "src/a"))
        tool(a, "heartbeat", "11.001", "--session-id", "s-a")
        # A public session name is not enough to act for its owner.
        for args in (("heartbeat", "11.001", "--session-id", "s-a"), ("release", "11.001", "--session-id", "s-a")):
            tool(b, *args, code=4)
        tool(b, *claim_args("11.001", "a", "src/a"), code=3)
        offer = json.loads(tool(b, "prepare", "11.001", "--session-id", "s-b"))
        tool(a, "transfer", "11.001", "--session-id", "s-a", "--to-session-id", "s-b", "--to-holder", "agent-b",
             "--to-verifier", offer["verifier"])
        tool(a, "heartbeat", "11.001", "--session-id", "s-a", code=4)
        tool(c, "heartbeat", "11.001", "--session-id", "s-b", code=4)
        tool(b, "heartbeat", "11.001", "--session-id", "s-b")
        tool(c, "list")
        tool(c, "show", "11.001")
        tokens = []
        for repo in (a, b):
            file = repo / ".git/szm-ownership/credentials.json"
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)
            tokens += json.loads(file.read_text()).values()
        self.assertTrue(tokens)
        # A handed-over credential is dropped locally, so also search for anything token-shaped.
        shared = self.everything_shared() + "".join(said)
        for token in tokens:
            self.assertNotIn(token, shared)
        self.assertNotIn('"token"', shared)
        self.assertFalse(re.findall(r"(?<![\w-])[\w-]{43}(?![\w-])", shared))
        self.assertNotIn("verifier", "".join(said[-4:]))

    def test_store_holds_only_a_bound_verifier(self):
        m = self.manager()
        first = m.claim("11.001", session_id="a", holder="a", branch="a")
        record = m.store.get("11.001")
        self.assertEqual(set(record), claims.RECORD_FIELDS)
        self.assertGreaterEqual(len(first["token"]), 43)
        self.assertNotIn(hashlib.sha256(first["token"].encode()).hexdigest(), json.dumps(record))
        self.assertNotEqual(record["verifier"], claims.verifier_for("11.002", "a", first["token"]))
        self.assertNotIn("token", m.get("11.001"))
        self.assertEqual(set(m.public()["11.001"]), set(claims.PUBLIC_FIELDS))

    def test_no_command_accepts_a_token_on_the_command_line(self):
        with contextlib.redirect_stdout(io.StringIO()) as text, contextlib.redirect_stderr(text):
            for mode in ("claim", "heartbeat", "release", "transfer", "prepare"):
                with self.assertRaises(SystemExit):
                    claims.main([mode, "--help"])
        self.assertNotIn("--token", text.getvalue())


class InterruptionTests(RemoteCase):
    def lossy(self, *, after, times=1):
        """A store whose connection drops before or after the server applied the write."""
        store = claims.GitStore(str(self.remote.bare))
        real, left = store.write, [times]

        def write(*args, **kw):
            if left[0]:
                left[0] -= 1
                if after:
                    real(*args, **kw)
                raise claims.StoreUnavailable("connection reset", uncertain=True)
            return real(*args, **kw)
        store.write = write
        return store

    def test_lost_reply_is_recognised_as_our_own_write(self):
        m = self.manager(self.lossy(after=True))
        mine = m.claim("11.001", session_id="a", holder="a", branch="a", now=0)
        self.assertEqual(len(self.remote.ledger()["journal"]), 1)
        for step in ("heartbeat", "transfer", "release"):
            m.store = self.lossy(after=True)
            if step == "heartbeat":
                self.assertEqual(m.heartbeat("11.001", session_id="a", now=10)["expires_at"], 110)
            elif step == "transfer":
                m.transfer("11.001", session_id="a", to_session_id="b", to_holder="b", now=20)
                self.assertEqual(self.remote.ledger()["claims"]["11.001"]["session_id"], "b")
            else:
                m.release("11.001", session_id="b", now=30)
        self.assertEqual([row["kind"] for row in self.remote.ledger()["journal"]],
                         ["claim", "heartbeat", "transfer", "release"])
        self.assertEqual(self.remote.ledger()["claims"], {})
        self.assertTrue(mine["token"])

    def test_dropped_request_is_retried_once_applied_once(self):
        m = self.manager(self.lossy(after=False, times=2))
        m.claim("11.001", session_id="a", holder="a", branch="a")
        self.assertEqual(len(self.remote.ledger()["journal"]), 1)

    def test_unknown_result_is_reported_and_can_be_resolved(self):
        keyring = claims.MemoryKeyring()
        m = self.manager(self.lossy(after=True), keyring=keyring, attempts=1)
        with self.assertRaisesRegex(claims.StoreUnavailable, "unknown. Do not start work"):
            m.claim("11.001", session_id="a", holder="a", branch="a")
        again = self.manager(keyring=keyring).claim("11.001", session_id="a", holder="a", branch="a")
        self.assertEqual(again["session_id"], "a")
        self.assertEqual(len(self.remote.ledger()["journal"]), 1)

    def test_killed_claim_can_be_resumed_by_the_same_checkout_only(self):
        a, b = self.remote.checkout("a"), self.remote.checkout("b")
        hook = self.remote.bare / "hooks/post-receive"
        hook.write_text("#!/bin/sh\ntouch applied\nsleep 30\n")
        hook.chmod(0o755)
        proc = subprocess.Popen([sys.executable, "-B", str(TOOL), *claim_args("11.001", "a")], cwd=a,
                                env=clean_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        applied = self.remote.bare / "applied"
        for _ in range(300):
            if applied.exists():
                break
            time.sleep(0.05)
        proc.send_signal(signal.SIGKILL)
        proc.wait()
        self.assertTrue(applied.exists())
        hook.unlink()
        self.assertEqual(run(b, *claim_args("11.001", "a"))[0], 3)
        self.assertEqual(run(a, *claim_args("11.001", "a"))[0], 0)
        self.assertEqual(run(a, "heartbeat", "11.001", "--session-id", "s-a")[0], 0)


class FiftyAgentTests(RemoteCase):
    """Fifty operating system processes, each in its own repository."""

    def race(self, make_args):
        repos = [self.remote.checkout(f"env{i}") for i in range(AGENTS)]
        procs = [start(repo, *make_args(i)) for i, repo in enumerate(repos)]
        return repos, [finish(p) for p in procs]

    def test_one_assignment_has_one_owner(self):
        _, results = self.race(lambda i: claim_args("11.009", i, f"src/{i}.cpp"))
        codes = [code for code, _, _ in results]
        self.assertEqual((codes.count(0), codes.count(3)), (1, AGENTS - 1), results)
        self.assertEqual(list(self.remote.ledger()["claims"]), ["11.009"])

    def test_different_assignments_never_share_a_scope(self):
        """25 pairs. Each pair wants the same folder through two spellings, under different IDs."""
        def wants(i):
            pair = i // 2
            return claim_args(f"demo-{i}", i, f"src/m{pair}" if i % 2 else f"./src//M{pair}/file.cpp")
        repos, results = self.race(wants)
        codes = [code for code, _, _ in results]
        self.assertEqual((codes.count(0), codes.count(3)), (AGENTS // 2, AGENTS // 2), results)
        kept = self.remote.ledger()["claims"]
        self.assertEqual(len(kept), AGENTS // 2)
        for pair in range(AGENTS // 2):
            self.assertEqual(sum(codes[i] == 0 for i in (2 * pair, 2 * pair + 1)), 1)
        # All winners keep their claims alive at the same moment.
        winners = [i for i, code in enumerate(codes) if code == 0]
        beats = [start(repos[i], "heartbeat", f"demo-{i}", "--session-id", f"s-{i}") for i in winners]
        self.assertEqual([finish(p)[0] for p in beats], [0] * len(winners))
        self.assertEqual(set(self.remote.ledger()["claims"]), set(kept))


if __name__ == "__main__":
    unittest.main()
