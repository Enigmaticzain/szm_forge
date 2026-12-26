#!/usr/bin/env python3
"""Read every open Set 11 worker PR from GitHub and judge it with the repository's own submission rule.

Read-only. It fetches PR heads as Git objects and never changes a PR, a branch or the ledger.

    python3 -B docs/reports/ops-readiness-2027-continuation/set11_reconciliation.py --json FILE
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from scripts import claims, dispatch, plan, returns  # noqa: E402

GOOD = {"SUCCESS", "NEUTRAL", "SKIPPED"}
FIELDS = "number,title,headRefName,headRefOid,baseRefName,isDraft,createdAt,updatedAt,mergeable,statusCheckRollup," \
         "comments,reviews,commits"


def attempt(rule, *args, **kw):
    """None when the rule holds, else its message."""
    try:
        rule(*args, **kw)
    except (ValueError, subprocess.SubprocessError) as exc:
        return str(exc)
    return None


def examine(key, pr, receipts, issued):
    returns.obtain(pr.head)
    live = json.loads(subprocess.check_output(["gh", "pr", "view", str(pr.number), "-R", returns.REPO, "--json", FIELDS]))
    returns.require(live["headRefOid"] == pr.head, f"#{pr.number} moved during the read. Run again.")
    runs = {}
    for run in live["statusCheckRollup"]:
        name = run.get("name") or run.get("context")
        state = (run.get("conclusion") or run.get("state") or run.get("status") or "PENDING").upper()
        if runs.get(name, "SUCCESS") in GOOD:
            runs[name] = state
    fork = returns.git("merge-base", "origin/main", pr.head)
    files = [f for f in returns.git("diff", "--no-renames", "--name-only", "-z", f"{fork}..{pr.head}").split("\0") if f]
    row = dict(number=pr.number, branch=pr.branch, head=pr.head, draft=pr.draft, target=pr.target,
               created=live["createdAt"], updated=live["updatedAt"], mergeable=live["mergeable"],
               commits=len(live["commits"]), comments=len(live["comments"]), reviews=len(live["reviews"]),
               fork_point=fork, contains_source=returns.contains(dispatch.SOURCE, pr.head),
               files=len(files), product_files=[f for f in files if not f.startswith("docs/reports/")],
               failing_checks=sorted(name for name, state in runs.items() if state not in GOOD),
               dispatch=str(dispatch.remote_status((key, pr.head, issued), receipts, pr)))
    raw = subprocess.run(["git", "show", f"{pr.head}:{returns.path(key)}"], capture_output=True)
    if raw.returncode:
        return row | dict(status=None, problem=f"No {returns.path(key)} on this head")
    data = json.loads(raw.stdout)
    checks = data.get("checks") or []
    rows = {tag: [c for c in checks if str(c.get("expected", "")).startswith(tag + " ")]
            for tag in returns.checklist(key)}
    results = [c.get("result") for c in checks]
    return row | dict(
        status=data.get("status"), base=data.get("base"), tested=data.get("tested"), owner=data.get("owner"),
        next_owner=data.get("next_owner"), remaining=data.get("remaining"), results={r: results.count(r) for r in sorted(set(map(str, results)))},
        brief_rows={tag: [c["result"] for c in found] or ["missing"] for tag, found in rows.items()},
        schema=attempt(returns.validate, data, key),
        coverage=attempt(returns.coverage, data, returns.checklist(key)) if data.get("status") == "ready" else "not ready",
        history=attempt(returns.verify_git, data, pr.head),
        ownership=attempt(returns.check_ownership, data, pr.branch, receipts) if data.get("status") == "ready" else "not ready")


def main():
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("--json", type=Path, required=True)
    args = cli.parse_args()
    keys = plan.set_keys(11, plan.read_jobs())
    manager = claims.open_manager(ROOT)
    receipts, found = manager.receipts(), returns.pull_requests()
    pulls = {key: [examine(key, pr, receipts, dispatch.SOURCE) for pr in sorted(found.get(key, []))] for key in keys}
    report = dict(read_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), main=returns.git("rev-parse", "origin/main"),
                  issued_base=dispatch.SOURCE, ledger_active=not manager.store.inactive, receipts=len(receipts),
                  open_prs=sum(map(len, pulls.values())), missing=[key for key in keys if not pulls[key]],
                  duplicates={key: [r["number"] for r in rows] for key, rows in pulls.items() if len(rows) > 1},
                  published=[key for key in keys if returns.main_blobs(ROOT, [returns.path(key)]) != [None]], assignments=pulls)
    args.json.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{report['open_prs']} open PRs cover {len(keys) - len(report['missing'])} of {len(keys)} assignments. Missing {report['missing']}. "
          f"Duplicates {report['duplicates']}.")


if __name__ == "__main__":
    main()
