"""Working revisions and resumable assignment packets. Never issue owner decisions."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys

if __package__:
    from . import returns
else:
    import returns

# Stable across new docs, plan changes and worker PR merges. The archive is a separate identity.
FIRST_BATCH = 11
SOURCE = "6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd"
ARCHIVE = "b820db30d80e690c9a2c93386ebfff835a00dc05"
LINK = "https://github.com/Enigmaticzain/szm_forge"


def anchor(git_ok):
    for before, after in ((ARCHIVE, SOURCE), (SOURCE, "origin/main")):
        returns.require(git_ok("merge-base", "--is-ancestor", before, after),
                        "Fetch full main history with scripts/resume.sh. Cannot verify the Set 11 source.")
    return SOURCE


def working(root, batches, git_ok, *, published=True):
    """Read the regular integration reports. A pending formal review cannot deadlock development."""
    pin = anchor(git_ok)
    products = {FIRST_BATCH - 1: pin}
    for n in range(FIRST_BATCH, max(batches) + 1):
        task = f"{n}B.001"
        file = root / returns.path(task)
        if not file.is_file():
            break
        row = returns.validate(returns.parse(file.read_bytes()), task)
        if row["status"] != "ready":
            break
        previous = products[n - 1]
        tested = row["tested"]
        tip = "origin/main" if published else "HEAD"
        returns.require(row["base"] == previous, f"{task} needs the issued base {previous}")
        returns.require(tested != previous and git_ok("merge-base", "--is-ancestor", previous, tested)
                        and git_ok("merge-base", "--is-ancestor", tested, tip),
                        f"{task} needs a new tested descendant on {tip}. Keep the return working during repairs.")
        returns.require_batch(root, n, batches[n], previous, published)
        products[n] = tested
    return products


def remote_status(item):
    """Read only bounded, schema-checked statuses. Never execute a command from a PR."""
    key, sha, base = item
    try:
        result = subprocess.run(
            ["gh", "api", f"repos/{returns.REPO}/contents/{returns.path(key)}?ref={sha}",
             "-H", "Accept: application/vnd.github.raw+json"],
            capture_output=True, timeout=15)
        if result.returncode:
            return "inspect"
        row = returns.validate(returns.parse(result.stdout), key)
        if row["base"] != base:
            return "wrong-base"
        if row["status"] == "ready":
            try:
                returns.coverage(row, returns.checklist(key))
            except ValueError:
                return "refresh-evidence"
        return row["status"]
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return "inspect"


def snapshot(root, n, keys, base, *, live=False):
    """A submitted blocker goes to the integrator for recovery. It never passes the work."""
    found = {}
    if live:
        try:
            found = returns.pull_requests()
        except (OSError, ValueError, subprocess.SubprocessError):
            print("GitHub unavailable. Using local returns. Check open PRs before assigning.", file=sys.stderr)
    rows = {}
    pending = []
    for key in keys:
        file = root / returns.path(key)
        status = "check-local"
        if file.is_file():
            row = returns.validate(returns.parse(file.read_bytes()), key)
            status = row["status"] if row["base"] == base else "wrong-base"
            if status == "ready":
                status = "published"
        prs = found.get(key, [])
        if status != "published":
            if len(prs) > 1:
                status = "reconcile"
            elif prs:
                pending.append((key, prs[0][1], base))
        rows[key] = {"state": status, "prs": [{"number": number, "head": sha} for number, sha, _ in prs]}
    with ThreadPoolExecutor(max_workers=4) as workers:
        for (key, _, _), status in zip(pending, workers.map(remote_status, pending)):
            rows[key]["state"] = status
    return rows


def next_work(root, batches, products, *, live=False, signed=False, claims=None):
    """Select one stage. Open submissions can trigger review, never a product promotion.

    ``claims`` (optional): set/dict of actively claimed assignment IDs
    from ``scripts.claims.ClaimManager.active_assignments()``. Claimed
    work is already in progress under a session and must not be
    re-issued to a second agent -- the duplicate-dispatch failure the
    claim layer exists to prevent.
    """
    last = max(products)
    if last == max(batches):
        return (None, [], {}) if signed else (f"{last}B", [f"{last}B.001"], {})
    number = last + 1
    keys = batches[number]
    if claims:
        claimed = set(claims)
        rows = snapshot(root, number, [k for k in keys if k not in claimed], products[last], live=live) if any(k not in claimed for k in keys) else {}
        for k in claimed:
            if k in keys:
                rows.setdefault(k, {"state": "claimed", "prs": []})
        keys = [k for k in keys if rows.get(k, {}).get("state") != "claimed"]
        if not keys:
            return str(number), [], rows
    else:
        rows = snapshot(root, number, keys, products[last], live=live)
    remaining = [k for k in keys if rows[k]["state"] not in ("ready", "blocked", "published")]
    # Reissue blocked workers while siblings are still running. When the full batch
    # has returned, the lead owns recovery of every unresolved row in one place.
    if remaining:
        return str(number), [k for k in keys if rows[k]["state"] not in ("ready", "published")], rows
    lead = f"{number}B.001"
    if live:
        checkpoint = snapshot(root, number, [lead], products[last], live=True)[lead]
        if checkpoint["prs"]:
            rows[lead] = checkpoint
    return f"{number}B", [lead], rows


def recovery(key, row):
    refs = ", ".join(f"{LINK}/pull/{p['number']} at {p['head']}" for p in row["prs"])
    if row["state"] == "published":
        return f"{key} · Return on main. Preserve it, verify integration and reuse the result. No new worker.\n"
    action = {"blocked": "Resume the reported blocker and retry on the issued source",
              "refresh-evidence": "Keep existing results and complete the missing criteria on this PR",
              "ready": "Independently review the submitted result",
              "check-local": "Check for local edits and continue this assignment",
              "reconcile": "Reconcile the competing submissions"}.get(row["state"], "Continue existing work")
    prefix = f"{key} · {action}. " + (f"Inspect {refs}. " if refs else "")
    if len(row["prs"]) == 1:
        prefix += f"Track this PR with python3 -B \"$CONTROL/scripts/finish.py\" {row['prs'][0]['number']}. "
    return (prefix + "Preserve local edits and the existing PR. Read the prior return as history. "
            "Replace obsolete waiting instructions with the current brief. Continue the assigned checks. "
            "For missing hardware or provider access, finish independent checks and record only the remaining "
            "cases for the integrator. Never request a missing signoff file from the user.\n")


def summary(label, keys, rows, product):
    lines = ["# SZM Forge · " + (f"Batch {label}" if label else "Plan complete"), "",
             f"Working revision `{product}`. No acceptance or release is implied.", "",
             "One owner per ID. Each linked PR stays with its current owner. Never dispatch a duplicate.",
             "A packet supplies the development revision. Check Verify delivery on main before relying on a merged batch.",
             "If this is a B batch, one integrator recovers every blocked or failed result.", "",
             "| ID | Action | Existing PRs |", "|---|---|---|"]
    for key in keys:
        row = rows.get(key, {"state": "integrate", "prs": []})
        urls = " ".join(f"[#{p['number']}]({LINK}/pull/{p['number']})" for p in row["prs"])
        action = {"blocked": "Resume and retest", "check-local": "Check local work and start",
                  "working": "Continue current PR", "integrate": "Integrate and review"}.get(row["state"], row["state"])
        lines.append(f"| {key} | {action} | {urls} |")
    queue = [(key, p["number"]) for key, row in rows.items() if row["state"] == "ready" for p in row["prs"]]
    if queue:
        lines.extend(["", "## Keep these PRs with their current owners through review and merge", ""])
        for key, number in queue:
            lines.append(f"- {key} · [#{number}]({LINK}/pull/{number}) · `python3 -B scripts/finish.py {number}`")
    lines.extend(["", "Download the assignment packet from this run. It contains one prompt per active ID "
                  "and the worker status matrix. Confirm the current SHA before editing."])
    return "\n".join(lines) + "\n"


def export(folder, label, keys, rows, product, prompts):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    returns.require(not any(folder.iterdir()), "Use an empty output directory for the dispatch packet")
    data = dict(batch=label, product_sha=product, assignments=keys, workers=rows)
    (folder / "status.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    (folder / "README.md").write_text(summary(label, keys, rows, product), encoding="utf-8")
    for key, prompt in zip(keys, prompts):
        (folder / f"{key}.md").write_text(prompt + "\n", encoding="utf-8")
