"""Persistent, fail-closed authentication utilities for SZM Forge.

The remote service stores salted password hashes and project names in SQLite.
The database defaults to the Forge data directory (or the user's XDG data
directory), never to a source-controlled file. ``SZM_AUTH_DB`` can select an
explicit database for a deployment or an isolated test. If ``SZM_JWT_SECRET``
is not supplied, a random 256-bit signing key is generated once and persisted
with owner-only permissions so sessions survive a service restart.
"""
import base64
import hashlib
import hmac
import json
import math
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

# Kept as a compatibility override for embedders that set this module value.
# Normal deployments use SZM_JWT_SECRET or the persistent random key below.
SECRET_KEY = os.getenv("SZM_JWT_SECRET")
TOKEN_EXPIRE_SECONDS = max(1, int(os.getenv("SZM_JWT_EXPIRE", "86400")))
_PASSWORD_ITERATIONS = 310_000


def _database_path() -> Path:
    configured = os.getenv("SZM_AUTH_DB")
    if configured:
        return Path(configured).expanduser()
    data_dir = os.getenv("SZM_FORGE_DATA_DIR")
    if data_dir:
        return Path(data_dir).expanduser() / "auth.sqlite3"
    xdg_data = os.getenv("XDG_DATA_HOME")
    base = Path(xdg_data).expanduser() if xdg_data else Path.home() / ".local" / "share"
    return base / "szm-forge" / "auth.sqlite3"


@contextmanager
def _connection():
    """Open a short-lived transaction; never leave credentials in memory."""
    path = _database_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    connection = sqlite3.connect(path, timeout=5)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA busy_timeout=5000")
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS users ("
            "username TEXT PRIMARY KEY, password_hash TEXT NOT NULL, "
            "projects TEXT NOT NULL DEFAULT '[]')"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS auth_secrets ("
            "key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    try:
        path.chmod(0o600)
    except OSError:
        # The operating system may not support POSIX modes (for example on a
        # network share). The service remains usable without claiming a mode
        # guarantee; no credentials are written to the repository.
        pass


def _configured_secret() -> Optional[str]:
    # Read the environment at call time so embedding applications can configure
    # it before the first request. SECRET_KEY remains an explicit override.
    return os.getenv("SZM_JWT_SECRET") or SECRET_KEY


def _signing_key() -> str:
    configured = _configured_secret()
    if configured:
        return configured
    with _connection() as connection:
        row = connection.execute(
            "SELECT value FROM auth_secrets WHERE key = 'jwt'"
        ).fetchone()
        if row:
            return str(row["value"])
        candidate = secrets.token_urlsafe(48)
        connection.execute(
            "INSERT OR IGNORE INTO auth_secrets(key, value) VALUES('jwt', ?)",
            (candidate,),
        )
        # A concurrent process may have won the insert; always use the stored
        # value rather than issuing a token with a different key.
        stored = connection.execute(
            "SELECT value FROM auth_secrets WHERE key = 'jwt'"
        ).fetchone()
        return str(stored["value"] if stored else candidate)


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _PASSWORD_ITERATIONS
    )
    return f"pbkdf2_sha256${_PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, expected_hex = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(expected_hex)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, int(iterations)
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _sign(message: str) -> str:
    return _b64url(hmac.new(_signing_key().encode(), message.encode(), hashlib.sha256).digest())


def create_token(username: str) -> str:
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64url(json.dumps({
        "sub": username,
        "exp": int(time.time()) + TOKEN_EXPIRE_SECONDS,
    }, separators=(",", ":")).encode())
    signature = _sign(f"{header}.{payload}")
    return f"{header}.{payload}.{signature}"


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def verify_token(token: str) -> Optional[str]:
    """Return a registered username only for a valid, unexpired token."""
    try:
        header, payload, signature = token.split(".")
        header_data = json.loads(_b64url_decode(header))
        if not isinstance(header_data, dict) or header_data.get("alg") != "HS256":
            return None
        if header_data.get("typ") not in (None, "JWT"):
            return None
        if not hmac.compare_digest(_sign(f"{header}.{payload}"), signature):
            return None
        data = json.loads(_b64url_decode(payload))
        if not isinstance(data, dict):
            return None
        username = data.get("sub")
        expires = data.get("exp")
        if not isinstance(username, str) or not username.strip():
            return None
        if isinstance(expires, bool) or not isinstance(expires, (int, float)):
            return None
        if not math.isfinite(float(expires)) or float(expires) <= time.time():
            return None
        with _connection() as connection:
            row = connection.execute(
                "SELECT username FROM users WHERE username = ?", (username,)
            ).fetchone()
        return str(row["username"]) if row else None
    except Exception:
        # Malformed tokens and unavailable/corrupt auth storage never produce
        # an authenticated identity.
        return None


def _projects(row: sqlite3.Row) -> list[str]:
    try:
        value = json.loads(row["projects"])
    except (TypeError, ValueError):
        return []
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def register_user(username: str, password: str) -> bool:
    """Persist a new user, returning False instead of replacing an account."""
    try:
        with _connection() as connection:
            connection.execute(
                "INSERT INTO users(username, password_hash, projects) VALUES(?, ?, '[]')",
                (username, _hash_password(password)),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def authenticate_user(username: str, password: str) -> bool:
    with _connection() as connection:
        row = connection.execute(
            "SELECT password_hash FROM users WHERE username = ?", (username,)
        ).fetchone()
    return bool(row and _verify_password(password, str(row["password_hash"])))


def get_user_projects(username: str) -> list[str]:
    with _connection() as connection:
        row = connection.execute(
            "SELECT projects FROM users WHERE username = ?", (username,)
        ).fetchone()
    return _projects(row) if row else []


def add_user_project(username: str, project_name: str) -> bool:
    with _connection() as connection:
        row = connection.execute(
            "SELECT projects FROM users WHERE username = ?", (username,)
        ).fetchone()
        if not row:
            return False
        projects = _projects(row)
        if project_name not in projects:
            projects.append(project_name)
            connection.execute(
                "UPDATE users SET projects = ? WHERE username = ?",
                (json.dumps(projects), username),
            )
    return True


def remove_user_project(username: str, project_name: str) -> bool:
    with _connection() as connection:
        row = connection.execute(
            "SELECT projects FROM users WHERE username = ?", (username,)
        ).fetchone()
        if not row:
            return False
        projects = [item for item in _projects(row) if item != project_name]
        connection.execute(
            "UPDATE users SET projects = ? WHERE username = ?",
            (json.dumps(projects), username),
        )
    return True
