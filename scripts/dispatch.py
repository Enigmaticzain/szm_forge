"""Working revisions and resumable assignment packets. Never issue owner decisions."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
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


def remote_status(item, receipts=None):
    """Read only bounded, schema-checked statuses. Never execute a command from a PR.

    With ``receipts`` from the ownership ledger, a ready result only counts as submitted
    when its evidence is the recorded submission.
    """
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
            evidence = row.get("ownership")
            if receipts is not None and (not evidence or receipts.get(key) != evidence):
                return "unowned"
        return row["status"]
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return "inspect"


def snapshot(root, n, keys, base, *, live=False, receipts=None):
    """A submitted blocker goes to the integrator for recovery. It never passes the work.

    ``receipts`` is a function that reads the recorded submissions. It runs after the PR list,
    because a worker records first and pushes second.
    """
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
    recorded = receipts() if pending and receipts else None
    with ThreadPoolExecutor(max_workers=4) as workers:
        for (key, _, _), status in zip(pending, workers.map(lambda item: remote_status(item, recorded), pending)):
            rows[key]["state"] = status
    return rows


def next_work(root, batches, products, *, live=False, signed=False, claims=None, receipts=None):
    """Select one stage. Open submissions can trigger review, never a product promotion.

    ``claims`` holds the live ownership from ``claims.ClaimManager``: a mapping of
    assignment to its public details, or just the IDs. A claimed assignment has an
    active worker. It is never issued again and it keeps its batch open, whatever
    its open PR says, until the owner releases it or its return is on main.
    """
    held = dict(claims) if hasattr(claims, "keys") else {key: None for key in claims or ()}

    def mark(rows, keys):
        for key in keys:
            if key in held and rows[key]["state"] != "published":
                rows[key].update(reported=rows[key]["state"], state="claimed", claim=held[key])
        return rows

    last = max(products)
    if last == max(batches):
        lead = f"{last}B.001"
        if signed:
            return None, [], {}
        if lead in held:
            return f"{last}B", [], mark({lead: {"state": "integrate", "prs": []}}, [lead])
        return f"{last}B", [lead], {}
    number = last + 1
    keys = batches[number]
    rows = mark(snapshot(root, number, keys, products[last], live=live, receipts=receipts), keys)
    remaining = [k for k in keys if rows[k]["state"] not in ("ready", "blocked", "published")]
    # Reissue blocked workers while siblings are still running. When the full batch
    # has returned, the lead owns recovery of every unresolved row in one place.
    if remaining:
        return str(number), [k for k in keys if rows[k]["state"] not in ("ready", "published", "claimed")], rows
    lead = f"{number}B.001"
    if live or lead in held:
        checkpoint = snapshot(root, number, [lead], products[last], live=live, receipts=receipts)[lead]
        if checkpoint["prs"] or lead in held:
            rows[lead] = checkpoint
    if lead in held:
        mark(rows, [lead])
        if rows[lead]["state"] == "claimed":
            return f"{number}B", [], rows
    return f"{number}B", [lead], rows


def owner_text(key, row):
    """Public description of the live owner. Contains no credential."""
    claim = row.get("claim") or {}
    if not claim:
        return f"{key} is claimed by an active session"
    until = datetime.fromtimestamp(claim["expires_at"], timezone.utc).strftime("%Y-%m-%d %H:%MZ")
    return f"{key} is claimed by {claim['holder']}, session {claim['session_id']}, branch {claim['branch']}, until {until}"


def waiting(label, rows):
    """Explain a stage that has nothing to issue because every open ID has an owner."""
    held = [owner_text(key, row) for key, row in rows.items() if row["state"] == "claimed"]
    return (f"Batch {label} has active owners and nothing new to issue. Do not start their work or the integration.\n"
            + "".join(f"- {text}\n" for text in held)
            + "An owner continues with plan.py --resume ID, hands over with claims.py transfer, or releases when done. "
              "An expired claim is issued again automatically.")


def recovery(key, row):
    refs = ", ".join(f"{LINK}/pull/{p['number']} at {p['head']}" for p in row["prs"])
    if row["state"] == "published":
        return f"{key} · Return on main. Preserve it, verify integration and reuse the result. No new worker.\n"
    action = {"blocked": "Resume the reported blocker and retry on the issued source",
              "refresh-evidence": "Keep existing results and complete the missing criteria on this PR",
              "unowned": "Claim this assignment, continue this PR and stamp the tested result again. Its ready return "
                         "has no recorded ownership",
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


def summary(label, keys, rows, product, warning=""):
    lines = ["# SZM Forge · " + (f"Batch {label}" if label else "Plan complete"), "",
             f"Working revision `{product}`. No acceptance or release is implied.", "",
             "One owner per ID. Each linked PR stays with its current owner. Never dispatch a duplicate.",
             "A packet supplies the development revision. Check Verify delivery on main before relying on a merged batch.",
             "If this is a B batch, one integrator recovers every blocked or failed result.", "",
             *([f"**PREVIEW ONLY.** {warning}", ""] if warning else []),
             "| ID | Action | Existing PRs |", "|---|---|---|"]
    for key in keys:
        row = rows.get(key, {"state": "integrate", "prs": []})
        urls = " ".join(f"[#{p['number']}]({LINK}/pull/{p['number']})" for p in row["prs"])
        action = {"blocked": "Resume and retest", "check-local": "Check local work and start",
                  "working": "Continue current PR", "unowned": "Claim, continue current PR and stamp again",
                  "integrate": "Integrate and review"}.get(row["state"], row["state"])
        lines.append(f"| {key} | {action} | {urls} |")
    held = [owner_text(key, row) for key, row in rows.items() if row["state"] == "claimed"]
    if held:
        lines.extend(["", "## Active owners. Do not dispatch these again", ""])
        lines.extend(f"- {text}" for text in held)
    queue = [(key, p["number"]) for key, row in rows.items() if row["state"] == "ready" for p in row["prs"]]
    if queue:
        lines.extend(["", "## Keep these PRs with their current owners through review and merge", ""])
        for key, number in queue:
            lines.append(f"- {key} · [#{number}]({LINK}/pull/{number}) · `python3 -B scripts/finish.py {number}`")
    lines.extend(["", "Download the assignment packet from this run. It contains one prompt per active ID "
                  "and the worker status matrix. Confirm the current SHA before editing."])
    return "\n".join(lines) + "\n"


def export(folder, label, keys, rows, product, prompts, warning=""):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    returns.require(not any(folder.iterdir()), "Use an empty output directory for the dispatch packet")
    data = dict(batch=label, product_sha=product, assignments=keys, workers=rows)
    (folder / "status.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    (folder / "README.md").write_text(summary(label, keys, rows, product, warning), encoding="utf-8")
    for key, prompt in zip(keys, prompts):
        (folder / f"{key}.md").write_text(prompt + "\n", encoding="utf-8")
