"""Regression tests for AI-asset acquisition and release integrity.

The release tests generate a disposable RSA key in a temporary directory; no
production signing material is created, read or stored.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "security"))

import model_registry  # noqa: E402
import release_integrity  # noqa: E402
import szm_security as sec  # noqa: E402

OPENSSL = shutil.which("openssl")
SHA_ZERO = "0" * 40


def safetensors_bytes(tensors: dict[str, int]) -> bytes:
    header: dict[str, object] = {"__metadata__": {"format": "pt"}}
    offset = 0
    for name, length in tensors.items():
        header[name] = {"dtype": "U8", "shape": [length], "data_offsets": [offset, offset + length]}
        offset += length
    encoded = json.dumps(header).encode("utf-8")
    return len(encoded).to_bytes(8, "little") + encoded + b"\x00" * offset


class ModelRegistryTests(unittest.TestCase):
    def entry(self, **overrides):
        base = {
            "id": "example/tiny-model",
            "source": "huggingface",
            "revision": "a" * 40,
            "license": "apache-2.0",
            "format": "safetensors",
            "permission_class": "read-only-inference",
            "trust_remote_code": False,
            "files": [{"path": "model.safetensors", "sha256": "b" * 64, "bytes": 10}],
            "review": {"status": "approved", "owner": "@Enigmaticzain", "reviewed_on": "2026-12-27"},
        }
        base.update(overrides)
        return base

    def test_complete_entry_has_no_problems(self):
        self.assertEqual([], model_registry.check_entry(self.entry()))

    def test_mutable_revision_is_rejected(self):
        problems = model_registry.check_entry(self.entry(revision="main"))
        self.assertTrue(any("immutable" in problem for problem in problems))

    def test_trust_remote_code_must_be_false(self):
        problems = model_registry.check_entry(self.entry(trust_remote_code=True))
        self.assertTrue(any("trust_remote_code" in problem for problem in problems))

    def test_unsafe_format_is_rejected(self):
        problems = model_registry.check_entry(self.entry(format="pkl"))
        self.assertTrue(any("unsafe serialisation" in problem for problem in problems))

    def test_approved_entry_requires_owner(self):
        problems = model_registry.check_entry(self.entry(review={"status": "approved"}))
        self.assertTrue(any("reviewing owner" in problem for problem in problems))

    def test_missing_license_is_rejected(self):
        problems = model_registry.check_entry(self.entry(license=""))
        self.assertTrue(any("license" in problem for problem in problems))

    def test_seal_then_verify_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            staging = Path(tmp) / "staging"
            staging.mkdir()
            payload = safetensors_bytes({"w": 32})
            (staging / "model.safetensors").write_bytes(payload)
            entry = self.entry(files=[])
            sealed = model_registry.seal_entry(entry, staging)
            self.assertEqual(len(sealed["files"]), 1)
            self.assertEqual(sealed["files"][0]["sha256"], sec.sha256_bytes(payload))
            self.assertEqual([], model_registry.verify_asset(sealed, staging))

    def test_tampered_asset_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            staging = Path(tmp) / "staging"
            staging.mkdir()
            (staging / "model.safetensors").write_bytes(safetensors_bytes({"w": 8}))
            sealed = model_registry.seal_entry(self.entry(files=[]), staging)
            (staging / "model.safetensors").write_bytes(safetensors_bytes({"w": 16}))
            problems = model_registry.verify_asset(sealed, staging)
            self.assertTrue(any("digest mismatch" in problem for problem in problems))

    def test_unexpected_extra_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            staging = Path(tmp) / "staging"
            staging.mkdir()
            (staging / "model.safetensors").write_bytes(safetensors_bytes({"w": 8}))
            sealed = model_registry.seal_entry(self.entry(files=[]), staging)
            (staging / "payload.sh").write_text("echo hi\n")
            problems = model_registry.verify_asset(sealed, staging)
            self.assertTrue(any("unexpected file" in problem for problem in problems))


@unittest.skipUnless(OPENSSL, "openssl is required for signature tests")
class ReleaseIntegrityTests(unittest.TestCase):
    def make_release(self, tmp: Path) -> tuple[Path, Path, Path, Path]:
        artifacts = tmp / "dist"
        artifacts.mkdir()
        (artifacts / "szm-forge-linux-x86_64.tar.gz").write_bytes(b"release-bytes")
        (artifacts / "notes.md").write_text("# release\n")
        sealed = tmp / "sealed"
        keys = tmp / "keys"
        keypair = release_integrity.keygen(keys)
        release_integrity.seal(artifacts, sealed, private_key=keypair["private_key"],
                               build_id="test-build", commit=SHA_ZERO)
        return artifacts, sealed, Path(keypair["public_key"]), Path(keypair["private_key"])

    def test_sealed_release_verifies(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifacts, sealed, public_key, _ = self.make_release(Path(tmp))
            self.assertTrue((sealed / release_integrity.MANIFEST_NAME).is_file())
            self.assertTrue((sealed / release_integrity.SIGNATURE_NAME).is_file())
            self.assertEqual([], release_integrity.verify(artifacts, sealed, public_key=public_key))

    def test_modified_artifact_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifacts, sealed, public_key, _ = self.make_release(Path(tmp))
            (artifacts / "szm-forge-linux-x86_64.tar.gz").write_bytes(b"release-bytes-EXTRA")
            problems = release_integrity.verify(artifacts, sealed, public_key=public_key)
            self.assertTrue(any("digest mismatch" in problem for problem in problems))

    def test_replaced_manifest_breaks_signature(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifacts, sealed, public_key, _ = self.make_release(Path(tmp))
            manifest_path = sealed / release_integrity.MANIFEST_NAME
            manifest = json.loads(manifest_path.read_text())
            manifest["files"][0]["sha256"] = "f" * 64
            manifest_path.write_text(json.dumps(manifest, indent=2))
            problems = release_integrity.verify(artifacts, sealed, public_key=public_key)
            self.assertTrue(any("signature verification failed" in problem for problem in problems))

    def test_unexpected_artifact_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifacts, sealed, public_key, _ = self.make_release(Path(tmp))
            (artifacts / "implant.so").write_bytes(b"\x7fELF")
            problems = release_integrity.verify(artifacts, sealed, public_key=public_key)
            self.assertTrue(any("unexpected artefact" in problem for problem in problems))

    def test_keygen_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            release_integrity.keygen(Path(tmp) / "keys")
            with self.assertRaises(SystemExit):
                release_integrity.keygen(Path(tmp) / "keys")


if __name__ == "__main__":
    unittest.main()
