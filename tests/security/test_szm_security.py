"""Regression tests for the reusable defensive primitives in scripts/security.

All fixtures are generated in temporary directories or are harmless synthetic
files under tests/security/fixtures. Nothing here downloads or executes payloads.
"""

from __future__ import annotations

import io
import json
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "security"))

import szm_security as sec  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def build_zip(path: Path, entries: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in entries.items():
            archive.writestr(name, payload)
    return path


class SafeRelativePathTests(unittest.TestCase):
    def test_rejects_traversal_and_absolute_paths(self):
        for hostile in ("../etc/passwd", "/etc/passwd", "..\\windows\\system32", "a/../../b",
                        "C:/windows/system32", "//server/share/file", "file\x00.txt", ""):
            with self.subTest(hostile=hostile):
                ok, _ = sec.safe_relative_path(hostile)
                self.assertFalse(ok)

    def test_accepts_normal_relative_paths(self):
        for benign in ("assets/base.step", "a/b/c.json", "./x/y.step"):
            with self.subTest(benign=benign):
                ok, normalised = sec.safe_relative_path(benign)
                self.assertTrue(ok)
                self.assertFalse(normalised.startswith("/"))


class ArchiveInspectionTests(unittest.TestCase):
    def test_accepts_small_bounded_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = build_zip(Path(tmp) / "ok.zip", {
                "manifest.json": b'{"schema_version": 1}',
                "parts/base.step": b"ISO-10303-21;\n",
            })
            result = sec.inspect_archive(archive)
            self.assertEqual(result.verdict, "accepted", result.as_dict())
            self.assertEqual(result.metadata["entries"], 2)

    def test_rejects_path_traversal_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = build_zip(Path(tmp) / "evil.zip", {"../../escape.txt": b"x"})
            result = sec.inspect_archive(archive)
            self.assertEqual(result.verdict, "rejected")
            self.assertIn("ARC002", {f["rule"] for f in result.findings})

    def test_rejects_zip_expansion_bomb(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = build_zip(Path(tmp) / "bomb.zip", {"zeros.bin": b"\x00" * (8 * sec.MB)})
            limits = sec.Limits(max_expansion_ratio=10.0)
            result = sec.inspect_archive(archive, limits)
            self.assertEqual(result.verdict, "rejected")
            self.assertIn("ARC008", {f["rule"] for f in result.findings})

    def test_rejects_tar_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "links.tar.gz"
            with tarfile.open(path, "w:gz") as archive:
                info = tarfile.TarInfo("link")
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc/passwd"
                archive.addfile(info)
                payload = b"data"
                member = tarfile.TarInfo("data.txt")
                member.size = len(payload)
                archive.addfile(member, io.BytesIO(payload))
            result = sec.inspect_archive(path)
            self.assertEqual(result.verdict, "rejected")
            self.assertIn("ARC003", {f["rule"] for f in result.findings})

    def test_flags_executable_content_but_accepts(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = build_zip(Path(tmp) / "scripts.zip", {"tools/install.sh": b"echo hi\n"})
            result = sec.inspect_archive(archive)
            self.assertEqual(result.verdict, "needs_review")
            self.assertIn("ARC010", {f["rule"] for f in result.findings})


class ProjectBundleTests(unittest.TestCase):
    def test_clean_project_is_accepted(self):
        result = sec.inspect_project_bundle(FIXTURES / "project_clean.json")
        self.assertEqual(result.verdict, "accepted", result.as_dict())
        self.assertEqual(result.metadata["schema_version"], 2)

    def test_project_requesting_command_execution_is_rejected(self):
        result = sec.inspect_project_bundle(FIXTURES / "project_embedded_command.json")
        self.assertEqual(result.verdict, "rejected")
        self.assertIn("PB004", {f["rule"] for f in result.findings})

    def test_project_with_external_reference_needs_review(self):
        result = sec.inspect_project_bundle(FIXTURES / "project_external_reference.json")
        self.assertEqual(result.verdict, "needs_review")
        rules = {f["rule"] for f in result.findings}
        self.assertIn("PB005", rules)
        self.assertIn("PB006", rules)

    def test_project_archive_with_hostile_entry_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = build_zip(Path(tmp) / "proj.zip", {
                "manifest.json": b'{"schema_version": 1}',
                "../../escape.json": b"{}",
            })
            result = sec.inspect_project_bundle(archive)
            self.assertEqual(result.verdict, "rejected")

    def test_malformed_project_is_rejected_without_crashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.json"
            path.write_bytes(b'{"schema_version": 1, "name": ')
            result = sec.inspect_project_bundle(path)
            self.assertEqual(result.verdict, "rejected")
            self.assertEqual(result.findings[0]["rule"], "PB003")

    def test_oversized_project_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "big.json"
            path.write_bytes(b"{}" + b" " * 2048)
            result = sec.inspect_project_bundle(path, max_json_bytes=512)
            self.assertEqual(result.verdict, "rejected")
            self.assertIn("PB001", {f["rule"] for f in result.findings})


class ModelInspectionTests(unittest.TestCase):
    def _safetensors(self, path: Path, tensors: dict[str, int]) -> Path:
        header: dict[str, object] = {"__metadata__": {"format": "pt"}}
        offset = 0
        for name, length in tensors.items():
            header[name] = {"dtype": "U8", "shape": [length], "data_offsets": [offset, offset + length]}
            offset += length
        encoded = json.dumps(header).encode("utf-8")
        path.write_bytes(len(encoded).to_bytes(8, "little") + encoded + b"\x00" * offset)
        return path

    def test_safetensors_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._safetensors(Path(tmp) / "model.safetensors", {"w": 16})
            result = sec.inspect_model_file(path)
            self.assertEqual(result.verdict, "accepted", result.as_dict())
            self.assertEqual(result.metadata["tensors"], 1)

    def test_truncated_safetensors_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "truncated.safetensors"
            header = json.dumps({"w": {"dtype": "U8", "shape": [64], "data_offsets": [0, 64]}}).encode()
            path.write_bytes(len(header).to_bytes(8, "little") + header + b"\x00" * 4)
            result = sec.inspect_model_file(path)
            self.assertEqual(result.verdict, "rejected")
            self.assertIn("MDL005", {f["rule"] for f in result.findings})

    def test_pickle_format_is_rejected(self):
        result = sec.inspect_model_file(FIXTURES / "model_unsafe.pkl")
        self.assertEqual(result.verdict, "rejected")
        self.assertIn("MDL002", {f["rule"] for f in result.findings})

    def test_unknown_binary_is_flagged_for_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "weights.unknownfmt"
            path.write_bytes(b"opaque" * 32)
            result = sec.inspect_model_file(path)
            self.assertEqual(result.verdict, "needs_review")
            self.assertIn("MDL003", {f["rule"] for f in result.findings})


class MessageValidationTests(unittest.TestCase):
    schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["type", "id"],
        "properties": {
            "type": {"type": "string", "enum": ["open_project", "export"]},
            "id": {"type": "string", "pattern": "^[A-Za-z0-9_-]{1,64}$"},
            "payload": {"type": "object", "maxProperties": 8},
            "path": {"type": "string", "maxLength": 256},
        },
    }

    def test_valid_message_is_accepted(self):
        errors = sec.validate_message({"type": "open_project", "id": "req-1", "path": "assets/base.step"},
                                      self.schema)
        self.assertEqual(errors, [])

    def test_unexpected_field_is_rejected(self):
        errors = sec.validate_message({"type": "export", "id": "req-2", "command": "rm -rf /"}, self.schema)
        self.assertTrue(any("unexpected property" in error for error in errors))

    def test_invalid_enum_and_pattern_are_rejected(self):
        errors = sec.validate_message({"type": "run_shell", "id": "bad id!"}, self.schema)
        self.assertTrue(any("not in enum" in error for error in errors))
        self.assertTrue(any("does not match pattern" in error for error in errors))

    def test_oversized_message_is_rejected_before_parsing(self):
        with self.assertRaises(ValueError):
            sec.load_bounded_json(b'{"x": "' + b"a" * 2048 + b'"}', max_bytes=1024)

    def test_non_json_message_is_rejected(self):
        with self.assertRaises(ValueError):
            sec.load_bounded_json(b"<html>not json</html>")


class ManifestTests(unittest.TestCase):
    def test_round_trip_then_detect_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            dist.mkdir()
            (dist / "app.bin").write_bytes(b"release-payload")
            (dist / "meta.json").write_text("{}")
            manifest_path = Path(tmp) / "manifest.json"
            sec.write_manifest(dist, manifest_path)

            self.assertEqual(sec.verify_manifest(manifest_path, dist), [])

            (dist / "app.bin").write_bytes(b"tampered-payload")
            problems = sec.verify_manifest(manifest_path, dist)
            self.assertTrue(any("digest mismatch" in problem for problem in problems))

    def test_added_and_missing_files_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            dist.mkdir()
            (dist / "a.txt").write_text("a")
            manifest = {"kind": "szm-artifact-manifest", "version": 1,
                        "files": [{"path": "a.txt", "sha256": sec.sha256_bytes(b"a"), "bytes": 1},
                                  {"path": "missing.txt", "sha256": "0" * 64, "bytes": 1}]}
            (dist / "extra.txt").write_text("x")
            problems = sec.verify_manifest(manifest, dist)
            self.assertTrue(any("missing artefact" in problem for problem in problems))
            self.assertTrue(any("unexpected artefact" in problem for problem in problems))

    def test_manifest_with_escaping_path_is_rejected(self):
        manifest = {"kind": "szm-artifact-manifest", "version": 1,
                    "files": [{"path": "../outside.txt", "sha256": "0" * 64, "bytes": 0}]}
        with tempfile.TemporaryDirectory() as tmp:
            problems = sec.verify_manifest(manifest, tmp)
            self.assertTrue(any("unsafe path" in problem for problem in problems))


if __name__ == "__main__":
    unittest.main()
