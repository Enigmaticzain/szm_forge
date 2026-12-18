#!/usr/bin/env python3
"""Read-only identity verification for an installed SZM Forge package.

Job 10.023 (BUILD-DIFF). The native InstallLayout resolver prefers an
exe-adjacent ui directory and then ../share/szm_forge/ui on Linux.
Legacy packages have a frontend-specific dist directory. Verify the
installed layout with no user overrides and compare the shipped bytes with
an independently declared build digest. No package code runs here.

Helper mode: ``--print-declared-digest DIST_DIR`` prints the
sha256-tree-v1 digest of a checkout dist directory (the value the CI hook
declares) and exits without reading any package.

Inputs (the four contract arguments):

``--candidate-sha``       full 40-hex SHA of the build the caller expects.
``--package``             package archive to inspect (.tar.gz, .tar, .zip,
                          or a type-2 .AppImage when ``unsquashfs`` exists).
``--declared-ui-digest``  sha256-tree-v1 digest of the served frontend the
                          build record declares (computed from the checkout
                          dist by the CI hook, never from the package).
``--extract-dir``         scratch directory the package is unpacked into
                          (must be absent or empty; the tool only writes
                          here and never modifies the package).

Optional: ``--manifest`` (explicit manifest file), ``--build-id`` (expected
build id from the build record), ``--json`` (machine-readable report).

The manifest (schema ``szm-forge-workshop-identity/v1``) travels inside the
package at ``identity/manifest.json`` and carries the candidate SHA, the
build id and the declared digest of the served frontend.  The executable
must embed the same build id as the ``SZM_BUILD_ID=<value>`` marker.  All
comparisons must hold; anything missing is reported as ``incomplete`` and
fails closed so an unavailable dependency stays visible in the verdict.

Exit codes: 0 verified · 1 mismatch · 2 invalid input · 3 incomplete.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path
from typing import Any, Iterable, Optional

MANIFEST_SCHEMA = "szm-forge-workshop-identity/v1"
MANIFEST_RELATIVE = Path("identity") / "manifest.json"
TREE_DIGEST_ALGORITHM = "sha256-tree-v1"
BUILD_ID_MARKER = b"SZM_BUILD_ID="
APPIMAGE_MAGIC = b"hsqs"  # little-endian "sqsh"
APPIMAGE_MAGIC_SCAN = 8 * 1024 * 1024  # squashfs starts near the front
SUPPORTED_EXE_NAMES = ("SZM_Forge",)
FRONTEND_TOKENS = ("new ui", "webui")

EXIT_VERIFIED = 0
EXIT_MISMATCH = 1
EXIT_INVALID = 2
EXIT_INCOMPLETE = 3

_SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_PRINTABLE_RUN_RE = re.compile(rb"[\x20-\x7e]{4,}")


class InvalidInput(Exception):
    """Bad caller arguments or unsafe archive content (exit 2)."""


class Incomplete(Exception):
    """A required dependency or measurement is unavailable (exit 3)."""


# ── small readers ────────────────────────────────────────────────────────────


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def tree_digest(root: Path) -> tuple[str, int, int]:
    """sha256-tree-v1: sha256 over ``relpath\\0file_sha256\\0`` records,
    ordered by ascending POSIX relative path (a total order, independent of
    directory-traversal order)."""
    records: list[tuple[str, str, int]] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in filenames:
            path = Path(dirpath) / name
            records.append(
                (
                    path.relative_to(root).as_posix(),
                    sha256_file(path),
                    path.stat().st_size,
                )
            )
    records.sort(key=lambda record: record[0])
    digest = hashlib.sha256()
    for rel, file_digest, _size in records:
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(file_digest.encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest(), len(records), sum(r[2] for r in records)


def _safe_member_name(name: str) -> str:
    if not name or name.startswith("/") or name.startswith("\\"):
        raise InvalidInput(f"unsafe archive member path: {name!r}")
    if re.match(r"^[A-Za-z]:", name):  # windows drive letters
        raise InvalidInput(f"unsafe archive member path: {name!r}")
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise InvalidInput(f"archive member escapes extraction root: {name!r}")
    return "/".join(parts)


def _link_target_ok(member_dir: Path, linkname: str, dest_root: Path) -> bool:
    if linkname.startswith("/") or re.match(r"^[A-Za-z]:", linkname):
        return False
    resolved = os.path.normpath(os.path.join(member_dir, linkname))
    root = os.path.realpath(dest_root)
    target = os.path.realpath(os.path.join(dest_root, resolved))
    return target == root or target.startswith(root + os.sep)


# ── package format detection and extraction ──────────────────────────────────


def detect_format(package: Path) -> str:
    with package.open("rb") as handle:
        head = handle.read(512)
    if head[:2] == b"\x1f\x8b":
        return "tar.gz"
    if head[:4] == b"PK\x03\x04":
        return "zip"
    if head[:262][257:262] == b"ustar":
        return "tar"
    if head[:4] == b"\x7fELF":
        with package.open("rb") as handle:
            window = handle.read(APPIMAGE_MAGIC_SCAN)
        if APPIMAGE_MAGIC in window:
            return "appimage"
    return "unsupported"


def _extract_tar(package: Path, dest: Path) -> None:
    with tarfile.open(package, "r:*") as archive:
        members = archive.getmembers()
        for member in members:
            rel = _safe_member_name(member.name)
            target = dest / rel
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                source = archive.extractfile(member)
                if source is None:
                    raise InvalidInput(f"unreadable archive member: {member.name}")
                with source, target.open("wb") as out:
                    shutil.copyfileobj(source, out)
                os.chmod(target, member.mode & 0o777 or 0o644)
            elif member.issym() or member.islnk():
                member_dir = target.parent
                if not _link_target_ok(member_dir, member.linkname, dest):
                    raise InvalidInput(
                        f"archive link escapes extraction root: {member.name} "
                        f"-> {member.linkname}"
                    )
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists() or target.is_symlink():
                    target.unlink()
                if member.issym():
                    os.symlink(member.linkname, target)
                else:  # hard link: copy content, keep inside root
                    source = dest / _safe_member_name(member.linkname)
                    if not source.is_file():
                        raise InvalidInput(
                            f"hard link target missing: {member.linkname}"
                        )
                    shutil.copyfile(source, target)
            else:
                raise InvalidInput(
                    f"unsupported archive member type for {member.name!r} "
                    f"(mode {member.mode})"
                )


def _extract_zip(package: Path, dest: Path) -> None:
    with zipfile.ZipFile(package) as archive:
        for info in archive.infolist():
            rel = _safe_member_name(info.filename)
            target = dest / rel
            unix_mode = (info.external_attr >> 16) & 0o170000
            if info.is_dir() or rel.endswith("/"):
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            if unix_mode == 0o120000:  # symlink member
                linkname = archive.read(info).decode("utf-8", "replace")
                if not _link_target_ok(target.parent, linkname, dest):
                    raise InvalidInput(
                        f"zip link escapes extraction root: {info.filename} "
                        f"-> {linkname}"
                    )
                if target.exists() or target.is_symlink():
                    target.unlink()
                os.symlink(linkname, target)
                continue
            with archive.open(info) as source, target.open("wb") as out:
                shutil.copyfileobj(source, out)
            mode = (info.external_attr >> 16) & 0o777
            os.chmod(target, mode or 0o644)


def _extract_appimage(package: Path, dest: Path, report: dict[str, Any]) -> None:
    unsquashfs = shutil.which("unsquashfs")
    if not unsquashfs:
        report["fallbacks"].append(
            "unsquashfs unavailable: AppImage not extracted; fallback run = "
            "whole-package sha256 only (recorded under package.sha256)"
        )
        raise Incomplete(
            "unsupported package format here: type-2 AppImage requires "
            "unsquashfs for read-only extraction; no extractor ran"
        )
    with package.open("rb") as handle:
        window = handle.read(APPIMAGE_MAGIC_SCAN)
    offset = window.find(APPIMAGE_MAGIC)
    if offset < 0:
        raise Incomplete("AppImage squashfs payload not found in first 8 MiB")
    proc = subprocess.run(
        [unsquashfs, "-quiet", "-o", str(offset), "-d", str(dest), str(package)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        report["fallbacks"].append(
            f"unsquashfs failed (exit {proc.returncode}): "
            f"{(proc.stderr or proc.stdout).strip()[:300]}"
        )
        raise Incomplete("AppImage extraction failed; served content unreadable")


def extract_package(
    package: Path, fmt: str, dest: Path, report: dict[str, Any]
) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    if fmt == "tar.gz" or fmt == "tar":
        _extract_tar(package, dest)
    elif fmt == "zip":
        _extract_zip(package, dest)
    elif fmt == "appimage":
        _extract_appimage(package, dest, report)
    else:
        report["fallbacks"].append(
            "package magic not recognized: no extraction ran; fallback run = "
            "whole-package sha256 only (recorded under package.sha256)"
        )
        raise Incomplete(
            f"unsupported package format (magic not recognized); "
            f"no extraction ran; fallback = package sha256 only"
        )


# ── installed content discovery ──────────────────────────────────────────────


def find_executable(root: Path) -> Path:
    hits: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        depth = Path(dirpath).relative_to(root).parts
        if len(depth) >= 6:
            dirnames.clear()
            continue
        for name in filenames:
            if name in SUPPORTED_EXE_NAMES:
                hits.append(Path(dirpath) / name)
    if not hits:
        raise Incomplete("no SZM_Forge executable found in the extracted package")
    if len(hits) > 1:
        rels = ", ".join(sorted(h.relative_to(root).as_posix() for h in hits))
        raise Incomplete(f"ambiguous executable candidates: {rels}")
    return hits[0]


def _frontend_token(candidate: str) -> Optional[str]:
    """Return the frontend token when *candidate* is a path to that frontend."""
    for token in FRONTEND_TOKENS:
        start = 0
        while True:
            index = candidate.find(token, start)
            if index < 0:
                break
            prev_ok = index == 0 or candidate[index - 1] == "/"
            end = index + len(token)
            next_ok = end == len(candidate) or candidate[end] == "/"
            if prev_ok and next_ok:
                return token
            start = index + 1
    return None


def embedded_frontends(exe: Path) -> tuple[Optional[str], list[str]]:
    """Which frontend(s) the compiled executable is wired to serve."""
    data = exe.read_bytes()
    strings = [
        m.group().decode("ascii", "replace")
        for m in _PRINTABLE_RUN_RE.finditer(data)
    ]
    tokens: set[str] = set()
    examples: list[str] = []
    for text in strings:
        token = _frontend_token(text)
        if token:
            tokens.add(token)
            if text not in examples:
                examples.append(text)
    if not tokens:
        raise Incomplete(
            "executable embeds no frontend path (expected SZM_REACT_UI_PATH "
            "like '<checkout>/new ui'); cannot prove which frontend it serves"
        )
    if len(tokens) > 1:
        raise Incomplete(
            "executable embeds more than one frontend path: "
            + ", ".join(sorted(tokens))
            + f" (candidates: {examples[:5]})"
        )
    return next(iter(tokens)), examples[:5]


def find_served_root(root: Path, token: str) -> tuple[Path, str]:
    """Locate the packaged ``dist`` the token maps to (one match only)."""
    suffix = f"{token}/dist"
    hits: list[Path] = []
    appimage_hits: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        depth = Path(dirpath).relative_to(root).parts
        if len(depth) >= 6:
            dirnames.clear()
            continue
        if "index.html" not in filenames:
            continue
        rel = Path(dirpath).relative_to(root).as_posix()
        if rel.endswith(suffix):
            hits.append(Path(dirpath))
        elif (
            token == "new ui"
            and rel.endswith("usr/share/szm_forge/ui")
        ):
            appimage_hits.append(Path(dirpath))
    if len(hits) == 1:
        return hits[0], "bundle"
    if len(hits) > 1:
        rels = ", ".join(sorted(h.relative_to(root).as_posix() for h in hits))
        raise Incomplete(f"ambiguous served frontend directories: {rels}")
    if len(appimage_hits) == 1:
        return appimage_hits[0], "appimage-ui-dir"
    if len(appimage_hits) > 1:
        rels = ", ".join(
            sorted(h.relative_to(root).as_posix() for h in appimage_hits)
        )
        raise Incomplete(f"ambiguous AppImage ui directories: {rels}")
    raise Incomplete(
        f"packaged frontend bytes for '{token}' not found "
        f"(expected a directory ending in '{suffix}' with index.html)"
    )


def find_manifest(root: Path, explicit: Optional[Path]) -> Path:
    if explicit is not None:
        if not explicit.is_file():
            raise InvalidInput(f"manifest not found: {explicit}")
        return explicit
    hits: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        depth = Path(dirpath).relative_to(root).parts
        if len(depth) >= 6:
            dirnames.clear()
            continue
        if "manifest.json" in filenames and Path(dirpath).name == "identity":
            hits.append(Path(dirpath) / "manifest.json")
    if not hits:
        raise Incomplete(
            "identity manifest unavailable: no identity/manifest.json inside "
            "the package (CI hook proposal writes it at build time)"
        )
    if len(hits) > 1:
        rels = ", ".join(sorted(h.relative_to(root).as_posix() for h in hits))
        raise Incomplete(f"ambiguous identity manifests: {rels}")
    return hits[0]


def load_manifest(path: Path) -> dict[str, Any]:
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise Incomplete(f"identity manifest unreadable: {exc}") from exc
    if not isinstance(manifest, dict):
        raise Incomplete("identity manifest is not a JSON object")
    if manifest.get("schema") != MANIFEST_SCHEMA:
        raise Incomplete(
            f"unsupported manifest schema: {manifest.get('schema')!r} "
            f"(expected {MANIFEST_SCHEMA!r})"
        )
    for field in ("candidate_sha", "build_id", "served_ui"):
        if field not in manifest:
            raise Incomplete(f"identity manifest missing field: {field}")
    served = manifest["served_ui"]
    if not isinstance(served, dict):
        raise Incomplete("identity manifest served_ui is not an object")
    for field in ("path", "algorithm", "digest"):
        if field not in served:
            raise Incomplete(f"identity manifest served_ui missing: {field}")
    if not _SHA40_RE.match(str(manifest["candidate_sha"])):
        raise Incomplete(
            "identity manifest candidate_sha is not a 40-hex SHA"
        )
    if not _SHA256_RE.match(str(served["digest"])):
        raise Incomplete("identity manifest served_ui.digest is not sha256 hex")
    if not str(manifest["build_id"]).strip():
        raise Incomplete("identity manifest build_id is empty")
    return manifest


def embedded_build_id(exe: Path) -> str:
    data = exe.read_bytes()
    values: set[str] = set()
    start = 0
    while True:
        index = data.find(BUILD_ID_MARKER, start)
        if index < 0:
            break
        raw = data[index + len(BUILD_ID_MARKER):]
        end = len(raw)
        for stop in (b"\x00", b"\n", b"\r", b" "):
            cut = raw.find(stop)
            if 0 <= cut < end:
                end = cut
        value = raw[:end].decode("ascii", "replace").strip()
        if value:
            values.add(value)
        start = index + 1
    if not values:
        raise Incomplete(
            "executable carries no SZM_BUILD_ID marker; build id cannot be "
            "proved (see docs/reports/10.023 CI hook proposal)"
        )
    if len(values) > 1:
        raise Incomplete(
            f"executable embeds conflicting build ids: {sorted(values)!r}"
        )
    return next(iter(values))


# ── verification ─────────────────────────────────────────────────────────────


def _compare(
    comparisons: list[dict[str, Any]],
    reasons: list[str],
    name: str,
    expected: Any,
    actual: Any,
) -> None:
    ok = expected == actual
    comparisons.append(
        {"name": name, "expected": expected, "actual": actual, "ok": ok}
    )
    if not ok:
        reasons.append(f"{name}: expected {expected!r}, observed {actual!r}")


def verify(args: argparse.Namespace, report: dict[str, Any]) -> int:
    package = Path(args.package).expanduser().resolve()
    if not package.is_file():
        raise InvalidInput(f"package not found: {package}")
    extract_dir = Path(args.extract_dir).expanduser().resolve()
    if extract_dir.exists():
        if not extract_dir.is_dir():
            raise InvalidInput(f"extract path is not a directory: {extract_dir}")
        if any(extract_dir.iterdir()):
            raise InvalidInput(
                f"extract directory must be absent or empty: {extract_dir}"
            )
    if not _SHA40_RE.match(args.candidate_sha.lower()):
        raise InvalidInput(
            "--candidate-sha must be a full 40-hex commit SHA"
        )
    if not _SHA256_RE.match(args.declared_ui_digest.lower()):
        raise InvalidInput(
            "--declared-ui-digest must be 64 lowercase hex characters"
        )

    candidate_sha = args.candidate_sha.lower()
    declared_digest = args.declared_ui_digest.lower()
    report["candidate_sha"] = candidate_sha
    report["package"] = {
        "path": str(package),
        "sha256": sha256_file(package),
        "bytes": package.stat().st_size,
    }
    report["extract_dir"] = str(extract_dir)

    fmt = detect_format(package)
    report["package"]["format"] = fmt
    # raises Incomplete for unrecognized magic; nothing is extracted then
    extract_package(package, fmt, extract_dir, report)

    executable = find_executable(extract_dir)
    if b"SZM_UI_LAYOUT=installed-v1" in executable.read_bytes():
        # Mirror ResolveUiBundle with no env/config override. A dashboard
        # or a stale checkout/dist must never become the measured Workshop.
        token, examples = "new ui", ["SZM_UI_LAYOUT=installed-v1"]
        served_root = executable.parent / "ui"
        layout = "exe-adjacent"
        if not (served_root / "index.html").is_file():
            served_root = executable.parent.parent / "share" / "szm_forge" / "ui"
            layout = "installed-share"
        if (not served_root.resolve().is_relative_to(extract_dir.resolve())
                or not (served_root / "index.html").is_file()):
            raise Incomplete("Missing installed Workshop UI for the native resolver")
    else:
        token, examples = embedded_frontends(executable)
        served_root, layout = find_served_root(extract_dir, token)
    measured_digest, file_count, total_bytes = tree_digest(served_root)
    served_in_package = served_root.relative_to(extract_dir).as_posix()

    report["executable"] = {
        "path": executable.relative_to(extract_dir).as_posix(),
        "frontend": token,
        "embedded_frontend_strings": examples,
        "build_id": None,
    }
    report["served_ui"] = {
        "path": None,
        "package_path": served_in_package,
        "layout": layout,
        "algorithm": TREE_DIGEST_ALGORITHM,
        "measured_digest": measured_digest,
        "declared_digest": declared_digest,
        "file_count": file_count,
        "total_bytes": total_bytes,
    }

    manifest_path = find_manifest(extract_dir, args.manifest)
    manifest = load_manifest(manifest_path)
    manifest_root = manifest_path.parent.parent
    build_id = embedded_build_id(executable)
    try:
        served_rel = served_root.relative_to(manifest_root).as_posix()
    except ValueError:
        served_rel = os.path.relpath(served_root, manifest_root).replace(
            os.sep, "/"
        )

    report["executable"]["build_id"] = build_id
    report["served_ui"]["path"] = served_rel
    report["manifest"] = {
        "source": manifest_path.relative_to(extract_dir).as_posix(),
        "candidate_sha": manifest["candidate_sha"],
        "build_id": manifest["build_id"],
        "served_ui": manifest["served_ui"],
    }

    served = manifest["served_ui"]
    if served["algorithm"] != TREE_DIGEST_ALGORITHM:
        raise Incomplete(
            f"unsupported manifest digest algorithm: {served['algorithm']!r}"
        )

    comparisons: list[dict[str, Any]] = []
    reasons: list[str] = []
    _compare(
        comparisons, reasons,
        "candidate_sha_matches_manifest",
        candidate_sha, manifest["candidate_sha"],
    )
    _compare(
        comparisons, reasons,
        "served_path_matches_manifest",
        served["path"], served_rel,
    )
    _compare(
        comparisons, reasons,
        "served_digest_matches_manifest",
        served["digest"], measured_digest,
    )
    _compare(
        comparisons, reasons,
        "served_digest_matches_declared",
        declared_digest, measured_digest,
    )
    _compare(
        comparisons, reasons,
        "manifest_digest_matches_declared",
        declared_digest, served["digest"],
    )
    _compare(
        comparisons, reasons,
        "build_id_matches_manifest",
        manifest["build_id"], build_id,
    )
    if args.build_id is not None:
        _compare(
            comparisons, reasons,
            "build_id_matches_expected",
            args.build_id, build_id,
        )

    if layout in {"exe-adjacent", "installed-share"}:
        _compare(comparisons, reasons, "installed_binary_matches_commit", candidate_sha, build_id)

    report["comparisons"] = comparisons
    report["reasons"] = reasons
    if reasons:
        report["verdict"] = "mismatch"
        report["exit_code"] = EXIT_MISMATCH
        return EXIT_MISMATCH
    report["verdict"] = "verified"
    report["exit_code"] = EXIT_VERIFIED
    return EXIT_VERIFIED


def new_report() -> dict[str, Any]:
    return {
        "job": "10.023",
        "verdict": "incomplete",
        "exit_code": EXIT_INCOMPLETE,
        "candidate_sha": None,
        "package": None,
        "extract_dir": None,
        "executable": None,
        "served_ui": None,
        "manifest": None,
        "comparisons": [],
        "reasons": [],
        "fallbacks": [],
        "incomplete": [],
        "limitations": [
            "static read-only inspection; the package is never executed",
            "runtime config.ThemePath overrides are not observable statically",
        ],
    }


def _human(report: dict[str, Any]) -> str:
    lines = [f"VERDICT: {report['verdict']} (exit {report['exit_code']})"]
    package = report.get("package") or {}
    if package:
        lines.append(
            f"package: {package.get('format')} sha256={package.get('sha256')} "
            f"bytes={package.get('bytes')}"
        )
    executable = report.get("executable") or {}
    if executable:
        lines.append(
            f"executable: {executable.get('path')} "
            f"frontend={executable.get('frontend')!r} "
            f"build_id={executable.get('build_id')!r}"
        )
    served = report.get("served_ui") or {}
    if served:
        lines.append(
            f"served_ui: {served.get('path')} layout={served.get('layout')} "
            f"measured={served.get('measured_digest')} "
            f"declared={served.get('declared_digest')} "
            f"files={served.get('file_count')} bytes={served.get('total_bytes')}"
        )
    manifest = report.get("manifest") or {}
    if manifest:
        lines.append(
            f"manifest: {manifest.get('source')} "
            f"candidate_sha={manifest.get('candidate_sha')} "
            f"build_id={manifest.get('build_id')!r}"
        )
    for entry in report.get("comparisons") or []:
        mark = "ok" if entry["ok"] else "FAIL"
        lines.append(
            f"  [{mark}] {entry['name']}: expected={entry['expected']!r} "
            f"observed={entry['actual']!r}"
        )
    for reason in report.get("reasons") or []:
        lines.append(f"reason: {reason}")
    for fallback in report.get("fallbacks") or []:
        lines.append(f"fallback: {fallback}")
    for note in report.get("incomplete") or []:
        lines.append(f"incomplete: {note}")
    for note in report.get("limitations") or []:
        lines.append(f"limitation: {note}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="verify_workshop_identity.py",
        description=(
            "Read-only: prove which frontend an installed SZM Forge package "
            "serves and match its content, candidate SHA and build id to the "
            "in-package identity manifest, with the checkout unavailable."
        ),
    )
    parser.add_argument(
        "--candidate-sha", default=None,
        help="full 40-hex SHA of the expected build",
    )
    parser.add_argument(
        "--package", default=None,
        help="package archive (.tar.gz/.tar/.zip/.AppImage)",
    )
    parser.add_argument(
        "--declared-ui-digest", default=None,
        help="declared sha256-tree-v1 digest of the served frontend",
    )
    parser.add_argument(
        "--extract-dir", default=None,
        help="scratch directory to unpack into (absent or empty)",
    )
    parser.add_argument(
        "--print-declared-digest", default=None, metavar="DIST_DIR",
        help="helper mode: print the sha256-tree-v1 digest of a checkout "
        "dist directory (the CI hook's declared value) and exit; no package "
        "is read",
    )
    parser.add_argument(
        "--manifest", default=None,
        help="optional explicit manifest file (default: identity/manifest.json "
        "inside the package)",
    )
    parser.add_argument(
        "--build-id", default=None,
        help="optional expected build id from the build record",
    )
    parser.add_argument(
        "--json", action="store_true", help="print the report as JSON only",
    )
    return parser


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_declared_digest is not None:
        dist = Path(args.print_declared_digest).expanduser().resolve()
        if not dist.is_dir():
            print(f"invalid input: not a directory: {dist}", file=sys.stderr)
            return EXIT_INVALID
        digest, count, total = tree_digest(dist)
        print(digest)
        print(
            f"files={count} bytes={total} algorithm={TREE_DIGEST_ALGORITHM}",
            file=sys.stderr,
        )
        return EXIT_VERIFIED

    missing = [
        name
        for name, value in (
            ("--candidate-sha", args.candidate_sha),
            ("--package", args.package),
            ("--declared-ui-digest", args.declared_ui_digest),
            ("--extract-dir", args.extract_dir),
        )
        if value is None
    ]
    if missing:
        parser.error(
            "the four contract arguments are required unless "
            "--print-declared-digest is used; missing: " + ", ".join(missing)
        )

    report = new_report()
    code = EXIT_INCOMPLETE
    try:
        code = verify(args, report)
    except InvalidInput as exc:
        report["verdict"] = "invalid_input"
        report["exit_code"] = EXIT_INVALID
        report["reasons"] = [str(exc)]
        code = EXIT_INVALID
    except Incomplete as exc:
        report["verdict"] = "incomplete"
        report["exit_code"] = EXIT_INCOMPLETE
        report["incomplete"] = [str(exc)]
        code = EXIT_INCOMPLETE
    except OSError as exc:
        report["verdict"] = "incomplete"
        report["exit_code"] = EXIT_INCOMPLETE
        report["incomplete"] = [f"I/O failure: {exc}"]
        code = EXIT_INCOMPLETE

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(_human(report))
    return code


if __name__ == "__main__":
    sys.exit(main())
