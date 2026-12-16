#!/usr/bin/env python3
"""One-time Git reference maintenance: preserve history; never delete feature branches."""
import json
import os
import subprocess

REPO = "Enigmaticzain/szm_forge"
REF = "archive/branch-snapshot-2026-12-16"
SHA = "9e88e14cb954b4e65eb4ad0f119684b81b984842"
MAIN = "f97469811e95b8737da01b3d5977d121c1d7c639"

def run(*cmd):
    return subprocess.run(cmd, check=True, text=True, capture_output=True).stdout.strip()

def refs():
    return dict((ref, sha) for sha, ref in
                (line.split("\t") for line in run("git", "ls-remote", "--heads", "--tags", "origin").splitlines()))

def main():
    if os.environ.get("GITHUB_REPOSITORY") != REPO or os.environ.get("GITHUB_ACTOR") != "Enigmaticzain":
        raise RuntimeError("Wrong owner or repository")
    if os.environ.get("ARCHIVE_SHA") != SHA or os.environ.get("ARCHIVE_REF") != REF:
        raise RuntimeError("Wrong archive identity")
    branch = "refs/heads/" + REF
    tag = "refs/tags/" + REF
    before = refs()
    if before.get("refs/heads/main") != os.environ["EXPECTED_MAIN"]:
        raise RuntimeError("Main moved; no changes")
    if before.get(branch) != SHA:
        raise RuntimeError("Temporary archive branch moved; no changes")
    if tag in before and before[tag] != SHA:
        raise RuntimeError("Archive tag already exists with different identity")
    manifest = json.loads(run("gh", "api", f"repos/{REPO}/contents/branches.json?ref={SHA}",
                              "--jq", ".content").replace("\n", "") and
                          run("gh", "api", f"repos/{REPO}/contents/branches.json?ref={SHA}",
                              "-H", "Accept: application/vnd.github.raw+json"))
    commit = json.loads(run("gh", "api", f"repos/{REPO}/git/commits/{SHA}"))
    parents = {p["sha"] for p in commit["parents"]}
    expected = {x["sha"] for x in manifest["branches"]} | set(manifest["previously_pruned"].values())
    if manifest["repository"] != REPO or manifest["main"] != MAIN or expected != parents or len(expected) != 82:
        raise RuntimeError("Archive graph does not preserve every recorded tip")
    if tag not in before:
        run("gh", "api", "--method", "POST", f"repos/{REPO}/git/refs", "-f", f"ref={tag}", "-f", f"sha={SHA}")
    after_tag = refs()
    if after_tag.get(tag) != SHA:
        raise RuntimeError("Archive tag did not verify; temporary branch retained")
    prs = json.loads(run("gh", "pr", "list", "--repo", REPO, "--state", "open", "--limit", "1000", "--json", "headRefName,baseRefName"))
    if len(prs) >= 1000 or any(REF in (p["headRefName"],p["baseRefName"]) for p in prs):
        raise RuntimeError("Temporary branch may be referenced by open PR; retained")
    if after_tag.get(branch) != SHA or after_tag.get("refs/heads/main") != os.environ["EXPECTED_MAIN"]:
        raise RuntimeError("Concurrent state change; temporary branch retained")
    # Only the temporary archive ref is removed, after a distinct tag retains
    # the very same object. All actual development refs remain untouched.
    run("git", "push", "--force-with-lease="+branch+":"+SHA, "origin", ":"+branch)
    final = refs()
    if final.get(tag) != SHA or branch in final:
        raise RuntimeError("Archive tag/branch final verification failed")
    print(f"VERIFIED {tag}: {SHA}; {len(expected)} original branch tips retained in its parent graph.")
    print("Temporary archive branch removed; no source branch deleted by this job.")
    # Read-only classification of exact current branch tips. No subsequent
    # branch deletions are performed here; branch name links need review.
    product = "86967f4b900bfefca1635a841a4810d6dd13e23f"
    candidate = "08a2e167f4c51fc472fdc7c2059463ab202eec84"
    main_sha = final["refs/heads/main"]
    active = {p[k] for p in prs for k in ("headRefName","baseRefName")}
    print("BRANCH AUDIT: name | tip | main ahead | candidate ahead | pinned product ahead | open PR")
    for ref, tip in sorted(final.items()):
        if not ref.startswith("refs/heads/"):
            continue
        name = ref.removeprefix("refs/heads/")
        vals = []
        for base in (main_sha, candidate, product):
            try:
                vals.append(run("gh", "api", f"repos/{REPO}/compare/{base}...{tip}", "--jq", ".ahead_by"))
            except subprocess.CalledProcessError:
                vals.append("unknown")
        print(f"AUDIT | {name} | {tip} | {' | '.join(vals)} | {'yes' if name in active else 'no'}")

if __name__ == "__main__":
    main()
