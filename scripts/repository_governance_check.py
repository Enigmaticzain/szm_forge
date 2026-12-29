#!/usr/bin/env python3
"""Permanent PR-governance and weekly-inventory checks (fail-loud).

Extracted from the inline YAML of ``repository-governance.yml`` so the logic
is unit-testable (``scripts/test_repository_governance_check.py``) and so
GitHub API failures can never masquerade as "no problems":

* ``duplicate`` -- paginated fetch of open PRs; an API failure, a malformed
  page, or the pagination ceiling is an explicit error, never an empty
  duplicate list. A same-assignment PR opened *later* against the *same*
  base fails (the earlier claim, including legacy PRs, only warns).
  Stacked PRs (different base) warn only. Hosted ``arena/*`` branch names
  are irrelevant here -- the bracketed assignment ID in the title governs.
* ``large-files`` -- added/modified files over 10 MiB fail, over 5 MiB warn.
  Exception entries must carry a justification (validated by
  ``repo_guard.parse_exceptions``), are always announced as warnings, and
  *new* entries require maintainer approval (``maintainer-approved`` label
  or approval by an OWNER/MEMBER/COLLABORATOR/code-owner) -- a PR cannot
  silently exempt its own large files.
* ``inventory`` -- weekly report-only inventory. Every section lists items
  individually; if any API page fails, pagination hits its ceiling, or the
  preserved-branch manifest cannot be read, the report is headed
  ``INVENTORY INCOMPLETE`` and the command exits non-zero.

No Git writes, no merges, no branch/issue mutation of any kind.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

try:  # run as ``python3 scripts/repository_governance_check.py``
    from repo_guard import EXCEPTIONS_PATH, parse_exceptions
except ImportError:  # run as a package module in tests
    from scripts.repo_guard import EXCEPTIONS_PATH, parse_exceptions

PAGE_SIZE = 100
MAX_PAGES = 20
WARN_BYTES = 5 * 1024 * 1024
FAIL_BYTES = 10 * 1024 * 1024
ASSIGNMENT_RE = re.compile(
    r"^\[([1-9][0-9]*B?\.[0-9]{3}|ops-[a-z0-9]+(?:-[a-z0-9]+)*)\](?:\s|$)")


class GovernanceError(RuntimeError):
    """A fetch/inspection failure that must be reported, never swallowed."""


# --------------------------------------------------------------------------
# GitHub API access (paginated, fail-loud)
# --------------------------------------------------------------------------

def page_url(repo: str, resource: str, page: int) -> str:
    separator = "&" if "?" in resource else "?"
    return f"repos/{repo}/{resource}{separator}per_page={PAGE_SIZE}&page={page}"


def gh_page_fetcher(repo: str, resource: str):
    """Return a page fetcher backed by ``gh api`` (no silent ``|| true``)."""
    def fetch(page: int):
        url = page_url(repo, resource, page)
        result = subprocess.run(
            ["gh", "api", url], capture_output=True, text=True)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip().splitlines()
            raise GovernanceError(
                f"GitHub API failed for {resource} page {page}: "
                f"{detail[0] if detail else 'unknown error'}")
        try:
            payload = json.loads(result.stdout)
        except (json.JSONDecodeError, TypeError) as exc:
            raise GovernanceError(
                f"GitHub API returned invalid JSON for {resource} page {page}") from exc
        if not isinstance(payload, list):
            raise GovernanceError(
                f"GitHub API returned a non-list payload for {resource} page {page}")
        return payload
    return fetch


def fetch_all(fetch_page, resource: str):
    """Fetch every page; return (items, errors). Never returns partial-as-ok."""
    items: list = []
    errors: list[str] = []
    for page in range(1, MAX_PAGES + 1):
        try:
            chunk = fetch_page(page)
        except GovernanceError as exc:
            errors.append(str(exc))
            break
        if not isinstance(chunk, list):
            errors.append(f"Pagination loader for {resource} returned a non-list page {page}")
            break
        items.extend(chunk)
        if len(chunk) < PAGE_SIZE:
            break
        if page == MAX_PAGES:
            errors.append(
                f"Pagination limit reached fetching {resource} "
                f"({MAX_PAGES} pages x {PAGE_SIZE}); inventory may be incomplete")
    return items, errors


def map_pull(raw: dict) -> dict:
    return {
        "number": raw.get("number"),
        "title": raw.get("title") or "",
        "created_at": raw.get("created_at") or "",
        "updated_at": raw.get("updated_at") or "",
        "draft": bool(raw.get("draft")),
        "head": (raw.get("head") or {}).get("ref") or "",
        "base": (raw.get("base") or {}).get("ref") or "",
        "labels": [label.get("name", "") for label in raw.get("labels") or []
                   if isinstance(label, dict)],
    }


# --------------------------------------------------------------------------
# duplicate-assignment enforcement
# --------------------------------------------------------------------------

def parse_assignment(title: str):
    match = ASSIGNMENT_RE.match(title or "") or re.match(
        r"^(?:Plan +)?([1-9][0-9]*B?\.[0-9]{3})(?=[:\s]|$)", title or "", re.IGNORECASE)
    return match.group(1) if match else None


def _parse_ts(value: str):
    try:
        return datetime.fromisoformat((value or "").replace("Z", "+00:00"))
    except ValueError:
        return None


def duplicate_findings(title, number, base_ref, created_at, pulls):
    """Return (errors, warnings) for duplicate-assignment enforcement."""
    errors: list[str] = []
    warnings: list[str] = []
    assignment = parse_assignment(title)
    if assignment is None:
        warnings.append(
            "PR title must start with [ID] or [ops-name] (e.g. [11.004] or "
            "[ops-repository-governance]) followed by a description -- see "
            "AGENTS.md handoff rules. Legacy titles are warned, not blocked.")
        return errors, warnings
    this_created = _parse_ts(created_at)
    for other in pulls:
        if other.get("number") == number:
            continue
        if parse_assignment(other.get("title") or "") != assignment:
            continue
        ref = f"#{other.get('number')} ({other.get('head')} -> {other.get('base')})"
        if other.get("base") != base_ref:
            warnings.append(
                f"Assignment [{assignment}] is also claimed by stacked PR {ref} "
                "(different base -- legitimate stacked chain; keep bases explicit)")
            continue
        other_created = _parse_ts(other.get("created_at") or "")
        if this_created is not None and other_created is not None \
                and (other_created, other["number"]) > (this_created, number):
            warnings.append(
                f"Assignment [{assignment}] same-base duplicate {ref} was opened "
                "after this PR -- this PR is the earlier claim; the later PR will fail")
            continue
        errors.append(
            f"Assignment [{assignment}] is already claimed by earlier open PR {ref} "
            "against the same base. One authoritative PR per assignment per base: "
            "continue/reuse that PR, recover its unique work, or stack explicitly "
            "on a different base with 'Depends on #NN'.")
    return errors, warnings


def cmd_duplicate(args) -> int:
    fetcher = gh_page_fetcher(args.repo, "pulls?state=open")
    raw, fetch_errors = fetch_all(fetcher, "pulls?state=open")
    if fetch_errors:
        for error in fetch_errors:
            print(f"::error::Duplicate-assignment check could not verify open PRs: {error}",
                  file=sys.stderr)
        return 1
    pulls = [map_pull(item) for item in raw if isinstance(item, dict)]
    errors, warnings = duplicate_findings(
        args.title, args.number, args.base_ref, args.created_at, pulls)
    assignment = parse_assignment(args.title)
    if assignment:
        print(f"Assignment ID accepted: {assignment}")
    for warning in warnings:
        print(f"::warning::{warning}")
    for error in errors:
        print(f"::error::{error}")
    return 1 if errors else 0


# --------------------------------------------------------------------------
# large-file gate + maintainer-gated exceptions
# --------------------------------------------------------------------------

def is_exception(path: str, exceptions: dict) -> bool:
    return any(path == prefix or path.startswith(prefix.rstrip("/") + "/")
               for prefix in exceptions)


def large_file_findings(changed_with_sizes, exceptions):
    """changed_with_sizes: iterable of (path, size_bytes)."""
    errors: list[str] = []
    warnings: list[str] = []
    for path, size in changed_with_sizes:
        mib = size // (1024 * 1024)
        if is_exception(path, exceptions):
            justification = next(
                (text for prefix, text in exceptions.items()
                 if path == prefix or path.startswith(prefix.rstrip("/") + "/")), "")
            warnings.append(
                f"CHANGED file is covered by a reviewed large-file exception "
                f"({mib} MiB): {path} -- justification: {justification}")
            continue
        if size > FAIL_BYTES:
            errors.append(
                f"Changed file exceeds 10 MiB ({mib} MiB): {path} -- use Git LFS, "
                "external storage, or a maintainer-approved justified exception in "
                f"{EXCEPTIONS_PATH}. Note: everything under assets/ ships in the "
                "portable bundle (scripts/package_runtime_manifest.py); decks and "
                "docs belong under docs/, not assets/.")
        elif size > WARN_BYTES:
            warnings.append(
                f"Changed file is large ({mib} MiB): {path} -- justify in the PR, "
                "move to external storage, or add a maintainer-approved exception.")
    return errors, warnings


def has_maintainer_approval(labels, reviews, owner: str) -> bool:
    if any(label in ("maintainer-approved", "maintainer-review") for label in labels):
        return True
    for review in reviews or []:
        if review.get("state") != "APPROVED":
            continue
        if review.get("author_association") in ("OWNER", "MEMBER", "COLLABORATOR"):
            return True
        login = ((review.get("user") or {}).get("login") or "")
        if owner and login == owner:
            return True
    return False


def _git_text(*git_args) -> str:
    result = subprocess.run(["git", *git_args], capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else ""


def _fetch_pr_approval_context(repo: str, number: int):
    def gh_json(suffix: str):
        result = subprocess.run(
            ["gh", "api", f"repos/{repo}/{suffix}"], capture_output=True, text=True)
        if result.returncode != 0:
            detail = (result.stderr or "").strip().splitlines()
            raise GovernanceError(
                f"GitHub API failed for {suffix}: {detail[0] if detail else 'unknown error'}")
        return json.loads(result.stdout)
    pr = gh_json(f"pulls/{number}")
    labels = [label.get("name", "") for label in pr.get("labels") or []
              if isinstance(label, dict)]
    reviews = gh_json(f"pulls/{number}/reviews")
    return labels, reviews if isinstance(reviews, list) else []


def cmd_large_files(args) -> int:
    errors: list[str] = []
    warnings: list[str] = []
    head_text = ""
    if os.path.isfile(args.exceptions):
        with open(args.exceptions, encoding="utf-8", errors="surrogateescape") as fh:
            head_text = fh.read()
    exceptions, format_errors = parse_exceptions(head_text)
    errors.extend(format_errors)

    base_text = _git_text("show", f"{args.base_sha}:{args.exceptions}")
    base_entries, _ = parse_exceptions(base_text)
    new_entries = {path: text for path, text in exceptions.items()
                   if path not in base_entries}
    if new_entries:
        owner = args.repo.split("/", 1)[0]
        try:
            labels, reviews = _fetch_pr_approval_context(args.repo, args.number)
        except (GovernanceError, json.JSONDecodeError) as exc:
            errors.append(
                f"Could not verify maintainer approval for new large-file "
                f"exception(s) {sorted(new_entries)}: {exc}")
        else:
            if not has_maintainer_approval(labels, reviews, owner):
                errors.append(
                    "New large-file exception(s) require maintainer review and "
                    f"cannot self-authorize: {sorted(new_entries)}. A maintainer "
                    "must approve the PR or apply the 'maintainer-approved' label "
                    "(see .github/governance-file-exceptions.txt).")
            else:
                warnings.append(
                    "Maintainer-approved large-file exception(s) present: "
                    f"{sorted(new_entries)}")

    raw = subprocess.run(
        ["git", "diff", "--find-renames", "--diff-filter=AM", "--name-only", "-z",
         args.base_sha, "HEAD", "--"], capture_output=True)
    if raw.returncode != 0:
        print(f"::error::Large-file check could not diff {args.base_sha}..HEAD",
              file=sys.stderr)
        return 1
    changed = []
    for path in raw.stdout.decode("utf-8", errors="surrogateescape").split("\0"):
        if path and os.path.isfile(path):
            try:
                changed.append((path, os.path.getsize(path)))
            except OSError:
                changed.append((path, 0))
    file_errors, file_warnings = large_file_findings(changed, exceptions)
    errors.extend(file_errors)
    warnings.extend(file_warnings)
    for warning in warnings:
        print(f"::warning::{warning}")
    for error in errors:
        print(f"::error::{error}")
    return 1 if errors else 0


# --------------------------------------------------------------------------
# weekly inventory (fail-loud, report-only)
# --------------------------------------------------------------------------

def _age_days(ts: str, now: datetime):
    parsed = _parse_ts(ts)
    return (now - parsed).days if parsed else -1


def inventory_report(pulls, branch_names, preserved, errors, now=None) -> str:
    now = now or datetime.now(timezone.utc)
    out: list[str] = []
    out.append(f"# Repository inventory -- {now:%Y-%m-%d}")
    out.append("")
    if errors:
        out.append("INVENTORY INCOMPLETE -- the counts below are partial and must "
                   "not be read as zero problems:")
        for error in errors:
            out.append(f"- ERROR: {error}")
        out.append("")
    preserved_existing = sorted(preserved & set(branch_names))
    out.append(f"Branches: {len(branch_names)} (reported) · Open PRs: {len(pulls)} "
               f"(reported) · Preserved-code branches awaiting disposition: "
               f"{len(preserved_existing)}")
    out.append("")
    out.append("## Duplicate assignment claims (same [ID]/[ops-name] in >1 open PR)")
    groups: dict[str, list] = {}
    for pr in pulls:
        assignment = parse_assignment(pr.get("title") or "")
        if assignment:
            groups.setdefault(assignment, []).append(pr)
        elif (pr.get("title") or "").startswith("["):
            groups.setdefault("(malformed bracket title)", []).append(pr)
    dups = {key: value for key, value in groups.items() if len(value) > 1}
    if not dups:
        out.append("- none" + (" (UNVERIFIED -- inventory incomplete)" if errors else ""))
    for task_id, items in sorted(dups.items()):
        out.append(f"- [{task_id}]")
        for pr in items:
            out.append(f"  - #{pr['number']} draft={pr['draft']} "
                       f"{pr['head']} -> {pr['base']} -- {pr['title']}")
        out.append("  - Action: select one authoritative PR per base; recover unique "
                   "work from the others, then close superseded PRs (stacked chains "
                   "with distinct bases may be legitimate -- judge by base refs above).")
    out.append("")
    out.append("## Stale PRs (no update >30 days) -- individual list, never auto-close")
    stale = [pr for pr in pulls if _age_days(pr.get("updated_at") or "", now) > 30]
    if not stale:
        out.append("- none" + (" (UNVERIFIED -- inventory incomplete)" if errors else ""))
    for pr in stale:
        out.append(f"- #{pr['number']} ({_age_days(pr['updated_at'], now)}d) "
                   f"draft={pr['draft']} branch={pr['head']} "
                   f"labels=[{','.join(pr.get('labels') or [])}] -- {pr['title']}")
    out.append("")
    out.append("## Blocked PRs (label: blocked) -- each must state exact blocker + "
               "resumption condition in its return")
    blocked = [pr for pr in pulls if "blocked" in (pr.get("labels") or [])]
    if not blocked:
        out.append("- none" + (" (UNVERIFIED -- inventory incomplete)" if errors else ""))
    for pr in blocked:
        out.append(f"- #{pr['number']} draft={pr['draft']} branch={pr['head']} -- {pr['title']}")
    out.append("")
    out.append("## Orphan branches (no open PR references them)")
    refs = set()
    for pr in pulls:
        refs.add(pr.get("head"))
        refs.add(pr.get("base"))
    if preserved_existing:
        out.append("### Preserved unique-code branches awaiting integrator disposition "
                   "(documented in the archive addendum)")
        for branch in preserved_existing:
            out.append(f"- {branch}")
    orphans = sorted(set(branch_names) - refs - preserved - {"main"})
    if orphans:
        out.append("### True orphans (no PR, no documented disposition) -- assign a "
                   "disposition: integrate via PR, archive-tag + delete, or record purpose")
        for branch in orphans:
            out.append(f"- {branch}")
    if not preserved_existing and not orphans:
        out.append("- none" + (" (UNVERIFIED -- inventory incomplete)" if errors else ""))
    out.append("")
    out.append("Report only -- nothing here auto-closes, deletes, or merges. "
               "See docs/development/REPOSITORY_GOVERNANCE.md.")
    return "\n".join(out) + "\n"


def load_preserved(path: str):
    """Return (preserved_branch_names, errors). An unreadable manifest is an error."""
    try:
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        return set(), [f"Could not read preserved-branch manifest {path}: {exc}"]
    entries = payload.get("preserved_code_branches") if isinstance(payload, dict) else None
    if not isinstance(entries, list):
        return set(), [f"Preserved-branch manifest {path} has no preserved_code_branches list"]
    return {entry["branch"] for entry in entries
            if isinstance(entry, dict) and entry.get("branch")}, []


def cmd_inventory(args) -> int:
    errors: list[str] = []
    raw_pulls, pull_errors = fetch_all(
        gh_page_fetcher(args.repo, "pulls?state=open"), "pulls?state=open")
    errors.extend(pull_errors)
    raw_branches, branch_errors = fetch_all(
        gh_page_fetcher(args.repo, "branches"), "branches")
    errors.extend(branch_errors)
    pulls = [map_pull(item) for item in raw_pulls if isinstance(item, dict)]
    branch_names = [item["name"] for item in raw_branches
                    if isinstance(item, dict) and item.get("name")]
    preserved, preserved_errors = load_preserved(args.preserved_file)
    errors.extend(preserved_errors)
    report = inventory_report(pulls, branch_names, preserved, errors)
    with open(args.output, "w", encoding="utf-8") as fh:
        fh.write(report)
    print(report, end="")
    if errors:
        print("::error::Repository inventory is INCOMPLETE (see report); "
              "failing loudly instead of reporting zero problems.")
        return 1
    return 0


# --------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    dup = sub.add_parser("duplicate", help="Duplicate-assignment enforcement for one PR")
    dup.add_argument("--repo", required=True)
    dup.add_argument("--number", type=int, required=True)
    dup.add_argument("--title", required=True)
    dup.add_argument("--base-ref", required=True)
    dup.add_argument("--created-at", required=True)
    dup.set_defaults(func=cmd_duplicate)

    large = sub.add_parser("large-files", help="Large-file gate with maintainer-gated exceptions")
    large.add_argument("--base-sha", required=True)
    large.add_argument("--repo", required=True)
    large.add_argument("--number", type=int, required=True)
    large.add_argument("--exceptions", default=EXCEPTIONS_PATH)
    large.set_defaults(func=cmd_large_files)

    inv = sub.add_parser("inventory", help="Weekly fail-loud inventory report")
    inv.add_argument("--repo", required=True)
    inv.add_argument("--preserved-file",
                     default="docs/development/branch-archive-addendum-2026-12-26.json")
    inv.add_argument("--output", default="/tmp/repository-inventory.md")
    inv.set_defaults(func=cmd_inventory)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
