import unittest

from scripts.repository_governance_check import (
    GovernanceError, duplicate_findings, fetch_all, has_maintainer_approval,
    inventory_report, large_file_findings, load_preserved, page_url,
    parse_assignment,
)
from scripts.repo_guard import parse_exceptions


def pull(number, title, base="main", created="2026-01-01T00:00:00Z", **kw):
    data = {"number": number, "title": title, "base": base, "head": f"b{number}",
            "created_at": created, "updated_at": kw.get("updated_at", created),
            "draft": kw.get("draft", False), "labels": kw.get("labels", [])}
    return data


class PaginationTests(unittest.TestCase):
    def test_short_page_ends(self):
        items, errors = fetch_all(lambda p: [{"n": 1}] if p == 1 else [], "pulls")
        self.assertEqual(len(items), 1)
        self.assertEqual(errors, [])

    def test_api_failure_is_error_not_empty(self):
        def fail(page):
            raise GovernanceError("GitHub API failed for pulls page 1: boom")
        items, errors = fetch_all(fail, "pulls")
        self.assertEqual(items, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("page 1", errors[0])

    def test_failure_on_later_page_is_error(self):
        def pages(page):
            if page == 1:
                return [{"n": i} for i in range(100)]
            raise GovernanceError("GitHub API failed for pulls page 2: boom")
        items, errors = fetch_all(pages, "pulls")
        self.assertEqual(len(items), 100)
        self.assertTrue(errors)

    def test_full_last_page_hits_limit_explicitly(self):
        items, errors = fetch_all(lambda p: [{"n": i} for i in range(100)], "pulls")
        self.assertEqual(len(items), 2000)
        self.assertTrue(any("Pagination limit" in e for e in errors))


class PageUrlTests(unittest.TestCase):
    def test_resource_with_query_uses_ampersand(self):
        url = page_url("o/r", "pulls?state=open", 2)
        self.assertEqual(url, "repos/o/r/pulls?state=open&per_page=100&page=2")

    def test_plain_resource_uses_question_mark(self):
        url = page_url("o/r", "branches", 1)
        self.assertEqual(url, "repos/o/r/branches?per_page=100&page=1")


class DuplicateTests(unittest.TestCase):
    def test_no_assignment_warns_only(self):
        errors, warnings = duplicate_findings("plain title", 9, "main",
                                              "2026-02-01T00:00:00Z", [])
        self.assertEqual(errors, [])
        self.assertTrue(warnings)

    def test_later_same_base_duplicate_fails(self):
        pulls = [pull(5, "[11.004] earlier", created="2026-01-01T00:00:00Z")]
        errors, _ = duplicate_findings("[11.004] later", 9, "main",
                                       "2026-02-01T00:00:00Z", pulls)
        self.assertEqual(len(errors), 1)

    def test_earlier_claim_only_warns_on_later_duplicate(self):
        pulls = [pull(9, "[11.004] later", created="2026-02-01T00:00:00Z")]
        errors, warnings = duplicate_findings("[11.004] earlier", 5, "main",
                                              "2026-01-01T00:00:00Z", pulls)
        self.assertEqual(errors, [])
        self.assertTrue(warnings)

    def test_stacked_different_base_warns_only(self):
        pulls = [pull(5, "[ops-x] base work", base="main")]
        errors, warnings = duplicate_findings(
            "[ops-x] stacked", 9, "arena/parent", "2026-02-01T00:00:00Z", pulls)
        self.assertEqual(errors, [])
        self.assertTrue(any("stacked" in w for w in warnings))

    def test_leading_legacy_id_reserves_assignment(self):
        pulls = [pull(5, "11.004 legacy no brackets")]
        errors, _ = duplicate_findings("[11.004] new", 9, "main",
                                       "2026-02-01T00:00:00Z", pulls)
        self.assertEqual(len(errors), 1)

    def test_same_second_claims_and_legacy_titles(self):
        self.assertEqual(parse_assignment("Plan 8.002: recovery"), "8.002")
        self.assertIsNone(parse_assignment("Bump 8.002 to 9.002"))
        errors, _ = duplicate_findings("[8.002] retry", 2, "main", "2026-01-01T00:00:00Z",
                                       [pull(1, "8.002: first")])
        self.assertTrue(errors)

    def test_parse_assignment(self):
        self.assertEqual(parse_assignment("[11B.001] x"), "11B.001")
        self.assertEqual(parse_assignment("[ops-repository-governance] x"),
                         "ops-repository-governance")
        self.assertIsNone(parse_assignment("[not an id] x"))
        self.assertIsNone(parse_assignment("no bracket"))


class ExceptionFormatTests(unittest.TestCase):
    def test_valid_entry(self):
        entries, problems = parse_exceptions(
            "docs/big.pdf  # vendor manual pinned by upstream release\n")
        self.assertEqual(problems, [])
        self.assertIn("docs/big.pdf", entries)

    def test_bare_path_without_justification_flagged(self):
        _, problems = parse_exceptions("docs/big.pdf\n")
        self.assertTrue(any("justification" in p for p in problems))

    def test_short_justification_flagged(self):
        _, problems = parse_exceptions("docs/big.pdf  # needed\n")
        self.assertTrue(problems)

    def test_wildcard_and_traversal_rejected(self):
        _, problems = parse_exceptions(
            "*  # everything exempted because it is convenient\n"
            "../outside.pdf  # traversal justification long enough\n")
        self.assertEqual(len(problems), 2)

    def test_duplicate_entry_flagged(self):
        _, problems = parse_exceptions(
            "a.pdf  # first justification that is long enough\n"
            "a.pdf  # second justification that is long enough\n")
        self.assertTrue(any("duplicate" in p for p in problems))


class LargeFileTests(unittest.TestCase):
    def test_over_limit_fails(self):
        errors, _ = large_file_findings([("a.bin", 11 * 1024 * 1024)], {})
        self.assertEqual(len(errors), 1)

    def test_exception_turns_failure_into_visible_warning(self):
        exc = {"docs": "vendor manual must stay in git for offline release use"}
        errors, warnings = large_file_findings(
            [("docs/big.pdf", 11 * 1024 * 1024)], exc)
        self.assertEqual(errors, [])
        self.assertTrue(any("reviewed large-file exception" in w for w in warnings))

    def test_warning_band(self):
        errors, warnings = large_file_findings([("a.bin", 6 * 1024 * 1024)], {})
        self.assertEqual(errors, [])
        self.assertTrue(warnings)


class ApprovalTests(unittest.TestCase):
    def test_label_approves(self):
        self.assertTrue(has_maintainer_approval(["maintainer-approved"], [], "owner"))

    def test_owner_review_approves(self):
        reviews = [{"state": "APPROVED", "author_association": "OWNER",
                    "user": {"login": "someone"}}]
        self.assertTrue(has_maintainer_approval([], reviews, "owner"))

    def test_random_approval_does_not(self):
        reviews = [{"state": "APPROVED", "author_association": "NONE",
                    "user": {"login": "random"}}]
        self.assertFalse(has_maintainer_approval([], reviews, "owner"))


class InventoryTests(unittest.TestCase):
    def test_incomplete_header_and_no_false_zero(self):
        report = inventory_report([], [], set(), ["GitHub API failed for pulls page 1: boom"])
        self.assertIn("INVENTORY INCOMPLETE", report)
        self.assertIn("UNVERIFIED", report)
        self.assertNotIn("- none\n\n## Stale", report)

    def test_complete_empty_inventory_says_none(self):
        report = inventory_report([], [], set(), [])
        self.assertIn("- none", report)
        self.assertNotIn("INCOMPLETE", report)

    def test_duplicates_listed_individually(self):
        pulls = [pull(1, "[11.004] a", updated_at="2026-12-20T00:00:00Z"),
                 pull(2, "[11.004] b", updated_at="2026-12-20T00:00:00Z")]
        report = inventory_report(pulls, ["main", "b1", "orphan"], {"keep"}, [])
        self.assertIn("[11.004]", report)
        self.assertIn("- orphan", report)

    def test_missing_preserved_manifest_is_error(self):
        names, errors = load_preserved("/nonexistent/preserved.json")
        self.assertEqual(names, set())
        self.assertTrue(errors)

    def test_malformed_preserved_manifest_is_error(self):
        names, errors = load_preserved(__file__)  # a .py file is not JSON manifest
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
