"""JWT authentication utilities for SZM Forge AI Service."""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from typing import Any, Dict, Optional

SECRET_KEY = os.getenv("SZM_JWT_SECRET") or secrets.token_urlsafe(32)
TOKEN_EXPIRE_SECONDS = int(os.getenv("SZM_JWT_EXPIRE", "86400"))  # 24h
_PASSWORD_ROUNDS = 600_000
_PASSWORD_PREFIX = f"pbkdf2_sha256${_PASSWORD_ROUNDS}$"

# ── In-memory user store (replace with DB in production) ──────────────────────
# { username: { "password_hash": str, "projects": [str] } }
_users: Dict[str, Dict[str, Any]] = {}


def _derive_password(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PASSWORD_ROUNDS)


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{_PASSWORD_PREFIX}{salt.hex()}${_derive_password(password, salt).hex()}"


def _verify_password(password: str, stored: str) -> bool:
    # Only the current in-memory format is valid. Never take a work factor from input.
    if not isinstance(stored, str) or not stored.startswith(_PASSWORD_PREFIX):
        return False
    match = re.fullmatch(r"([0-9a-f]{32})\$([0-9a-f]{64})", stored[len(_PASSWORD_PREFIX):])
    if not match:
        return False
    salt, digest = map(bytes.fromhex, match.groups())
    return hmac.compare_digest(_derive_password(password, salt), digest)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _sign(msg: str) -> str:
    return _b64url(hmac.new(SECRET_KEY.encode(), msg.encode(), hashlib.sha256).digest())


def create_token(username: str) -> str:
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url(json.dumps({"sub": username, "exp": int(time.time()) + TOKEN_EXPIRE_SECONDS}).encode())
    sig = _sign(f"{header}.{payload}")
    return f"{header}.{payload}.{sig}"


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def verify_token(token: str) -> Optional[str]:
    """Returns username if valid, else None."""
    try:
        header, payload, sig = token.split(".")
        header_data = json.loads(_b64url_decode(header))
        if header_data.get("alg") != "HS256":
            return None
        if not hmac.compare_digest(_sign(f"{header}.{payload}"), sig):
            return None
        data = json.loads(_b64url_decode(payload))
        if float(data.get("exp", 0)) < time.time():
            return None
        return data.get("sub")
    except Exception:
        return None


# ── User CRUD ──────────────────────────────────────────────────────────────────

def register_user(username: str, password: str) -> bool:
    """Returns False if username already taken."""
    if username in _users:
        return False
    # Another registration may have finished while the password was being derived.
    user = {"password_hash": _hash_password(password), "projects": []}
    return _users.setdefault(username, user) is user


def authenticate_user(username: str, password: str) -> bool:
    user = _users.get(username)
    if not user:
        return False
    return _verify_password(password, user["password_hash"])


def get_user_projects(username: str) -> list:
    return _users.get(username, {}).get("projects", [])


def add_user_project(username: str, project_name: str) -> bool:
    user = _users.get(username)
    if not user:
        return False
    if project_name not in user["projects"]:
        user["projects"].append(project_name)
    return True


def remove_user_project(username: str, project_name: str) -> bool:
    user = _users.get(username)
    if not user:
        return False
    user["projects"] = [p for p in user["projects"] if p != project_name]
    return True
