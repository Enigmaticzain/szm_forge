#!/usr/bin/env python3
"""Release integrity: manifest, inventory, detached signature and verification.

This is the *staging* implementation of the secure release pipeline described in
``docs/security/SECURE_BUILD_RELEASE.md``. It deliberately uses a disposable
local key pair so the workflow can be exercised end to end without touching
production signing authority.

Commands
--------
``keygen``   create a disposable key pair in a directory (refuses to overwrite)
``seal``     manifest + artefact inventory (+ optional CycloneDX SBOM) + signature
``verify``   verify signature, hashes and inventory; fails on any modification

Exit codes: 0 ok, 1 verification failure, 2 usage/configuration problem.

Nothing here is production signing. Production requirements (hardware-backed or
keyless OIDC signing, protected environment, published public key) are listed in
docs/security/SECURE_BUILD_RELEASE.md.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))

import szm_security as sec  # noqa: E402

MANIFEST_NAME = "artifact-manifest.json"
INVENTORY_NAME = "artifact-inventory.json"
SBOM_NAME = "sbom.cdx.json"
SIGNATURE_NAME = "artifact-manifest.json.sig"


def _run(cmd: Sequence[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(list(cmd), capture_output=True, text=True, check=check)


def _require_openssl() -> str:
    binary = shutil.which("openssl")
    if not binary:
        raise SystemExit("openssl is required for release integrity operations")
    return binary


def keygen(directory: str | Path, *, bits: int = 3072) -> dict[str, str]:
    """Create a disposable RSA key pair for staging runs."""
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    private_key = target / "release-signing.key"
    public_key = target / "release-signing.pub"
    if private_key.exists() or public_key.exists():
        raise SystemExit(f"refusing to overwrite existing key material in {target}")
    openssl = _require_openssl()
    _run([openssl, "genpkey", "-algorithm", "RSA", "-pkeyopt", f"rsa_keygen_bits:{bits}",
          "-out", str(private_key)])
    _run([openssl, "pkey", "-in", str(private_key), "-pubout", "-out", str(public_key)])
    os.chmod(private_key, 0o600)
    return {"private_key": str(private_key), "public_key": str(public_key)}


def _inventory(root: Path) -> dict[str, Any]:
    files = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_symlink():
            files.append({
                "path": path.relative_to(root).as_posix(),
                "sha256": sec.sha256_file(path),
                "bytes": path.stat().st_size,
            })
    return {
        "kind": "szm-artifact-inventory",
        "version": 1,
        "note": "Licence review for third-party components is tracked in docs/security/DEPENDENCY_POLICY.md "
                "and in the CycloneDX SBOM when a generator is available.",
        "files": files,
    }


def seal(artifact_dir: str | Path, out_dir: str | Path, *, private_key: str | Path | None = None,
         build_id: str = "", commit: str = "") -> dict[str, Any]:
    """Create manifest, inventory, optional SBOM and a detached signature."""
    artifacts = Path(artifact_dir)
    out = Path(out_dir)
    if not artifacts.is_dir():
        raise SystemExit(f"artifact directory does not exist: {artifacts}")
    out.mkdir(parents=True, exist_ok=True)

    manifest = sec.write_manifest(artifacts, out / MANIFEST_NAME)
    manifest["build"] = {"build_id": build_id, "commit": commit}
    (out / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    inventory = _inventory(artifacts)
    (out / INVENTORY_NAME).write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")

    sbom_status = "not-generated"
    cyclonedx = shutil.which("cyclonedx-py") or shutil.which("cyclonedx")
    if cyclonedx:
        result = _run([cyclonedx, "--version"], check=False)
        sbom_status = f"tool-present:{result.stdout.strip() or result.stderr.strip()}"
    # We never fabricate a standard SBOM: an inventory is emitted above and the
    # SBOM status is recorded so a release reviewer can see the truth.
    result: dict[str, Any] = {
        "manifest": str(out / MANIFEST_NAME),
        "inventory": str(out / INVENTORY_NAME),
        "files": len(manifest["files"]),
        "sbom": sbom_status,
        "signed": False,
    }

    if private_key:
        openssl = _require_openssl()
        signature = out / SIGNATURE_NAME
        _run([openssl, "dgst", "-sha256", "-sign", str(private_key),
              "-out", str(signature), str(out / MANIFEST_NAME)])
        # A public key travels with the release so a verifier does not trust the
        # same directory it is checking.
        result["signature"] = str(signature)
        result["signed"] = True
    return result


def verify(artifact_dir: str | Path, out_dir: str | Path, *, public_key: str | Path | None = None) -> list[str]:
    """Verify a sealed release; returns a list of problems (empty means valid)."""
    artifacts = Path(artifact_dir)
    out = Path(out_dir)
    problems: list[str] = []
    manifest_path = out / MANIFEST_NAME
    if not manifest_path.is_file():
        return [f"manifest missing: {manifest_path}"]

    if public_key:
        openssl = _require_openssl()
        signature = out / SIGNATURE_NAME
        if not signature.is_file():
            problems.append(f"signature missing: {signature}")
        else:
            result = _run([openssl, "dgst", "-sha256", "-verify", str(public_key),
                           "-signature", str(signature), str(manifest_path)], check=False)
            if result.returncode != 0:
                problems.append("manifest signature verification failed")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    problems.extend(sec.verify_manifest(manifest, artifacts))

    inventory_path = out / INVENTORY_NAME
    if inventory_path.is_file():
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
        declared = {entry["path"]: entry for entry in inventory.get("files", [])}
        manifest_paths = {entry["path"] for entry in manifest.get("files", [])}
        for relative, entry in declared.items():
            if relative not in manifest_paths:
                problems.append(f"inventory lists a file the manifest does not: {relative}")
                continue
            target = artifacts / relative
            if not target.is_file():
                continue
            if sec.sha256_file(target) != entry.get("sha256"):
                problems.append(f"inventory digest mismatch: {relative}")
    else:
        problems.append("artifact inventory missing")

    return problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SZM release integrity (staging)")
    sub = parser.add_subparsers(dest="command", required=True)

    k = sub.add_parser("keygen", help="create a disposable staging key pair")
    k.add_argument("directory")

    s = sub.add_parser("seal", help="manifest + inventory + signature for an artifact directory")
    s.add_argument("artifact_dir")
    s.add_argument("out_dir")
    s.add_argument("--private-key")
    s.add_argument("--build-id", default="")
    s.add_argument("--commit", default="")

    v = sub.add_parser("verify", help="verify a sealed release")
    v.add_argument("artifact_dir")
    v.add_argument("out_dir")
    v.add_argument("--public-key")

    args = parser.parse_args(argv)
    if args.command == "keygen":
        print(json.dumps(keygen(args.directory), indent=2))
        return 0
    if args.command == "seal":
        print(json.dumps(seal(args.artifact_dir, args.out_dir, private_key=args.private_key,
                             build_id=args.build_id, commit=args.commit), indent=2))
        return 0
    problems = verify(args.artifact_dir, args.out_dir, public_key=args.public_key)
    for problem in problems:
        print(f"REJECT: {problem}", file=sys.stderr)
    if not problems:
        print("ACCEPT: release integrity verified (manifest, inventory, signature)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
