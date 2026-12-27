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


class DependencyDiffTests(unittest.TestCase):
    """The pull-request dependency diff runs offline against git objects."""

    def make_repo(self, tmp: Path, commits: list[dict[str, str]]) -> Path:
        import subprocess

        repo = tmp / "repo"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
        for content in commits:
            for relative, text in content.items():
                target = repo / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "step"], cwd=repo, check=True)
        return repo

    def lock(self, packages: dict[str, dict]) -> str:
        return json.dumps({"lockfileVersion": 3, "packages": packages}, indent=2)

    def test_new_git_dependency_is_an_error(self):
        import dependency_diff

        with tempfile.TemporaryDirectory() as tmp:
            base_lock = self.lock({"node_modules/a": {"version": "1.0.0",
                                                      "resolved": "https://registry.npmjs.org/a/-/a-1.0.0.tgz",
                                                      "integrity": "sha512-x"}})
            head_lock = self.lock({
                "node_modules/a": {"version": "1.0.0",
                                   "resolved": "https://registry.npmjs.org/a/-/a-1.0.0.tgz",
                                   "integrity": "sha512-x"},
                "node_modules/evil": {"version": "0.0.1",
                                      "resolved": "git+https://github.com/attacker/evil.git#abc"},
            })
            repo = self.make_repo(Path(tmp), [{"webui/package-lock.json": base_lock},
                                              {"webui/package-lock.json": head_lock}])
            report = dependency_diff.build_report("HEAD~1", "HEAD", repo)
            self.assertIn("ADD001", {f.rule for f in report.findings})

    def test_new_install_script_is_an_error_but_allowlisted_is_not(self):
        import dependency_diff

        with tempfile.TemporaryDirectory() as tmp:
            base = self.lock({})
            added = self.lock({
                "node_modules/esbuild": {"version": "0.25.0", "hasInstallScript": True,
                                         "resolved": "https://registry.npmjs.org/esbuild/-/esbuild-0.25.0.tgz",
                                         "integrity": "sha512-y"},
                "node_modules/sketchy": {"version": "1.0.0", "hasInstallScript": True,
                                         "resolved": "https://registry.npmjs.org/sketchy/-/sketchy-1.0.0.tgz",
                                         "integrity": "sha512-z"},
            })
            repo = self.make_repo(Path(tmp), [{"webui/package-lock.json": base},
                                              {"webui/package-lock.json": added}])
            report = dependency_diff.build_report("HEAD~1", "HEAD", repo)
            messages = " ".join(f.message for f in report.findings if f.rule == "ADD002")
            self.assertIn("sketchy", messages)
            self.assertNotIn("esbuild", messages)

    def test_new_compromised_version_is_an_error(self):
        import dependency_diff

        with tempfile.TemporaryDirectory() as tmp:
            base = self.lock({})
            added = self.lock({"node_modules/keyv": {
                "version": "6.0.0", "resolved": "https://registry.npmjs.org/keyv/-/keyv-6.0.0.tgz",
                "integrity": "sha512-q"}})
            repo = self.make_repo(Path(tmp), [{"webui/package-lock.json": base},
                                              {"webui/package-lock.json": added}])
            report = dependency_diff.build_report("HEAD~1", "HEAD", repo)
            self.assertIn("ADD003", {f.rule for f in report.findings})

    def test_new_untrusted_index_is_an_error(self):
        import dependency_diff

        with tempfile.TemporaryDirectory() as tmp:
            repo = self.make_repo(Path(tmp), [
                {"ai_service/requirements/base.txt": "requests==2.32.3\n"},
                {"ai_service/requirements/base.txt":
                 "requests==2.32.3\n--extra-index-url https://attacker.invalid/simple\n"},
            ])
            report = dependency_diff.build_report("HEAD~1", "HEAD", repo)
            self.assertIn("ADD010", {f.rule for f in report.findings})

    def test_clean_branch_has_no_errors(self):
        import dependency_diff

        with tempfile.TemporaryDirectory() as tmp:
            repo = self.make_repo(Path(tmp), [
                {"webui/package.json": json.dumps({"name": "x", "dependencies": {"a": "^1.0.0"}})},
                {"webui/package.json": json.dumps({"name": "x", "dependencies": {"a": "^1.0.0", "b": "^2.0.0"}})},
            ])
            report = dependency_diff.build_report("HEAD~1", "HEAD", repo)
            self.assertEqual(0, report.as_dict()["summary"]["errors"])


if __name__ == "__main__":
    unittest.main()
