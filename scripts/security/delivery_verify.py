#!/usr/bin/env python3
"""Shared identity gate for ``Verify delivery on main``.

Forge assignment PRs are verified by ``finish.py`` against their committed
return. GitHub's Dependabot account (immutable ID 49699333) opens dependency
maintenance PRs that carry no assignment report, so ``finish.py`` cannot
verify them; their security, policy and build evidence comes from the
security gate, dependency diff, required-return and Full App build checks
that already ran on the PR. This module decides which verified merges the
delivery workflow should route to ``finish.py`` without trusting any PR
title, label, branch name or authored text.
"""
import argparse
import json
import re
import subprocess
import sys

REPO = "Enigmaticzain/szm_forge"
DEPENDABOT_ID = 49699333
DEPENDABOT_LOGIN = "dependabot[bot]"
DEPENDABOT_TYPE = "Bot"
SHA = re.compile(r"^[0-9a-f]{40}$")


def dependabot(user):
    """Only GitHub's immutable Dependabot bot identity qualifies."""
    return (isinstance(user, dict)
            and user.get("id") == DEPENDABOT_ID
            and user.get("login") == DEPENDABOT_LOGIN
            and user.get("type") == DEPENDABOT_TYPE)


def select_pr(payload, merge_sha):
    """Return the single PR merged by *merge_sha*, or None.

    Identity is taken from the GitHub API payload, never from the PR title,
    body, labels or branch. Any ambiguity returns None so ``finish.py``
    handles the merge according to the normal assignment rules.
    """
    if not SHA.fullmatch(merge_sha or ""):
        raise ValueError("Invalid merge SHA")
    if not isinstance(payload, list):
        raise ValueError("Expected a list of merged pull requests")
    matches = [row for row in payload
               if isinstance(row, dict)
               and row.get("merge_commit_sha") == merge_sha
               and isinstance(row.get("base"), dict)
               and row["base"].get("ref") == "main"]
    if len(matches) != 1:
        return None
    return matches[0]


def is_bot_dependency_merge(payload, merge_sha):
    """True only for the exact Dependabot account on a single main merge."""
    pr = select_pr(payload, merge_sha)
    return bool(pr and dependabot(pr.get("user")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--merge", required=True, help="Verified main merge commit SHA")
    parser.add_argument("--payload", help="Path to the GitHub API JSON payload (default: stdin)")
    args = parser.parse_args()
    text = (open(args.payload, encoding="utf-8").read() if args.payload
            else sys.stdin.read())
    payload = json.loads(text)
    is_bot = is_bot_dependency_merge(payload, args.merge)
    if is_bot:
        print("Dependabot dependency merge verified by protected CI on its PR; "
              "no Forge assignment return is required.")
    else:
        pr = select_pr(payload, args.merge)
        if pr is not None:
            number = pr.get("number")
            if isinstance(number, int) and number > 0:
                print(number)
    return 0 if is_bot else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        sys.exit(f"CHECK · {exc}")
