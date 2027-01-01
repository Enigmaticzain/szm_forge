#!/usr/bin/env python3
"""Atomic shared ownership of SZM Forge assignments.

One coordination layer for the existing plan (``plan.py`` / ``dispatch.py``
/ ``returns.py`` / ``finish.py``). It is not a second planning system.

How it stays correct
--------------------
Every claim lives in ONE ledger document. Each change reads an exact ledger
revision, validates the request against that revision, and commits with a
compare-and-swap against the same revision. If anything changed in between,
the write is refused and the request is validated again from the start. One
swap therefore covers the assignment identity, overlapping write scopes and
every ownership transition, so a delayed heartbeat cannot undo a transfer
and two assignments cannot both reserve one file.

Stores
------
* ``GitStore`` (default) keeps the ledger at ``refs/claims/ledger`` on the
  calling repository's remote. The swap is ``git push --force-with-lease``
  with the exact expected commit, enforced by the server when it updates the
  ref. The ref is neither a branch nor a tag, so it starts no workflow.
* ``FileStore`` / ``MemoryStore`` are for isolated tests on one machine. They
  are only used when named explicitly. Nothing falls back to them.

Submissions
-----------
``returns.py stamp`` records a ready result with ``submit``. In the same swap
that proves live ownership, the ledger stores a receipt with the assignment,
branch, session, base and tested revision. Receipts hold no credential and
survive release, expiry and transfer, so a PR can be checked at any later
time. There is one per assignment. A later submission has to continue the
recorded revision or name it as replaced, so two agents cannot both submit.

The Forge production repository must be activated once by its owner
(``claims.py activate``). Until then claims are refused there. Temporary
remotes used in tests are initialised by their first claim.

Credentials
-----------
A claim is held with a random 256-bit token that never leaves the machine
that created it. The ledger stores a SHA-256 verifier bound to the
assignment and session. Commands read the token from a mode 0600 file inside
the repository's ``.git`` directory and never print it. A transfer exchanges
the receiver's verifier, not a secret. Anyone who can push to the repository
could still rewrite the ledger: GitHub write access is the security boundary
and the token stops stale and mistaken sessions inside it.

Exit codes: 0 done, 3 ownership conflict, 4 rejected request (stale owner,
expired, invalid), 5 coordination unavailable. Code 5 never means that
somebody owns the assignment, and never means that you do.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import hmac
import json
import os
from pathlib import Path
import posixpath
import random
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import uuid

DEFAULT_TTL_SECONDS = 3600
MAX_TTL_SECONDS = 7 * 24 * 3600
LEDGER_REF = "refs/claims/ledger"
LEDGER_FILE = "ledger.json"
SCHEMA = "szm-ownership/2"
JOURNAL_LIMIT = 256
MAX_LEDGER_BYTES = 8 * 1024 * 1024
PRODUCTION_REPOSITORY = "enigmaticzain/szm_forge"
# Another session may only take over once this share of the lease has passed
# beyond its expiry (at most two minutes), so a small clock difference between
# two machines cannot evict a live owner.
CLOCK_GRACE = 0.05
MAX_CLOCK_GRACE_SECONDS = 120.0

ASSIGNMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
SESSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:@/+-]{0,127}")
VERIFIER = re.compile(r"sha256:[0-9a-f]{64}")
OBJECT_ID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
# The only fields other agents see. Anything else is never printed.
PUBLIC_FIELDS = ("assignment", "session_id", "holder", "branch", "pr_number", "base_sha", "files",
                 "claimed_at", "heartbeat_at", "expires_at")
RECORD_FIELDS = frozenset(PUBLIC_FIELDS) | {"verifier"}
# Durable proof that the live owner submitted one tested revision. Copied into return.json.
RECEIPT_FIELDS = ("assignment", "session_id", "holder", "branch", "base", "tested", "receipt",
                  "recorded_at", "replaces")
COMMIT = re.compile(r"[0-9a-f]{40}")


# -------------------------------------------------------------- failures

class ClaimError(ValueError):
    """The request is invalid for the current ledger (stale owner, expired, ...)."""

    exit_code = 4


class ClaimConflict(ClaimError):
    """Another session really holds the assignment or part of its write scope."""

    exit_code = 3


class StoreError(ClaimError):
    """Coordination failed. Says nothing about who owns the assignment."""

    exit_code = 5


class StoreUnavailable(StoreError):
    """Network, timeout or server failure. ``uncertain`` marks a lost reply to a write."""

    def __init__(self, message, *, uncertain=False):
        super().__init__(message)
        self.uncertain = uncertain


class StoreAuthError(StoreError):
    """The remote did not accept these credentials."""


class StorePermissionError(StoreError):
    """The remote refuses this account or this ref by policy."""


class StoreConfigError(StoreError):
    """The remote cannot be resolved from the calling repository."""


class StoreCorrupt(StoreError):
    """The ledger cannot be read safely, so nothing is assumed to be free."""


class NotActivated(StoreError):
    """The production ledger has not been activated by the repository owner."""


class _Raced(Exception):
    """The ledger moved after it was read. Validate again from the new revision."""


# ------------------------------------------------------------ small helpers

def _now(clock):
    return float(clock()) if clock is not None else time.time()


def _is_expired(claim, now):
    return now >= claim["expires_at"]


def normalize_scope(value, root=None):
    """One repository path in canonical form.

    ``./src//a/`` and ``src\\a`` become ``src/a``. A glob reserves the folder
    above its first wildcard. Paths outside the repository are refused.
    """
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise ClaimError(f"Invalid write scope {value!r}. Use a path inside the repository.")
    text = value.strip().replace("\\", "/")
    if re.match(r"[A-Za-z]:/", text) or text.startswith("/"):
        try:
            text = Path(text).resolve().relative_to(Path(root).resolve()).as_posix()
        except (TypeError, ValueError):
            raise ClaimError(f"Write scope {value!r} is outside the repository") from None
    parts = []
    for part in text.split("/"):
        if any(mark in part for mark in "*?["):
            break
        parts.append(part)
    path = posixpath.normpath("/".join(parts) or ".")
    if path == ".." or path.startswith("../"):
        raise ClaimError(f"Write scope {value!r} is outside the repository")
    return path


def _same_path_key(path):
    # Two names that one supported file system would merge count as one file.
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", path).casefold())


def paths_overlap(left, right):
    """True when the paths are equal or one contains the other."""
    left, right = _same_path_key(left), _same_path_key(right)
    return (left == right or "." in (left, right)
            or left.startswith(right + "/") or right.startswith(left + "/"))


def _overlap(a_files, b_files):
    """First pair of overlapping paths, or None."""
    for left in a_files or ():
        for right in b_files or ():
            if paths_overlap(left, right):
                return left, right
    return None


def repository_scope(files, root):
    """Normalize paths and also reserve the real location behind a tracked symlink."""
    found = []
    for item in files:
        path = normalize_scope(item, root)
        found.append(path)
        if root is None:
            continue
        with contextlib.suppress(OSError, ValueError):
            real = (Path(root) / path).resolve().relative_to(Path(root).resolve()).as_posix()
            found.append(real)
    return sorted(set(found))


def verifier_for(assignment, session_id, token):
    """Public fingerprint of a private token, bound to one assignment and session."""
    text = "\0".join(("szm-ownership-token-v1", assignment, session_id, token))
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def public_view(claim):
    """The part of a claim that may be shown to other agents."""
    return None if claim is None else {key: copy.deepcopy(claim.get(key)) for key in PUBLIC_FIELDS}


def _empty():
    return {"schema": SCHEMA, "claims": {}, "receipts": {}, "journal": []}


def check_receipt(receipt, assignment):
    """Raise ValueError unless *receipt* has exactly the documented fields and types."""
    if not isinstance(receipt, dict) or set(receipt) != set(RECEIPT_FIELDS):
        raise ValueError(f"needs exactly {', '.join(RECEIPT_FIELDS)}")
    text = {key: value for key, value in receipt.items() if key not in ("recorded_at", "replaces")}
    if any(not isinstance(value, str) or not value.strip() or len(value) > 300 for value in text.values()):
        raise ValueError("has an empty or invalid field")
    if receipt["assignment"] != assignment or not ASSIGNMENT.fullmatch(assignment):
        raise ValueError(f"belongs to {receipt['assignment']}")
    if not SESSION.fullmatch(receipt["session_id"]) or not re.fullmatch(r"[0-9a-f]{32}", receipt["receipt"]):
        raise ValueError("has an invalid session or receipt ID")
    revisions = [receipt["base"], receipt["tested"]] + ([] if receipt["replaces"] is None else [receipt["replaces"]])
    if any(not isinstance(value, str) or not COMMIT.fullmatch(value) for value in revisions):
        raise ValueError("needs full commit IDs")
    if isinstance(receipt["recorded_at"], bool) or not isinstance(receipt["recorded_at"], int):
        raise ValueError("needs recorded_at in whole seconds")
    return receipt


def _check_state(state):
    """Refuse anything malformed. An unreadable ledger never reads as 'nothing is claimed'."""
    try:
        if set(state) != {"schema", "claims", "receipts", "journal"} or state["schema"] != SCHEMA:
            raise ValueError("unknown schema")
        if not isinstance(state["claims"], dict) or not isinstance(state["receipts"], dict) \
                or not isinstance(state["journal"], list):
            raise ValueError("wrong structure")
        for key, receipt in state["receipts"].items():
            check_receipt(receipt, key)
        for key, claim in state["claims"].items():
            if not isinstance(claim, dict) or set(claim) != RECORD_FIELDS or claim["assignment"] != key:
                raise ValueError(f"invalid record for {key!r}")
            if not ASSIGNMENT.fullmatch(key) or not SESSION.fullmatch(claim["session_id"]) \
                    or not VERIFIER.fullmatch(claim["verifier"]):
                raise ValueError(f"invalid identity for {key!r}")
            for name in ("claimed_at", "heartbeat_at", "expires_at"):
                if isinstance(claim[name], bool) or not isinstance(claim[name], (int, float)):
                    raise ValueError(f"invalid {name} for {key!r}")
            if not isinstance(claim["files"], list) or any(normalize_scope(f) != f for f in claim["files"]):
                raise ValueError(f"invalid scope for {key!r}")
        for item in state["journal"]:
            if not isinstance(item, dict) or not isinstance(item.get("op"), str):
                raise ValueError("invalid journal")
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        raise StoreCorrupt(f"The ownership ledger is not readable ({exc}). Nothing was changed. "
                           "Ask the repository owner to inspect it.") from exc
    return state


def _decode(raw):
    try:
        state = json.loads(raw)
    except ValueError as exc:
        raise StoreCorrupt("The ownership ledger is not valid JSON. Nothing was changed.") from exc
    return _check_state(state)


def _encode(state):
    raw = (json.dumps(state, indent=1, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")
    if len(raw) > MAX_LEDGER_BYTES:
        raise ClaimError("The ownership ledger is full. Reconcile finished claims first.")
    return raw


@contextlib.contextmanager
def _file_lock(path):
    """Exclusive lock between processes on one machine."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        if os.name == "nt":
            import msvcrt
            while True:
                with contextlib.suppress(OSError):
                    msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
                    break
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _replace_file(path, raw):
    """Atomically replace *path*. The new file is private to the current user."""
    fd, name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(raw)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(name)
        raise


# ---------------------------------------------------------------- stores
#
# read()                      -> (state, revision). A missing ledger has revision None.
# write(state, expected, note) commits only if the revision is still ``expected``,
#                              otherwise raises _Raced and changes nothing.

class _Store:
    shared = False
    #: True when claims need the owner's activation that has not happened yet.
    inactive = False

    def get(self, assignment):
        return self.read()[0]["claims"].get(assignment)

    def all(self):
        return self.read()[0]["claims"]


class MemoryStore(_Store):
    label = "memory (test only)"

    def __init__(self):
        self._lock = threading.Lock()
        self._raw, self._revision = None, None

    def read(self):
        with self._lock:
            return (_decode(self._raw) if self._raw else _empty()), self._revision

    def write(self, state, expected, note=""):
        raw = _encode(_check_state(state))
        with self._lock:
            if self._revision != expected:
                raise _Raced
            self._raw, self._revision = raw, (self._revision or 0) + 1


class FileStore(_Store):
    """A JSON file for isolated tests on one machine. Never coordinates two environments."""

    def __init__(self, path):
        self.path = Path(path)
        self.label = f"file {self.path} (test only, this machine)"

    def _bytes(self):
        try:
            return self.path.read_bytes()
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise StoreUnavailable(f"Cannot read {self.path}: {exc}") from exc

    def read(self):
        raw = self._bytes()
        if raw is None:
            return _empty(), None
        return _decode(raw), hashlib.sha256(raw).hexdigest()

    def write(self, state, expected, note=""):
        raw = _encode(_check_state(state))
        with _file_lock(self.path.with_name(self.path.name + ".lock")):
            current = self._bytes()
            if (None if current is None else hashlib.sha256(current).hexdigest()) != expected:
                raise _Raced
            _replace_file(self.path, raw)


# Failure text comes from Git with LC_ALL=C. Network signs are checked first because a
# proxy or gateway can answer 403 before GitHub has seen the request.
_NETWORK = re.compile(r"could not resolve|(?:failed to|couldn.t|unable to) connect|connection (?:refused|reset|timed out|closed)|timed out|"
                      r"network is unreachable|no route to host|connect tunnel|early eof|hung up|"
                      r"http(?:/\d)? 5\d\d|error: 5\d\d|\bssl\b|gnutls|temporary failure|empty reply", re.I)
_AUTH = re.compile(r"authentication failed|could not read (?:username|password)|terminal prompts disabled|"
                   r"invalid username|publickey|error: 401|http 401|host key verification failed", re.I)
_PERMISSION = re.compile(r"error: 403|http 403|permission to .* denied|write access|not authorized|"
                         r"access denied|permission denied|read-only|insufficient permission", re.I)
_CONFIG = re.compile(r"does not appear to be a git repository|repository .*not found|no such remote|"
                     r"not a git repository|unable to find remote helper|dubious ownership|"
                     r"does not exist|error: 404", re.I)
_RACE = re.compile(r"stale info|cannot lock ref|failed to update ref|reference already exists|"
                   r"incorrect old value|fetch first|non-fast-forward|\.lock'|failed to lock", re.I)


def _redact(text):
    """Remove credentials that Git may echo inside a URL."""
    text = re.sub(r"(\w+://)[^/@\s]+@", r"\1", text or "")
    return re.sub(r"\b(?:gh[a-z]_|github_pat_)\w+", "[redacted]", text)


def _remote_failure(text, remote, *, writing=False):
    detail = " ".join(_redact(text).split())[-300:] or "no detail from Git"
    if _NETWORK.search(text):
        return StoreUnavailable(f"Cannot reach the ownership remote {remote}: {detail}", uncertain=writing)
    if _AUTH.search(text):
        return StoreAuthError(f"The ownership remote {remote} rejected these credentials: {detail}")
    if _PERMISSION.search(text):
        return StorePermissionError(f"No permission to {'update' if writing else 'read'} "
                                    f"{LEDGER_REF} on {remote}: {detail}")
    if _CONFIG.search(text):
        return StoreConfigError(f"The ownership remote {remote} is missing or not accessible: {detail}")
    return StoreUnavailable(f"The ownership remote {remote} failed: {detail}", uncertain=writing)


def repository_of(url):
    """``owner/name`` for a github.com URL, else None."""
    match = re.fullmatch(r"(?:https?://|ssh://|git://)?(?:[^/@]+@)?(?:www\.|ssh\.)?github\.com(?::\d+)?[:/]+"
                         r"([^/]+/[^/]+?)(?:\.git)?/?", url.strip(), re.I)
    return match[1].lower() if match else None


def is_local(url):
    """True for a path or ``file://`` URL. Anything else is a server that other people may use."""
    return url.startswith("file://") or not re.match(r"[a-z][a-z0-9+.-]*::?|[^/]+:", url, re.I)


class GitStore(_Store):
    """The shared ledger on a Git remote.

    ``remote`` is a remote name in the calling repository, or a URL or path.
    A name is resolved in that repository before anything else happens, and
    every command runs there so its credentials, proxy and URL rules apply.
    Objects go to a temporary directory. No branch, index, working file or
    tracking ref of the calling repository changes.
    """

    shared = True

    def __init__(self, remote="origin", repo=None, *, timeout=60.0):
        self.name, self.timeout = str(remote), float(timeout)
        self.repo = self._find_repository(repo)
        self.fetch_url, self.push_url = self._resolve(self.name)
        self._refuse_local_copy()
        self.remote = _redact(self.fetch_url)
        self.label = f"{LEDGER_REF} on {self.remote}"
        self.production = PRODUCTION_REPOSITORY in {repository_of(self.fetch_url), repository_of(self.push_url)}
        # A proxy or alias URL can hide the production name, so every server needs activation.
        self.gated = self.production or not (is_local(self.fetch_url) and is_local(self.push_url))
        self._last = None

    # Setup -------------------------------------------------------------

    def _find_repository(self, repo):
        start = Path(repo) if repo is not None else Path.cwd()
        if not start.is_dir():
            raise StoreConfigError(f"{start} is not a directory")
        code, out, _ = self._git("rev-parse", "--absolute-git-dir", cwd=start)
        if code:
            return None
        code, top, _ = self._git("rev-parse", "--show-toplevel", cwd=start)
        return Path(out.strip() if code else top.strip())

    def _resolve(self, name):
        looks_like_address = "/" in name or "\\" in name or ":" in name
        if self.repo is not None:
            code, fetch, _ = self._git("remote", "get-url", "--", name)
            if not code:
                _, push, _ = self._git("remote", "get-url", "--push", "--", name)
                fetch, push = fetch.strip(), push.strip()
                if fetch != push and (repository_of(fetch) is None or repository_of(fetch) != repository_of(push)):
                    raise StoreConfigError(f"Remote {name!r} fetches from {_redact(fetch)} but pushes to "
                                           f"{_redact(push)}. Ownership needs one shared repository.")
                return fetch, push
        if looks_like_address or Path(name).is_dir():
            address = str(Path(name).resolve()) if Path(name).is_dir() else name
            return address, address
        where = f"in {self.repo}" if self.repo else "because this directory is not a Git repository"
        raise StoreConfigError(f"Cannot resolve the ownership remote {name!r} {where}. "
                               "Run inside a Forge checkout with that remote.")

    def _refuse_local_copy(self):
        """``git clone --shared PATH`` makes a colleague's checkout the origin. Its ledger is not the shared one."""
        if self.repo is None or not is_local(self.fetch_url) or self._git("remote", "get-url", "--", self.name)[0]:
            return
        source = self.repo / (self.fetch_url[7:] if self.fetch_url.startswith("file://") else self.fetch_url)
        if not source.is_dir() or self._git("rev-parse", "--is-bare-repository", cwd=source)[1].strip() != "false":
            return
        code, url, _ = self._git("remote", "get-url", "origin", cwd=source)
        if not code and not is_local(url.strip()):
            url = _redact(url.strip())
            raise StoreConfigError(f"Remote {self.name!r} is a local copy of {url}, so other agents cannot see claims "
                                   f"there. Run git remote set-url {self.name} {url}")

    # Git ---------------------------------------------------------------

    def _git(self, *args, cwd=None, data=None, objects=None):
        env = {k: v for k, v in os.environ.items()
               if k not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_NAMESPACE",
                            "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_COMMON_DIR"}}
        env.update(LC_ALL="C", GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never",
                   GIT_AUTHOR_NAME="SZM ownership", GIT_AUTHOR_EMAIL="ownership@szm-forge.invalid",
                   GIT_COMMITTER_NAME="SZM ownership", GIT_COMMITTER_EMAIL="ownership@szm-forge.invalid")
        if objects:
            env.update(objects)
        command = ["git", "-c", "gc.auto=0", "-c", "maintenance.auto=false", "-c", "core.hooksPath=" + os.devnull, *args]
        try:
            proc = subprocess.Popen(command, cwd=cwd or self.repo, env=env, stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        except OSError as exc:
            raise StoreConfigError(f"Git could not start: {exc}") from exc
        try:
            out, err = proc.communicate(data or b"", timeout=self.timeout)
        except BaseException as exc:
            # Also stop the transport helper, which would keep the pipes open.
            with contextlib.suppress(OSError):
                os.killpg(proc.pid, signal.SIGKILL) if hasattr(os, "killpg") else proc.kill()
            proc.communicate()
            if isinstance(exc, subprocess.TimeoutExpired):
                return 124, "", f"operation timed out after {self.timeout:g} s"
            raise
        return proc.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")

    def _untracked(self):
        """Keep Git from recording the push in the calling repository.

        Recent Git matches a URL to a configured remote and updates its tracking ref. With a
        mirror refspec that ref would point at a temporary object and break the repository.
        """
        if self.repo is None:
            return []
        names = self._git("remote")[1].split()
        return [part for name in names for part in ("-c", f"remote.{name}.fetch=^{LEDGER_REF.rpartition('/')[0]}/*")]

    @contextlib.contextmanager
    def _scratch(self):
        """Temporary object storage layered over the calling repository."""
        with tempfile.TemporaryDirectory(prefix="szm-ownership-", ignore_cleanup_errors=True) as folder:
            if self.repo is None:
                code, _, err = self._git("init", "-q", "--bare", folder, cwd=folder)
                if code:
                    raise StoreConfigError(f"Git could not prepare a temporary repository: {err.strip()}")
                yield lambda *args, **kw: self._git(*args, cwd=folder, **kw)
                return
            code, base, err = self._git("rev-parse", "--git-path", "objects")
            if code:
                raise StoreConfigError(f"Cannot use {self.repo}: {err.strip()}")
            base = str((self.repo / base.strip()).resolve())
            objects = {"GIT_OBJECT_DIRECTORY": folder,
                       "GIT_ALTERNATE_OBJECT_DIRECTORIES": base}
            yield lambda *args, **kw: self._git(*args, objects=objects, **kw)

    # Store -------------------------------------------------------------

    def _tip(self):
        code, out, err = self._git("ls-remote", "--", self.fetch_url, LEDGER_REF, cwd=self.repo or Path.cwd())
        if code:
            raise _remote_failure(err, self.remote)
        rows = [line.split("\t") for line in out.splitlines() if line.endswith("\t" + LEDGER_REF)]
        if rows and not OBJECT_ID.fullmatch(rows[0][0]):
            raise StoreCorrupt(f"Unexpected answer from {self.remote}")
        return rows[0][0] if rows else None

    def read(self):
        for attempt in range(6):
            tip = self._tip()
            self.inactive = tip is None and self.gated
            if tip is None:
                return _empty(), None
            if self._last and self._last[0] == tip:
                return _decode(self._last[1]), tip
            with self._scratch() as git:
                code, _, err = git("-c", "fetch.negotiationAlgorithm=noop", "-c", "protocol.version=2",
                                   "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--no-filter",
                                   "--no-recurse-submodules", "--refmap=", "--", self.fetch_url, tip)
                if code:
                    # A concurrent writer may already have replaced this revision.
                    if re.search(r"not our ref|unadvertised object|couldn't find remote ref|remote ref does not exist",
                                 err, re.I):
                        time.sleep(random.uniform(0, 0.05 * (attempt + 1)))
                        continue
                    raise _remote_failure(err, self.remote)
                code, raw, err = git("cat-file", "blob", f"{tip}:{LEDGER_FILE}")
                if code:
                    raise StoreCorrupt(f"{LEDGER_REF} on {self.remote} has no {LEDGER_FILE}. Nothing was changed.")
            state = _decode(raw)
            self._last = (tip, raw)
            return state, tip
        raise StoreUnavailable(f"{self.label} kept changing while it was read. Try again.")

    def write(self, state, expected, note="", *, activate=False):
        raw = _encode(_check_state(state))
        if expected is None and self.gated and not activate:
            raise NotActivated(f"Shared ownership is not activated on {self.remote}. No claim was recorded. "
                               "The repository owner enables it once with scripts/claims.py activate. "
                               "Local storage is not a substitute.")
        with self._scratch() as git:
            def make(*args, data=None):
                code, out, err = git(*args, data=data)
                if code:
                    raise StoreConfigError(f"Git could not prepare the ledger: {_redact(err).strip()[-300:]}")
                return out.strip()

            blob = make("hash-object", "-w", "--stdin", data=raw)
            tree = make("mktree", data=f"100644 blob {blob}\t{LEDGER_FILE}\n".encode())
            # A snapshot without a parent keeps every read at one commit however old the ledger is.
            commit = make("commit-tree", "--no-gpg-sign", tree, data=(note or "ownership").encode())
            code, out, err = git(*self._untracked(), "push", "--porcelain", "--no-verify", "--no-follow-tags", "--no-signed",
                                 "--recurse-submodules=no", f"--force-with-lease={LEDGER_REF}:{expected or ''}",
                                 "--", self.push_url, f"{commit}:{LEDGER_REF}")
        status = next((line for line in out.splitlines() if f":{LEDGER_REF}\t" in line), "")
        if not code and status[:1] in {" ", "+", "*", "="}:
            self._last = (commit, raw.decode())
            return
        if status.startswith("!"):
            reason = status.split("\t")[-1]
            if _RACE.search(reason) or _RACE.search(err):
                raise _Raced
            if re.search(r"declined|denied|deny|protected|prohibited|hidden ref|violation|refus|permission|"
                         r"not allowed|read-only", reason + " " + err, re.I):
                raise StorePermissionError(f"{self.remote} does not allow updates to {LEDGER_REF}: "
                                           f"{' '.join(_redact(reason).split())}. No claim was recorded.")
        raise _remote_failure("\n".join((err, status)), self.remote, writing=True)

    def diagnose(self):
        """Read-only readiness check. The push is a dry run and changes nothing on the remote."""
        report = {"remote": self.remote, "ref": LEDGER_REF, "production": self.production,
                  "needs_activation": self.gated}
        state, tip = self.read()
        report.update(reachable=True, ledger=tip or "not initialised",
                      claims=len(state["claims"]), activated=tip is not None)
        with self._scratch() as git:
            _, tree, _ = git("mktree", data=b"")
            _, commit, _ = git("commit-tree", tree.strip(), data=b"dry run")
            code, _, err = git("push", "--dry-run", "--porcelain", "--no-verify",
                               f"--force-with-lease={LEDGER_REF}:{tip or ''}", "--",
                               self.push_url, f"{commit.strip()}:{LEDGER_REF}")
        report["push_authorized"] = not code
        if code:
            report["push_problem"] = str(_remote_failure(err, self.remote, writing=True))
        report["note"] = ("A dry run proves access and authentication. Server policy for the ref is only "
                          "proven by the first real write.")
        return report


# ----------------------------------------------------------- credentials

class MemoryKeyring:
    """Private tokens for this process only."""

    path = None

    def __init__(self):
        self._items, self._lock = {}, threading.Lock()

    @contextlib.contextmanager
    def _open(self, *, write=False):
        with self._lock:
            yield self._items

    @staticmethod
    def _key(assignment, session_id):
        return f"{assignment}|{session_id}"

    def get(self, assignment, session_id):
        with self._open() as items:
            return items.get(self._key(assignment, session_id))

    def put(self, assignment, session_id, token):
        with self._open(write=True) as items:
            items[self._key(assignment, session_id)] = token

    def drop(self, assignment, session_id):
        with self._open(write=True) as items:
            items.pop(self._key(assignment, session_id), None)

    def sessions(self, assignment):
        with self._open() as items:
            return [key.split("|", 1)[1] for key in items if key.startswith(assignment + "|")]


class FileKeyring(MemoryKeyring):
    """Private tokens in one file readable only by the current user."""

    def __init__(self, path):
        self.path = Path(path)

    @contextlib.contextmanager
    def _open(self, *, write=False):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with _file_lock(self.path.with_name(self.path.name + ".lock")):
            items = {}
            if self.path.exists():
                if os.name != "nt" and self.path.stat().st_mode & 0o077:
                    os.chmod(self.path, 0o600)
                try:
                    items = json.loads(self.path.read_bytes())
                    if not isinstance(items, dict):
                        raise ValueError
                except ValueError as exc:
                    raise StoreConfigError(f"Ownership credentials at {self.path} are damaged. Keep the file, "
                                           "let the claim expire and claim again.") from exc
            yield items
            if write:
                _replace_file(self.path, (json.dumps(items, indent=1, sort_keys=True) + "\n").encode())


def default_keyring(repo=None):
    """``.git/szm-ownership/credentials.json``, shared by worktrees and impossible to commit."""
    configured = os.environ.get("SZM_OWNERSHIP_CREDENTIALS")
    if configured:
        return FileKeyring(configured)
    start = Path(repo) if repo else Path.cwd()
    proc = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=start, capture_output=True, text=True)
    if proc.returncode:
        raise StoreConfigError("Run inside a Forge checkout, or set SZM_OWNERSHIP_CREDENTIALS to a private file")
    return FileKeyring((start / proc.stdout.strip()).resolve() / "szm-ownership" / "credentials.json")


# --------------------------------------------------------------- manager

class ClaimManager:
    def __init__(self, store, *, ttl_seconds=DEFAULT_TTL_SECONDS, clock=None, keyring=None,
                 clock_grace=0.0, wait_seconds=180.0, attempts=4):
        if not 0 < ttl_seconds <= MAX_TTL_SECONDS:
            raise ValueError(f"ttl_seconds must be positive and at most {MAX_TTL_SECONDS}")
        self.store, self.ttl_seconds, self.clock = store, ttl_seconds, clock
        self.keyring = keyring if keyring is not None else MemoryKeyring()
        self.clock_grace, self.wait_seconds, self.attempts = clock_grace, wait_seconds, attempts

    # Core --------------------------------------------------------------

    def _transact(self, kind, assignment, session_id, now, change, *, part="claims"):
        """Read, validate and commit against one revision until it holds or is refused.

        ``change(claims)`` edits the claims of the revision just read and returns the
        result, or raises. Returning ``(result, False)`` means there is nothing to write.
        With ``part="receipts"`` it gets the whole ledger and the result is a receipt.
        """
        op = uuid.uuid4().hex
        deadline = time.monotonic() + self.wait_seconds
        failures = rounds = 0
        uncertain = False
        while True:
            try:
                state, revision = self.store.read()
                applied = next((row for row in state["journal"] if row["op"] == op), None)
                if applied:
                    # The write landed although its reply was lost.
                    return copy.deepcopy(state[part].get(assignment))
                result, dirty = change(state["claims"] if part == "claims" else state)
                if not dirty:
                    return result
                state["journal"] = (state["journal"] + [
                    {"op": op, "kind": kind, "assignment": assignment, "session_id": session_id, "at": now}
                ])[-JOURNAL_LIMIT:]
                self.store.write(state, revision, f"{kind} {assignment}\n\noperation: {op}\n")
                return copy.deepcopy(result)
            except _Raced:
                rounds += 1
                if time.monotonic() > deadline:
                    raise StoreUnavailable(
                        f"The ledger was too busy for {self.wait_seconds:g} s. {kind} {assignment} was not "
                        "recorded. Try again.") from None
            except StoreUnavailable as exc:
                failures += 1
                uncertain = uncertain or exc.uncertain
                if failures >= self.attempts or time.monotonic() > deadline:
                    if uncertain:
                        raise StoreUnavailable(
                            f"{exc} The result of {kind} {assignment} is unknown. Do not start work. Repeat the "
                            f"same command with --session-id {session_id} to find out.", uncertain=True) from exc
                    raise
            except StoreCorrupt:
                raise
            except StoreError as exc:
                if uncertain:
                    raise StoreUnavailable(f"{exc} An earlier reply was lost, so the result of {kind} "
                                           f"{assignment} is unknown.", uncertain=True) from exc
                raise
            time.sleep(random.uniform(0, min(2.0, 0.04 * 2 ** min(rounds + 2 * failures, 6))))

    def _takeover_at(self, claim):
        lease = max(0.0, claim["expires_at"] - claim["heartbeat_at"])
        return claim["expires_at"] + min(MAX_CLOCK_GRACE_SECONDS, lease * self.clock_grace)

    def _is_active(self, claim, now):
        return now < self._takeover_at(claim)

    def _describe(self, claim):
        until = time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime(self._takeover_at(claim)))
        return f"{claim['holder']} (session {claim['session_id']}, branch {claim['branch']}, until {until})"

    def _owns(self, claim, session_id, token):
        return bool(token) and claim["session_id"] == session_id and hmac.compare_digest(
            claim["verifier"], verifier_for(claim["assignment"], session_id, token))

    def _check_owner(self, claim, session_id, token):
        if claim is None:
            raise ClaimError("no claim for this assignment")
        if not self._owns(claim, session_id, token):
            raise ClaimError(f"stale owner: {claim['assignment']} is now held by {self._describe(claim)}. "
                             "Stop work on it and preserve your branch.")

    def _token(self, assignment, session_id, token):
        return token if token is not None else self.keyring.get(assignment, session_id)

    @staticmethod
    def _identity(assignment, session_id):
        if not isinstance(assignment, str) or not ASSIGNMENT.fullmatch(assignment):
            raise ClaimError(f"Invalid assignment {assignment!r}")
        if not isinstance(session_id, str) or not SESSION.fullmatch(session_id):
            raise ClaimError(f"Invalid session {session_id!r}")

    @staticmethod
    def _text(name, value, *, required=True):
        if not isinstance(value, str) or (required and not value.strip()) or len(value) > 300 \
                or any(unicodedata.category(c).startswith("C") for c in value):
            raise ClaimError(f"Invalid {name}")
        return value.strip()

    # Transitions -------------------------------------------------------

    def claim(self, assignment, *, session_id=None, holder, branch, base_sha="", files=(),
              pr_number=None, exclusive_with=(), token=None, now=None):
        """Reserve an assignment and its write scope in one step.

        ``exclusive_with`` names assignments that must not be active, for example every
        worker of the batch when its integration starts. Repeating the call with the same
        session returns the existing claim, and adds any new files to its scope.
        The returned copy carries the private ``token``. The ledger never does.
        """
        now = _now(self.clock) if now is None else float(now)
        session_id = session_id or f"session-{uuid.uuid4().hex}"
        self._identity(assignment, session_id)
        if isinstance(files, str):
            raise ClaimError("files must be a list of paths")
        scope = sorted({normalize_scope(f) for f in files or ()})
        details = {"holder": self._text("holder", holder), "branch": self._text("branch", branch),
                   "base_sha": self._text("base_sha", base_sha, required=False), "pr_number": pr_number}
        if pr_number is not None and (isinstance(pr_number, bool) or not isinstance(pr_number, int) or pr_number < 1):
            raise ClaimError("Invalid pr_number")
        known = self._token(assignment, session_id, token)
        secret = known or secrets.token_urlsafe(32)
        if not known:
            # Saved before the first write so an interrupted claim can be resumed.
            self.keyring.put(assignment, session_id, secret)

        def change(claims):
            existing = claims.get(assignment)
            mine = existing is not None and self._owns(existing, session_id, secret)
            if existing is not None and not mine and self._is_active(existing, now):
                raise ClaimConflict(f"{assignment} is actively claimed by {self._describe(existing)}")
            keep = mine and not _is_expired(existing, now)
            if mine and (existing["branch"] != branch or existing["base_sha"] != base_sha):
                raise ClaimConflict(f"Resume {assignment} on {existing['branch']} at {existing['base_sha']}")
            wanted = sorted(set(scope) | set(existing["files"])) if keep else scope
            if keep and wanted == existing["files"]:
                return existing, False
            for key, other in sorted(claims.items()):
                if key == assignment or not self._is_active(other, now):
                    continue
                if key in exclusive_with:
                    raise ClaimConflict(f"{assignment} cannot start while {key} is held by {self._describe(other)}")
                hit = _overlap(wanted, other["files"])
                if hit:
                    raise ClaimConflict(f"{hit[0]} overlaps {hit[1]} reserved for {key} by {self._describe(other)}")
            claims[assignment] = dict(
                existing if keep else details, assignment=assignment, session_id=session_id, files=wanted,
                verifier=verifier_for(assignment, session_id, secret),
                claimed_at=existing["claimed_at"] if keep else now, heartbeat_at=now,
                expires_at=max(now + self.ttl_seconds, existing["expires_at"] if keep else 0))
            return claims[assignment], True

        try:
            record = self._transact("claim", assignment, session_id, now, change)
        except StoreUnavailable:
            raise
        except ClaimError:
            if not known:
                self.keyring.drop(assignment, session_id)
            raise
        if record is None or not self._owns(record, session_id, secret):
            raise ClaimError(f"{assignment} changed owner while the claim was being confirmed")
        return dict(record, token=secret)

    def _owned(self, kind, assignment, session_id, token, now, change):
        """Run one transition that only the verified live owner may make."""
        self._identity(assignment, session_id)
        secret = self._token(assignment, session_id, token)

        def checked(claims):
            self._check_owner(claims.get(assignment), session_id, secret)
            return change(claims, claims[assignment]), True

        return self._transact(kind, assignment, session_id, now, checked), secret

    def heartbeat(self, assignment, *, session_id, token=None, now=None):
        now = _now(self.clock) if now is None else float(now)

        def change(_, claim):
            if _is_expired(claim, now):
                raise ClaimError("claim has expired; reclaim it before heartbeating")
            claim.update(heartbeat_at=max(now, claim["heartbeat_at"]),
                         expires_at=max(now + self.ttl_seconds, claim["expires_at"]))
            return claim

        record, secret = self._owned("heartbeat", assignment, session_id, token, now, change)
        if record is None or not self._owns(record, session_id, secret):
            raise ClaimError(f"stale owner: {assignment} changed owner during the heartbeat")
        return dict(record, token=secret)

    def release(self, assignment, *, session_id, token=None, now=None):
        now = _now(self.clock) if now is None else float(now)
        self._owned("release", assignment, session_id, token, now, lambda claims, _: claims.pop(assignment))
        self.keyring.drop(assignment, session_id)
        return True

    def submit(self, assignment, *, session_id, branch, base, tested, continues, replaces=None,
               token=None, now=None):
        """Record that the live owner submits *tested* as ready. Returns the durable receipt.

        Ownership, branch and any earlier submission are checked against the same ledger
        revision that receives the receipt. ``continues(sha)`` says whether *tested* contains
        an earlier submitted revision. Other work is only superseded when ``replaces`` names it.
        """
        now = _now(self.clock) if now is None else float(now)
        self._identity(assignment, session_id)
        secret = self._token(assignment, session_id, token)
        receipt_id = uuid.uuid4().hex

        def change(state):
            claim = state["claims"].get(assignment)
            self._check_owner(claim, session_id, secret)
            if _is_expired(claim, now):
                raise ClaimError(f"your claim on {assignment} has expired. Claim it again before submitting")
            if claim["branch"] != branch:
                raise ClaimError(f"{assignment} is claimed for branch {claim['branch']}, not {branch}. Submit from the "
                                 "claimed branch, or release it and claim it for this one")
            if claim["base_sha"] and claim["base_sha"] != base:
                raise ClaimConflict(f"Replay {assignment} on claimed base {claim['base_sha']}")
            prior = state["receipts"].get(assignment)
            wanted = {"assignment": assignment, "session_id": session_id, "holder": claim["holder"],
                      "branch": branch, "base": base, "tested": tested}
            if prior and all(prior[key] == value for key, value in wanted.items()):
                return prior, False
            if prior and prior["tested"] != replaces and not continues(prior["tested"]):
                raise ClaimConflict(
                    f"{assignment} was already submitted by {prior['holder']} from branch {prior['branch']} at "
                    f"{prior['tested']}. Fetch and continue that history. To discard it on purpose, stamp with "
                    f"--replaces {prior['tested']}")
            state["receipts"][assignment] = check_receipt(
                dict(wanted, receipt=receipt_id, recorded_at=int(now), replaces=prior["tested"] if prior else None),
                assignment)
            return state["receipts"][assignment], True

        record = self._transact("submit", assignment, session_id, now, change, part="receipts")
        if not record or record["session_id"] != session_id or record["tested"] != tested:
            raise ClaimError(f"stale owner: {assignment} was submitted by another session during this stamp")
        return record

    def receipts(self):
        """Latest recorded submission of every assignment. Contains no credential."""
        return copy.deepcopy(self.store.read()[0]["receipts"])

    def prepare(self, assignment, *, session_id=None):
        """Create the receiving side of a transfer. Only the verifier may be shared."""
        session_id = session_id or f"session-{uuid.uuid4().hex}"
        self._identity(assignment, session_id)
        token = self.keyring.get(assignment, session_id) or secrets.token_urlsafe(32)
        self.keyring.put(assignment, session_id, token)
        return {"assignment": assignment, "session_id": session_id,
                "verifier": verifier_for(assignment, session_id, token)}

    def transfer(self, assignment, *, session_id, token=None, to_session_id, to_holder,
                 to_verifier=None, to_branch=None, now=None):
        """Hand the claim to another session without a gap.

        A receiver on another machine runs ``prepare`` and sends its verifier. Without a
        verifier the new token is created here, for a receiver in this process only.
        """
        now = _now(self.clock) if now is None else float(now)
        self._identity(assignment, to_session_id)
        holder = self._text("holder", to_holder)
        if to_session_id == session_id:
            raise ClaimError("Transfer needs a different session")
        fresh = None
        if to_verifier is None:
            fresh = secrets.token_urlsafe(32)
            to_verifier = verifier_for(assignment, to_session_id, fresh)
        if not isinstance(to_verifier, str) or not VERIFIER.fullmatch(to_verifier):
            raise ClaimError("Invalid verifier. Use the output of claims.py prepare from the receiver.")

        def change(_, claim):
            if _is_expired(claim, now):
                raise ClaimError("cannot transfer an expired claim; reclaim it first")
            claim.update(session_id=to_session_id, holder=holder, verifier=to_verifier, heartbeat_at=now,
                         expires_at=now + self.ttl_seconds,
                         branch=self._text("branch", to_branch) if to_branch else claim["branch"])
            return claim

        record, _ = self._owned("transfer", assignment, session_id, token, now, change)
        self.keyring.drop(assignment, session_id)
        if fresh:
            self.keyring.put(assignment, to_session_id, fresh)
            return dict(record or {}, token=fresh)
        return record

    # Reading -----------------------------------------------------------

    def get(self, assignment, *, now=None):
        return public_view(self.store.get(assignment))

    def public(self):
        return {key: public_view(claim) for key, claim in sorted(self.store.all().items())}

    def active_claims(self, *, now=None):
        """Public details of every live claim, by assignment."""
        now = _now(self.clock) if now is None else float(now)
        return {key: public_view(claim) for key, claim in sorted(self.store.all().items())
                if self._is_active(claim, now)}

    def active_assignments(self, *, now=None):
        return set(self.active_claims(now=now))

    def held_here(self, assignment):
        """Session on this machine that owns the live claim, else None."""
        claim = self.store.get(assignment)
        if claim is None or not self._is_active(claim, _now(self.clock)):
            return None
        wanted = os.environ.get("SZM_OWNERSHIP_SESSION")
        session = claim["session_id"]
        if wanted and wanted != session:
            return None
        return session if self._owns(claim, session, self.keyring.get(assignment, session)) else None

    def retire(self, evidence):
        """Atomically retire only the submitted sessions after verified receipt on main."""
        now = _now(self.clock)

        def change(state):
            retired = []
            for key, row in evidence.items():
                receipt = row["ownership"]
                if state["receipts"].get(key) != receipt:
                    raise ClaimConflict(f"Changed submission for {key}")
                claim = state["claims"].get(key)
                if claim is None:
                    continue
                if (claim["session_id"] != receipt["session_id"] or claim["branch"] != receipt["branch"]
                        or (self._is_active(claim, now) and not self._owns(
                            claim, claim["session_id"], self.keyring.get(key, claim["session_id"])))):
                    raise ClaimConflict(f"Preserve changed or active claim for {key}")
                retired.append(key)
            for key in retired:
                del state["claims"][key]
            return retired, bool(retired)

        self._transact("reconcile", ",".join(sorted(evidence)), "reconcile", now, change, part="receipts")
        for key, row in evidence.items():
            self.keyring.drop(key, row["ownership"]["session_id"])

    def reconcile(self, *, published=(), known_branches=(), known_prs=(), now=None):
        """Close claims for published work. Report, but never delete, anything else.

        The caller must have verified that ``published`` returns are on main.
        """
        now = _now(self.clock) if now is None else float(now)
        published, branches, prs = set(published), set(known_branches), set(known_prs)

        def change(claims):
            report = {"released_published": [], "orphans": [], "expired": [], "duplicates": []}
            for assignment, claim in sorted(claims.items()):
                if not self._is_active(claim, now):
                    report["expired"].append(assignment)
                if assignment in published:
                    report["released_published"].append(assignment)
                    del claims[assignment]
                elif claim["branch"] not in branches and claim["pr_number"] not in prs:
                    report["orphans"].append(assignment)
            rest = sorted(claims.items())
            for index, (left, claim) in enumerate(rest):
                for right, other in rest[index + 1:]:
                    hit = _overlap(claim["files"], other["files"])
                    if hit:
                        report["duplicates"].append((hit[0], left, right))
            change.report = report
            return report, bool(report["released_published"])

        self._transact("reconcile", ",".join(sorted(published)) or "none", "reconcile", now, change)
        for assignment in change.report["released_published"]:
            for session in self.keyring.sessions(assignment):
                self.keyring.drop(assignment, session)
        return change.report


# ------------------------------------------------------------ integration

def open_manager(repo=None, *, backend=None, remote=None, store_path=None,
                 ttl_seconds=DEFAULT_TTL_SECONDS, keyring=None):
    """The one way that Forge tools reach ownership. Shared Git unless a test says otherwise."""
    backend = backend or os.environ.get("SZM_OWNERSHIP_BACKEND") or "git"
    if backend == "git":
        store = GitStore(remote or os.environ.get("SZM_OWNERSHIP_REMOTE") or "origin", repo)
    elif backend == "file":
        path = store_path or os.environ.get("SZM_OWNERSHIP_FILE")
        if not path:
            raise StoreConfigError("The file backend is for isolated tests and needs an explicit path "
                                   "(--store-path or SZM_OWNERSHIP_FILE)")
        store = FileStore(path)
    else:
        raise StoreConfigError(f"Unknown ownership backend {backend!r}. Use git, or file for isolated tests.")
    if keyring is None:
        try:
            keyring = default_keyring()
        except StoreConfigError:
            if repo is None:
                raise
            keyring = default_keyring(repo)
    return ClaimManager(store, ttl_seconds=ttl_seconds, clock_grace=CLOCK_GRACE, keyring=keyring)


def notice(store):
    """What a caller has to know about the store, or an empty string."""
    if not store.shared:
        return f"Ownership uses {store.label}. Other environments cannot see it."
    if store.inactive:
        return (f"Ownership is not activated on {store.remote}. No assignment may start, resume or be submitted "
                "as ready there. Open PRs and local files are not a substitute. The repository owner enables it "
                "with scripts/claims.py activate.")
    return ""


def _planned_terms(assignment):
    """Scope and exclusions from the single plan. Unknown IDs have none."""
    if __package__:
        from . import plan
    else:
        import plan
    return plan.claim_terms(assignment)


def _published(assignments):
    """IDs whose ready return is on origin/main in this checkout."""
    if __package__:
        from . import returns
    else:
        import returns
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode:
        raise StoreConfigError("Run inside a Forge checkout with origin/main")
    try:
        blobs = returns.main_blobs(Path(top.stdout.strip()), [returns.path(key) for key in assignments])
        for key, raw in zip(assignments, blobs):
            if raw is None:
                raise ValueError(f"{key} has no return on origin/main")
            returns.validate(returns.parse(raw), key, ready=True)
    except ValueError as exc:
        raise ClaimError(f"Not released. {exc}") from exc
    return list(assignments)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Reserve, keep, hand over and close SZM Forge assignments.",
                                     epilog="Exit codes: 3 conflict, 4 rejected request, 5 coordination unavailable.")
    parser.add_argument("--backend", choices=("git", "file"), help="git is shared and the default. "
                        "file is for isolated tests and needs --store-path")
    parser.add_argument("--store-path")
    parser.add_argument("--remote", help="Remote name in this repository, or a URL. Default origin")
    parser.add_argument("--ttl-seconds", type=int, default=DEFAULT_TTL_SECONDS)
    commands = parser.add_subparsers(dest="mode", required=True)

    def command(name, text, *, session=None):
        cmd = commands.add_parser(name, help=text)
        if session is not None:
            cmd.add_argument("assignment")
            cmd.add_argument("--session-id", default=os.environ.get("SZM_OWNERSHIP_SESSION"),
                             help="Printed by claim. SZM_OWNERSHIP_SESSION sets the default")
        cmd.set_defaults(needs_session=bool(session))
        return cmd

    c = command("claim", "Reserve an assignment and its write scope", session=False)
    c.add_argument("--holder", required=True)
    c.add_argument("--branch", required=True)
    c.add_argument("--base-sha", default="")
    c.add_argument("--file", dest="files", action="append", default=[],
                   help="Owned file or folder. Repeat as needed. Default: the scope in the brief")
    c.add_argument("--pr", type=int)
    command("heartbeat", "Extend your claim before it expires", session=True)
    command("release", "Give up your claim", session=True)
    command("prepare", "Receiver of a transfer: create a local credential and print its public verifier",
            session=False)
    t = command("transfer", "Hand your claim to a prepared session", session=True)
    t.add_argument("--to-session-id", required=True)
    t.add_argument("--to-holder", required=True)
    t.add_argument("--to-verifier", required=True, help="Public verifier printed by the receiver's prepare")
    t.add_argument("--to-branch")
    command("list", "Show every claim without credentials")
    s = commands.add_parser("show", help="Show one claim without credentials")
    s.add_argument("assignment")
    command("receipts", "Show the recorded submission of every assignment")
    rec = command("reconcile", "Close claims whose return is on origin/main and report the rest")
    rec.add_argument("--published", action="append", default=[])
    command("doctor", "Check the shared remote without changing it")
    a = command("activate", "Repository owner only. Create the production ledger once")
    a.add_argument("--authorized-by", required=True, help="Name of the repository owner who authorized this")
    args = parser.parse_args(argv)

    def show(value):
        print(json.dumps(value, indent=2, sort_keys=True))

    try:
        if getattr(args, "needs_session", False) and not args.session_id:
            raise ClaimError("Give --session-id as printed by claim, or set SZM_OWNERSHIP_SESSION")
        manager = open_manager(backend=args.backend, remote=args.remote, store_path=args.store_path,
                               ttl_seconds=args.ttl_seconds)
        store = manager.store
        if not store.shared:
            print(notice(store), file=sys.stderr)
        if args.mode == "claim":
            if store.shared and re.fullmatch(r"(?:1[4-9]|[2-9]\d|\d{3,})B?\.\d{3}", args.assignment):
                raise ClaimError("Use plan.py --launch for issued work. Annual work requires its protected dispatcher.")
            planned, exclusive = _planned_terms(args.assignment)
            root = getattr(store, "repo", None)
            files = repository_scope(args.files or planned, root)
            if not files:
                print("No --file given and no brief for this ID. Only the ID is reserved, not any file.",
                      file=sys.stderr)
            files.append(f"docs/reports/{args.assignment}")
            record = manager.claim(args.assignment, session_id=args.session_id, holder=args.holder,
                                   branch=args.branch, base_sha=args.base_sha, files=files, pr_number=args.pr,
                                   exclusive_with=exclusive)
            show(dict(public_view(record), credentials=str(manager.keyring.path)))
            prior = manager.receipts().get(args.assignment)
            if prior:
                print(f"{args.assignment} was already submitted from branch {prior['branch']} at {prior['tested']}. "
                      "Continue that history. A separate copy cannot be submitted.", file=sys.stderr)
        elif args.mode == "heartbeat":
            show(public_view(manager.heartbeat(args.assignment, session_id=args.session_id)))
        elif args.mode == "release":
            manager.release(args.assignment, session_id=args.session_id)
            print("released")
        elif args.mode == "prepare":
            show(manager.prepare(args.assignment, session_id=args.session_id))
        elif args.mode == "transfer":
            show(public_view(manager.transfer(args.assignment, session_id=args.session_id,
                                              to_session_id=args.to_session_id, to_holder=args.to_holder,
                                              to_verifier=args.to_verifier, to_branch=args.to_branch)))
        elif args.mode == "list":
            show(manager.public())
        elif args.mode == "receipts":
            show(manager.receipts())
        elif args.mode == "show":
            show(manager.get(args.assignment))
        elif args.mode == "reconcile":
            if store.shared and any(re.fullmatch(r"(?:1[4-9]|[2-9]\d|\d{3,})B?\.\d{3}", key)
                                    for key in args.published):
                raise ClaimError("Reconcile received assignments with finish.py NUMBER --closeout HEAD")
            show(manager.reconcile(published=_published(args.published)))
        elif args.mode == "doctor":
            show(store.diagnose() if store.shared else {"store": store.label, "production": False})
        elif args.mode == "activate":
            if not store.shared:
                raise StoreConfigError("Only a shared Git remote can be activated")
            manager._text("--authorized-by", args.authorized_by)
            _, tip = store.read()
            if tip is not None:
                print(f"Already active: {store.label} at {tip}")
            else:
                try:
                    store.write(_empty(), None, f"activate\n\nauthorized by: {args.authorized_by}\n", activate=True)
                except _Raced:
                    raise ClaimError("Another session activated the ledger first. Run doctor.") from None
                print(f"Activated {store.label}")
        if store.shared and store.inactive and args.mode in {"list", "show", "receipts", "reconcile"}:
            print(notice(store), file=sys.stderr)
    except ClaimError as exc:
        kind = ("conflict" if isinstance(exc, ClaimConflict) else
                "coordination unavailable" if isinstance(exc, StoreError) else "rejected")
        print(f"claim: {kind}: {exc}", file=sys.stderr)
        return exc.exit_code
    return 0


if __name__ == "__main__":
    # Tests and tools import this file as scripts.claims or claims. Running it directly must not
    # create a second copy of the exception types when plan.py imports it again.
    sys.modules.setdefault("claims", sys.modules["__main__"])
    sys.exit(main())
