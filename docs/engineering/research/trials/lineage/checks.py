"""Mutations of the assembly response and independently reopened record."""

from copy import deepcopy
import unittest

from .run import verify_reopened


class AssemblyResponse(unittest.TestCase):
    def setUp(self):
        self.stored = dict(revision=8, spec={"kind": "assembly", "mate_rules": []})
        self.response = dict(
            deepcopy(self.stored),
            mate_references={
                "status": "valid",
                "needs_repair": False,
                "verified": False,
                "mates": [],
                "counts": {"total": 0, "resolved": 0, "unresolved": 0, "legacy": 0},
            },
        )

    def test_contracts(self):
        verify_reopened(self.stored, self.stored, mate_report=False)
        verify_reopened(self.stored, self.response, mate_report=True)
        for data, flag in [(self.stored, True), (self.response, False)]:
            with self.assertRaisesRegex(AssertionError, "reopen mismatch"):
                verify_reopened(self.stored, data, mate_report=flag)

    def test_persisted_view(self):
        with self.assertRaisesRegex(AssertionError, "derived mate view persisted"):
            verify_reopened(self.response, self.response, mate_report=True)

    def test_modified_view(self):
        for key, value in [("verified", True), ("verified", 0), ("mates", [{"id": "lost"}])]:
            with (
                self.subTest(key=key, value=value),
                self.assertRaisesRegex(AssertionError, "reopen mismatch"),
            ):
                response = deepcopy(self.response)
                response["mate_references"][key] = value
                verify_reopened(self.stored, response, mate_report=True)

    def test_authored_fields(self):
        for response in [dict(self.response, revision=7), dict(self.response, extra=None)]:
            with self.assertRaisesRegex(AssertionError, "reopen mismatch"):
                verify_reopened(self.stored, response, mate_report=True)


class MigrationRefusal(unittest.TestCase):
    def test_wrong_rejection_or_destructive_write(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock
        from cad_service.documents import DocumentError
        from .run import reject_inches

        with TemporaryDirectory() as root:
            path = Path(root) / "legacy.json"
            original = b'{"unit":"in"}'
            path.write_bytes(original)
            store = Mock()
            with self.assertRaisesRegex(AssertionError, "inch record accepted"):
                reject_inches(store, "legacy", path, original)
            for message in (
                "unsupported unit",
                "cannot read CAD document legacy.json: unsupported unit 'cm'",
                "unsupported CAD document unit 'in'; the kernel authors specs in m",
            ):
                store.get.side_effect = DocumentError(message)
                with self.assertRaisesRegex(AssertionError, "unexpected reason"):
                    reject_inches(store, "legacy", path, original)
            store.get.side_effect = DocumentError(
                "cannot read CAD document legacy.json: unsupported unit 'in'"
            )
            path.write_bytes(b'{"unit":"mm"}')
            with self.assertRaisesRegex(AssertionError, "destructive migration"):
                reject_inches(store, "legacy", path, original)
