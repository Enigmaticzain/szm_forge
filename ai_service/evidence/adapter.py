"""Optional read-only REA inventory of authorized, owned local artifacts.

No installation or project discovery. REA_ENTRY is a trusted operator setting.
The original explicit cli_entry injection is for trusted callers only.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import stat
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

REA_VERSION = "7.1.0"
MAX_BYTES = 64 * 1024 * 1024
_ROOT = Path(__file__).resolve().parents[2]
# Additional mix-up checks on the reviewed tarball. Trust comes from verifying
# the complete archive before extracting it in a private tools directory.
_ENTRY = "bb35930aaac6a885f9c7dd94fcff7b54d9c3ec720bcb74da9da94682e2604e67"
_PACKAGE = "76779fee4932effd9569a4d715d135a7aed1500a47ecd880da2be2fd4c0f67bb"


def _outside_project(path: Path) -> bool:
    return not any(path.is_relative_to(root) for root in (_ROOT, Path.cwd()))


def trusted_node() -> Optional[str]:
    """Use the operator's system Node, refusing relative or project PATH hits."""
    node = shutil.which("node")
    if not node:
        return None
    path = Path(node)
    if not path.is_absolute() or not _outside_project(path) or "node_modules" in path.parts:
        return None
    resolved = path.resolve(strict=True)
    return str(resolved) if _outside_project(resolved) and "node_modules" not in resolved.parts else None


def _regular(path: Path, limit: int) -> os.stat_result:
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or not 0 < info.st_size <= limit or path.resolve(strict=True) != path
            or not os.access(path, os.R_OK)):
        raise ValueError("unsafe file")
    return info


def checked_artifact(path: str) -> tuple[Path, os.stat_result]:
    if (not path.strip() or path.startswith(("-", "//", "\\"))
            or any(ord(c) < 32 or c in "*?" for c in path) or ".." in Path(path).parts):
        raise ValueError("invalid artifact path")
    artifact = Path(path).absolute()
    return artifact, _regular(artifact, MAX_BYTES)


def _matches(path: Path, expected: str) -> bool:
    _regular(path, 128 * 1024)
    with path.open("rb") as source:
        return hashlib.sha256(source.read(128 * 1024)).hexdigest() == expected


def _identity(info: os.stat_result) -> tuple:
    return info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns, info.st_mtime_ns


@dataclass
class ReaResult:
    """Raw streams are private to the caller. Never put them in a report."""
    status: str
    stdout: str = field(default="", repr=False)
    stderr: str = field(default="", repr=False)
    returncode: Optional[int] = None
    reason: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.status == "success"

    @property
    def error_message(self) -> str:
        if self.status == "unavailable":
            return "REA CLI unavailable: trusted entry or runtime not found"
        if self.status == "timeout":
            return "REA CLI timed out: exceeded deadline"
        if self.status == "command_failure":
            return f"REA CLI command failed (exit={self.returncode})"
        if self.status == "invalid_input":
            return "Invalid input: expected a stable, readable local artifact within limits"
        return ""


class ReaAdapter:
    """Use a verified REA_ENTRY by default, or inject a trusted CLI explicitly."""

    def __init__(self, cli_entry: Optional[str] = None, timeout_seconds: float = 30.0):
        self._injected = cli_entry is not None
        self.cli_entry = cli_entry if self._injected else os.environ.get("REA_ENTRY", "")
        self.timeout_seconds = timeout_seconds

    def _verify_cli(self) -> bool:
        try:
            entry = Path(self.cli_entry)
            if not entry.is_absolute() or not _outside_project(entry):
                return False
            if self._injected:
                _regular(entry, MAX_BYTES)
                return True
            return (len(entry.parts) > 3 and entry.parts[-2:] == ("scripts", "rea.mjs")
                    and _matches(entry, _ENTRY)
                    and _matches(entry.parents[1] / "package.json", _PACKAGE))
        except (OSError, TypeError, ValueError, RuntimeError):
            return False

    def _run(self, artifact: Optional[Path]) -> ReaResult:
        try:
            node = trusted_node()
            if node and artifact and artifact.samefile(node):
                return ReaResult("invalid_input")
            if self._injected:
                # A missing Node is handled by the injected runner or the OS.
                # A discovered but unsafe PATH entry must never reach either.
                if node is None and shutil.which("node") is not None:
                    return ReaResult("unavailable")
                # Preserve the historical positional protocol for explicitly
                # trusted callers. Never allow ambient Node preload hooks.
                search = os.environ.get("NODE_PATH", "").split(os.pathsep)
                if (os.getenv("NODE_OPTIONS") or artifact is None
                        or any(not Path(p).is_absolute() or not _outside_project(Path(p).resolve())
                               for p in search if p)):
                    return ReaResult("unavailable")
                completed = subprocess.run(
                    ["node", self.cli_entry, "inspect-artifact", str(artifact)],
                    capture_output=True, text=True, timeout=self.timeout_seconds,
                )
            else:
                if not node:
                    return ReaResult("unavailable")
                with tempfile.TemporaryDirectory() as home:
                    package = Path(self.cli_entry).parents[1]
                    cmd = [node, "--permission", f"--allow-fs-read={package}",
                           f"--allow-fs-read={home}"]
                    if artifact is None:
                        cmd += [self.cli_entry, "--version"]
                    else:
                        cmd += [f"--allow-fs-read={artifact}", self.cli_entry,
                                "inspect-artifact", str(artifact), "--json"]
                    completed = subprocess.run(
                        cmd, capture_output=True, text=True, timeout=self.timeout_seconds,
                        cwd=home, env={"HOME": home, "USERPROFILE": home},
                        stdin=subprocess.DEVNULL,
                    )
        except subprocess.TimeoutExpired:
            return ReaResult("timeout", returncode=-1, reason="exceeded deadline")
        except FileNotFoundError:
            return ReaResult("unavailable")
        except (OSError, ValueError, RuntimeError):
            return ReaResult("command_failure", reason="could not run trusted CLI")
        status = "success" if completed.returncode == 0 else "command_failure"
        return ReaResult(status, completed.stdout or "", completed.stderr or "", completed.returncode)

    def inspect_artifact(self, path: str) -> ReaResult:
        """Inspect one stable regular file. Reject links, traversal and tool aliases."""
        if (not isinstance(path, str) or not path.strip()
                or not isinstance(self.timeout_seconds, (float, int))
                or not 0 < self.timeout_seconds <= 120):
            return ReaResult("invalid_input")
        if not self._verify_cli():
            return ReaResult("unavailable")
        try:
            artifact, before = checked_artifact(path)
            if artifact.samefile(self.cli_entry):
                return ReaResult("invalid_input")
        except (OSError, ValueError, RuntimeError):
            return ReaResult("invalid_input")

        result = self._run(artifact)
        try:
            unchanged = _identity(before) == _identity(_regular(artifact, MAX_BYTES))
        except (OSError, ValueError, RuntimeError):
            unchanged = False
        if not unchanged:
            # Discard the observation, but preserve evidence of the launch.
            return ReaResult("invalid_input", returncode=result.returncode, reason="artifact changed")
        return result


def rea_version() -> str:
    """Probe only the configured, pinned CLI, without inspecting an artifact."""
    adapter = ReaAdapter(timeout_seconds=10)
    if not adapter._verify_cli():
        return "unavailable"
    probe = adapter._run(None)
    if not probe.ok:
        return probe.status
    return REA_VERSION if probe.stdout.strip() == REA_VERSION else "version_mismatch"
