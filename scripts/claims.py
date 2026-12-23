#!/usr/bin/env python3
"""Atomic concurrent AI assignment ownership for SZM Forge.

One authoritative coordination layer, built on the existing planning
infrastructure (``plan.py`` / ``dispatch.py`` / ``returns.py``): it does
not create a second planning system. A claim identifies an *execution
session* (``session_id`` + secret ``token``), not a GitHub login, so
many agents sharing one account can still be told apart.

Backends
--------
* ``FileStore`` -- a single JSON file guarded by a process lock and
  ``fcntl.flock``. Suitable for one machine / local simulation.
* ``GitStore`` -- one ref per claim (``refs/claims/<assignment>``) on a
  git remote. Creation is a non-force push: only the first push wins,
  which is atomic across separate cloud environments. Heartbeats and
  transfers use ``--force-with-lease`` against the observed SHA, so a
  stale owner cannot overwrite a newer claim. Production use is
  ``--backend git --remote origin`` and requires the owner to allow
  pushes to ``refs/claims/*``; tests use a local bare remote and never
  touch a production branch.
* ``MemoryStore`` -- unit tests only.

A claim expires when ``heartbeat_at + ttl`` passes. Expired claims are
reclaimable; live claims block every other session, including claims
for a different assignment whose file scope overlaps. Completed
(published) assignments are never re-dispatchable: ``reconcile``
releases claims for published work and reports orphan claims.

No local lock file alone is sufficient for production: use GitStore.
"""
from __future__ import annotations

import argparse
import copy
import contextlib
import fcntl
import json
import os
from pathlib import Path
import secrets
import subprocess
import threading
import time
import uuid

DEFAULT_TTL_SECONDS = 3600


class ClaimError(ValueError):
    """Invalid claim operation (stale owner, bad token, expiry, ...)."""


class ClaimConflict(ClaimError):
    """The assignment or its file scope is already actively claimed."""


def _now(clock):
    return float(clock()) if clock is not None else time.time()


def _is_expired(claim, now):
    return now >= claim["expires_at"]


def _overlap(a_files, b_files):
    return bool(set(a_files or ()) & set(b_files or ()))


# ---------------------------------------------------------------- stores

class MemoryStore:
    def __init__(self):
        self._lock = threading.RLock()
        self._claims = {}

    @contextlib.contextmanager
    def locked(self):
        with self._lock:
            yield

    def get(self, assignment):
        return copy.deepcopy(self._claims.get(assignment))

    def all(self):
        return copy.deepcopy(self._claims)

    def put(self, claim):
        self._claims[claim["assignment"]] = copy.deepcopy(claim)

    def delete(self, assignment):
        self._claims.pop(assignment, None)


class FileStore:
    """JSON-file store, atomic via lock file + os.replace."""

    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._local = threading.local()

    @contextlib.contextmanager
    def locked(self):
        # Re-entrant for the owning thread: get()/put() are called from
        # inside claim()/heartbeat() which already hold the lock. A
        # second flock() on a new fd from the same process would
        # deadlock, so only the outermost acquisition takes the flock.
        if getattr(self._local, "depth", 0):
            self._local.depth += 1
            try:
                yield
            finally:
                self._local.depth -= 1
            return
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fh = open(self.path.parent / ".claims.lock", "a+")
            try:
                fcntl.flock(fh, fcntl.LOCK_EX)
                self._local.depth = 1
                yield
            finally:
                self._local.depth = 0
                fcntl.flock(fh, fcntl.LOCK_UN)
                fh.close()

    def _read(self):
        if not self.path.is_file():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return {}
        return data if isinstance(data, dict) else {}

    def get(self, assignment):
        with self.locked():
            return self._read().get(assignment)

    def all(self):
        with self.locked():
            return self._read()

    def put(self, claim):
        with self.locked():
            data = self._read()
            data[claim["assignment"]] = claim
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            os.replace(tmp, self.path)

    def delete(self, assignment):
        with self.locked():
            data = self._read()
            if assignment in data:
                del data[assignment]
                tmp = self.path.with_suffix(".tmp")
                tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
                os.replace(tmp, self.path)


class GitStore:
    """One git ref per claim; creation is an atomic non-force push."""

    def __init__(self, remote, prefix="refs/claims"):
        self.remote = str(remote)
        self.prefix = prefix.rstrip("/")

    def _ref(self, assignment):
        return f"{self.prefix}/{assignment}"

    def _git(self, *args, cwd=None, check=True, input_text=None):
        proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                              text=True, input=input_text)
        if check and proc.returncode != 0:
            raise ClaimError(f"git {' '.join(args)} failed: {proc.stderr.strip()[:300]}")
        return proc

    def _temp_repo(self):
        import tempfile
        tmp = tempfile.mkdtemp(prefix="szm-claim-")
        self._git("init", "-q", "-b", "main", tmp)
        self._git("config", "user.email", "claims@szm-forge.invalid", cwd=tmp)
        self._git("config", "user.name", "SZM claims", cwd=tmp)
        self._git("remote", "add", "origin", self.remote, cwd=tmp)
        return tmp

    def get(self, assignment):
        proc = self._git("ls-remote", self.remote, self._ref(assignment), check=False)
        if not proc.stdout.strip():
            return None
        sha = proc.stdout.split()[0]
        tmp = self._temp_repo()
        try:
            self._git("fetch", "-q", "origin", f"{sha}:refs/claim-read", cwd=tmp, check=False)
            out = self._git("show", "refs/claim-read:claim.json", cwd=tmp, check=False)
            if out.returncode != 0:
                return None
            data = json.loads(out.stdout)
            return data if isinstance(data, dict) else None
        finally:
            subprocess.run(["rm", "-rf", tmp], capture_output=True)

    def all(self):
        proc = self._git("ls-remote", self.remote, f"{self.prefix}/*", check=False)
        found = {}
        for line in proc.stdout.splitlines():
            parts = line.split()
            if len(parts) < 2:
                continue
            assignment = parts[1].removeprefix(self.prefix + "/")
            if assignment and not assignment.endswith("/"):
                claim = self.get(assignment)
                if claim:
                    found[assignment] = claim
        return found

    def put(self, claim, *, create_only=False, expect_sha=None):
        """Create (create_only) or update with lease (expect_sha)."""
        tmp = self._temp_repo()
        try:
            ref = self._ref(claim["assignment"])
            if expect_sha:
                self._git("fetch", "-q", "origin", f"{expect_sha}:refs/claim-edit", cwd=tmp)
                self._git("checkout", "-q", "refs/claim-edit", cwd=tmp)
            else:
                self._git("checkout", "-q", "--orphan", "claim-tmp", cwd=tmp)
                self._git("rm", "-q", "-rf", ".", cwd=tmp, check=False)
            (Path(tmp) / "claim.json").write_text(
                json.dumps(claim, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            self._git("add", "claim.json", cwd=tmp)
            self._git("commit", "-q", "-m", f"claim {claim['assignment']}", cwd=tmp)
            if create_only:
                proc = self._git("push", "origin", f"HEAD:{ref}", cwd=tmp, check=False)
                if proc.returncode != 0:
                    raise ClaimConflict(
                        f"{claim['assignment']} claim already exists on {self.remote}")
                return
            proc = self._git("push", f"--force-with-lease={ref}:{expect_sha}",
                             "origin", f"HEAD:{ref}", cwd=tmp, check=False)
            if proc.returncode != 0:
                raise ClaimConflict("lease rejected: claim changed by another session")
        finally:
            subprocess.run(["rm", "-rf", tmp], capture_output=True)

    def delete(self, assignment, *, expect_sha=None):
        proc = self._git("ls-remote", self.remote, self._ref(assignment), check=False)
        if not proc.stdout.strip():
            return
        sha = expect_sha or proc.stdout.split()[0]
        proc = self._git("push", f"--force-with-lease={self._ref(assignment)}:{sha}",
                         self.remote, ":refs/" + self._ref(assignment).removeprefix("refs/"), check=False)
        if proc.returncode != 0:
            raise ClaimConflict("lease rejected while releasing claim")

    @contextlib.contextmanager
    def locked(self):
        # Git refs are the lock: pushes are atomic; do not serialise locally.
        yield


# ------------------------------------------------------------- manager

class ClaimManager:
    def __init__(self, store, *, ttl_seconds=DEFAULT_TTL_SECONDS, clock=None):
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self.store = store
        self.ttl_seconds = ttl_seconds
        self.clock = clock

    def _check_owner(self, claim, session_id, token):
        if claim is None:
            raise ClaimError("no claim for this assignment")
        if claim["session_id"] != session_id or not secrets.compare_digest(claim["token"], token or ""):
            raise ClaimError("stale owner: session or token does not match the active claim")

    def claim(self, assignment, *, session_id=None, holder, branch, base_sha="",
              files=(), pr_number=None, now=None):
        now = _now(self.clock) if now is None else float(now)
        session_id = session_id or f"session-{uuid.uuid4().hex[:16]}"
        record = {
            "assignment": assignment,
            "session_id": session_id,
            "holder": holder,
            "branch": branch,
            "pr_number": pr_number,
            "base_sha": base_sha,
            "files": sorted(set(files or ())),
            "claimed_at": now,
            "heartbeat_at": now,
            "expires_at": now + self.ttl_seconds,
            "token": secrets.token_hex(16),
            "status": "active",
        }
        # GitStore creates atomically; other stores serialise under lock.
        if isinstance(self.store, GitStore):
            existing = self.store.get(assignment)
            if existing and not _is_expired(existing, now) and existing["session_id"] != session_id:
                raise ClaimConflict(f"{assignment} is actively claimed by {existing['session_id']}")
            if existing and existing["session_id"] == session_id and not _is_expired(existing, now):
                return existing
            for other in self.store.all().values():
                if other["assignment"] != assignment and not _is_expired(other, now) and _overlap(record["files"], other["files"]):
                    raise ClaimConflict(f"file scope overlaps active claim {other['assignment']} by {other['session_id']}")
            if existing:
                # Reclaiming an expired claim: lease-update the existing ref.
                self.store.put(record, expect_sha=self._git_ls_remote(assignment))
            else:
                self.store.put(record, create_only=True)
            return record
        with self.store.locked():
            existing = self.store.get(assignment)
            if existing and not _is_expired(existing, now):
                if existing["session_id"] == session_id:
                    return existing
                raise ClaimConflict(f"{assignment} is actively claimed by {existing['session_id']}")
            for other in self.store.all().values():
                if other["assignment"] != assignment and not _is_expired(other, now) and _overlap(record["files"], other["files"]):
                    raise ClaimConflict(f"file scope overlaps active claim {other['assignment']} by {other['session_id']}")
            self.store.put(record)
            return record

    def heartbeat(self, assignment, *, session_id, token, now=None):
        now = _now(self.clock) if now is None else float(now)
        if isinstance(self.store, GitStore):
            existing = self.store.get(assignment)
            self._check_owner(existing, session_id, token)
            if _is_expired(existing, now):
                raise ClaimError("claim has expired; reclaim it before heartbeating")
            existing.update(heartbeat_at=now, expires_at=now + self.ttl_seconds)
            sha = self._git_ls_remote(assignment)
            self.store.put(existing, expect_sha=sha)
            return existing
        with self.store.locked():
            existing = self.store.get(assignment)
            self._check_owner(existing, session_id, token)
            if _is_expired(existing, now):
                raise ClaimError("claim has expired; reclaim it before heartbeating")
            existing.update(heartbeat_at=now, expires_at=now + self.ttl_seconds)
            self.store.put(existing)
            return existing

    def _git_ls_remote(self, assignment):
        proc = subprocess.run(["git", "ls-remote", self.store.remote, self.store._ref(assignment)],
                              capture_output=True, text=True)
        if not proc.stdout.strip():
            raise ClaimError("claim ref disappeared")
        return proc.stdout.split()[0]

    def release(self, assignment, *, session_id, token, now=None):
        if isinstance(self.store, GitStore):
            existing = self.store.get(assignment)
            self._check_owner(existing, session_id, token)
            self.store.delete(assignment)
            return True
        with self.store.locked():
            existing = self.store.get(assignment)
            self._check_owner(existing, session_id, token)
            self.store.delete(assignment)
            return True

    def transfer(self, assignment, *, session_id, token, to_session_id, to_holder, now=None):
        now = _now(self.clock) if now is None else float(now)
        if isinstance(self.store, GitStore):
            existing = self.store.get(assignment)
            self._check_owner(existing, session_id, token)
            if _is_expired(existing, now):
                raise ClaimError("cannot transfer an expired claim; reclaim it first")
            existing.update(session_id=to_session_id, holder=to_holder, heartbeat_at=now,
                             expires_at=now + self.ttl_seconds, token=secrets.token_hex(16))
            self.store.put(existing, expect_sha=self._git_ls_remote(assignment))
            return existing
        with self.store.locked():
            existing = self.store.get(assignment)
            self._check_owner(existing, session_id, token)
            if _is_expired(existing, now):
                raise ClaimError("cannot transfer an expired claim; reclaim it first")
            existing.update(session_id=to_session_id, holder=to_holder, heartbeat_at=now,
                             expires_at=now + self.ttl_seconds, token=secrets.token_hex(16))
            self.store.put(existing)
            return existing

    def get(self, assignment, *, now=None):
        return self.store.get(assignment)

    def active_assignments(self, *, now=None):
        now = _now(self.clock) if now is None else float(now)
        return {a for a, c in self.store.all().items() if not _is_expired(c, now)}

    def reconcile(self, *, published=(), known_branches=(), known_prs=(), now=None):
        """Release claims for published work; report orphans/duplicates.

        ``published``: assignment IDs whose return is on main.
        ``known_branches`` / ``known_prs``: iterables of branch names /
        PR numbers that still exist. A claim with neither its branch
        nor a PR, past heartbeat TTL, is reported (never silently
        deleted) so a human/agent can recover interrupted work.
        """
        now = _now(self.clock) if now is None else float(now)
        report = {"released_published": [], "orphans": [], "expired": [], "duplicates": []}
        published = set(published)
        branches, prs = set(known_branches), set(known_prs)
        seen_files = {}
        for assignment, claim in sorted(self.store.all().items()):
            if _is_expired(claim, now):
                report["expired"].append(assignment)
            if assignment in published:
                if not isinstance(self.store, GitStore):
                    self.store.delete(assignment)
                else:
                    self.store.delete(assignment)
                report["released_published"].append(assignment)
                continue
            if claim["branch"] not in branches and claim.get("pr_number") not in prs:
                report["orphans"].append(assignment)
            for f in claim.get("files", ()):
                if f in seen_files and seen_files[f] != assignment:
                    report["duplicates"].append((f, seen_files[f], assignment))
                seen_files.setdefault(f, assignment)
        return report


def _make_store(args):
    if args.backend == "memory":
        return MemoryStore()
    if args.backend == "git":
        return GitStore(args.remote)
    return FileStore(args.store_path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("file", "git", "memory"), default="file")
    parser.add_argument("--store-path", default=".local/claims.json")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--ttl-seconds", type=int, default=DEFAULT_TTL_SECONDS)
    commands = parser.add_subparsers(dest="mode", required=True)
    c = commands.add_parser("claim"); c.add_argument("assignment"); c.add_argument("--holder", required=True)
    c.add_argument("--branch", required=True); c.add_argument("--base-sha", default="")
    c.add_argument("--session-id"); c.add_argument("--file", dest="files", action="append", default=[])
    c.add_argument("--pr", type=int)
    h = commands.add_parser("heartbeat"); h.add_argument("assignment"); h.add_argument("--session-id", required=True); h.add_argument("--token", required=True)
    r = commands.add_parser("release"); r.add_argument("assignment"); r.add_argument("--session-id", required=True); r.add_argument("--token", required=True)
    t = commands.add_parser("transfer"); t.add_argument("assignment"); t.add_argument("--session-id", required=True); t.add_argument("--token", required=True)
    t.add_argument("--to-session-id", required=True); t.add_argument("--to-holder", required=True)
    commands.add_parser("list")
    s = commands.add_parser("show"); s.add_argument("assignment")
    rec = commands.add_parser("reconcile"); rec.add_argument("--published", action="append", default=[])
    args = parser.parse_args(argv)
    manager = ClaimManager(_make_store(args), ttl_seconds=args.ttl_seconds)
    try:
        if args.mode == "claim":
            print(json.dumps(manager.claim(args.assignment, session_id=args.session_id, holder=args.holder,
                                           branch=args.branch, base_sha=args.base_sha, files=args.files,
                                           pr_number=args.pr), indent=2, sort_keys=True))
        elif args.mode == "heartbeat":
            print(json.dumps(manager.heartbeat(args.assignment, session_id=args.session_id, token=args.token), indent=2, sort_keys=True))
        elif args.mode == "release":
            manager.release(args.assignment, session_id=args.session_id, token=args.token)
            print("released")
        elif args.mode == "transfer":
            print(json.dumps(manager.transfer(args.assignment, session_id=args.session_id, token=args.token,
                                             to_session_id=args.to_session_id, to_holder=args.to_holder), indent=2, sort_keys=True))
        elif args.mode == "list":
            print(json.dumps(manager.store.all(), indent=2, sort_keys=True))
        elif args.mode == "show":
            print(json.dumps(manager.get(args.assignment), indent=2, sort_keys=True))
        elif args.mode == "reconcile":
            print(json.dumps(manager.reconcile(published=args.published), indent=2, sort_keys=True))
    except ClaimError as exc:
        raise SystemExit(f"claim: {exc}") from exc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
