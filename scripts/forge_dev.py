#!/usr/bin/env python3
"""SZM Forge developer entry point. Read-only by default; never installs or changes Git."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ("ui", "ui-build", "e2e", "python", "native", "integration", "physics", "repo")
MARKDOWN_LINK_START = re.compile(r"(?<!!)\[[^\]\n]+\]\(")
INLINE_CODE = re.compile(r"(?<!`)`[^`]*`(?!`)")
GITHUB_ACTION_REF = re.compile(r"^\s*(?:-\s*)?uses:\s*([^\s#]+)")
JSON_CONFIG_ROOTS = (".agents", ".claude", ".continue", ".cursor", ".gemini", ".kiro", ".qoder", ".roo")
AGENT_ADAPTERS = (
    ".github/copilot-instructions.md",
    ".cursorrules",
    ".cursor/rules/szm-forge.mdc",
    ".windsurfrules",
    ".continue/rules/szm-forge.md",
    ".kiro/steering/szm-forge.md",
    ".roo/rules/szm-forge.md",
    ".qoder/rules/szm-forge.md",
    "CLAUDE.md",
    "GEMINI.md",
)
MACHINE_SPECIFIC_REPO_PATH = re.compile(
    r"(?i)(?:[a-z]:[\\/][^\"'\s]*[/\\]szm_forge|/mnt/[a-z]/[^\"'\s]*/szm_forge|/home/[^/\"'\s]+/[^\"'\s]*/szm_forge)"
)
CANONICAL_MARKDOWN = (
    "README.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "docs/README.md",
    "docs/architecture/README.md",
    "docs/architecture/SYSTEM_OVERVIEW.md",
    "docs/reports/CURRENT_STATUS.md",
    "docs/development/AGENT_WORKFLOW.md",
    "docs/development/AGENT_PORTABILITY.md",
    "docs/development/QUICKSTART.md",
    "docs/development/REPOSITORY_MAP.md",
    "docs/development/REPOSITORY_HYGIENE.md",
    "docs/development/VALIDATION_AND_HANDOFF.md",
    "docs/development/RELEASE_AND_ROLLBACK.md",
    "agent_plans/roadmap_2026-12-07/plan.md",
    "agent_plans/roadmap_2026-12-07/EXECUTION.md",
    "agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md",
    "docs/reports/REPOSITORY_ENGINEERING_AUDIT_2026-12-14.md",
    "scripts/README.md",
    "assets/demo-media/README.md",
    "docs/history/imported_code/README.md",
    "old_versions/README.md",
)


def commands(profile: str, jobs: int, root: Path = ROOT) -> list[list[str]]:
    """Return argv lists (no shell evaluation)."""
    ui = root / "new ui"
    build = root / "build-dev-lightweight"
    npm = ["npm", "--prefix", str(ui)]
    options = {
        "ui": [[str(ui / "node_modules" / ".bin" / "tsc"), "--noEmit", "-p", str(ui / "tsconfig.json")],
               npm + ["test"]],
        "ui-build": [npm + ["run", "build"]],
        "e2e": [npm + ["run", "test:e2e"]],
        "python": [[sys.executable, "-m", "pytest", "ai_service/tests", "-q", "--tb=short"]],
        "native": [
            ["cmake", "-S", str(root), "-B", str(build), "-DCMAKE_BUILD_TYPE=Release",
             "-DSZM_BUILD_FULL_DESKTOP=OFF", "-DBUILD_TESTING=ON"],
            ["cmake", "--build", str(build), "--parallel", str(jobs)],
            ["ctest", "--test-dir", str(build), "--output-on-failure"],
        ],
        "integration": [["bash", "scripts/run_ci_checks.sh"]],
        "physics": [[sys.executable, "scripts/verify_plan04_physics.py", "--jobs", str(jobs)]],
        "repo": [[sys.executable, str(root / "scripts" / "forge_dev.py"), "validate"]],
    }
    return options[profile]


def _run(args: list[str], root: Path = ROOT, *, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=root, text=True, capture_output=capture)


def doctor(root: Path = ROOT) -> int:
    print(f"Repository: {root}")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")
    print("Tools (availability only, not a version or capability guarantee):")
    for name in ("git", "cmake", "ctest", "g++", "node", "npm", "code-review-graph", "ccx", "ngspice"):
        print(f"  {name}: {'available' if shutil.which(name) else 'not found'}")
    if not shutil.which("git"):
        return 1
    for args in (["rev-parse", "--show-toplevel"], ["rev-parse", "--abbrev-ref", "HEAD"],
                 ["rev-parse", "HEAD"], ["status", "--short", "--untracked-files=normal"],
                 ["worktree", "list"]):
        print("$ git " + shlex.join(args), flush=True)
        result = _run(["git", *args], root)
        if result.returncode:
            return result.returncode
    shallow = _run(["git", "rev-parse", "--is-shallow-repository"], root, capture=True)
    if shallow.returncode == 0:
        print(f"Shallow clone: {'yes' if shallow.stdout.strip() == 'true' else 'no'}")
    remote_main = _run(["git", "rev-parse", "--verify", "refs/remotes/origin/main"], root, capture=True)
    print("Locally cached origin/main:", remote_main.stdout.strip() if remote_main.returncode == 0 else "unavailable")
    print("Doctor is read-only; refresh remote refs explicitly with git fetch before relying on cached values.")
    submodules = _run(["git", "submodule", "status", "--recursive"], root, capture=True)
    print("Submodules:")
    if submodules.returncode == 0:
        for line in submodules.stdout.splitlines() or ["  (none)"]:
            print("  " + line)
    else:
        print("  status unavailable")
    return 0


def check(profile: str, jobs: int, run: bool, root: Path = ROOT) -> int:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(root), str(root / "ai_service")])
    env["SZM_BUILD_JOBS"] = str(jobs)
    if profile == "python":
        print("PYTHONPATH=" + shlex.quote(env["PYTHONPATH"]))
    if profile in ("native", "integration", "physics"):
        print(f"Build jobs: {jobs}; native configuration can fetch CMake dependencies.")
    print(f"Working directory: {root}")
    for argv in commands(profile, jobs, root):
        print("$ " + shlex.join(argv), flush=True)
        if not run:
            continue
        try:
            result = subprocess.run(argv, cwd=root, env=env)
        except OSError as exc:
            print(f"Cannot run required command: {exc}", file=sys.stderr)
            return 1
        if result.returncode:
            print(f"FAILED: exit {result.returncode}; stopping this profile.", file=sys.stderr)
            return result.returncode if result.returncode > 0 else 1
    print("Profile passed." if run else "Preview only; no checks executed. Add --run to execute.")
    return 0


def _remove_fenced_code(text: str) -> str:
    output: list[str] = []
    fence_char = ""
    fence_size = 0
    for line in text.splitlines():
        match = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if not fence_char and match:
            fence = match.group(1)
            fence_char, fence_size = fence[0], len(fence)
            continue
        if fence_char:
            if re.match(rf"^\s{{0,3}}{re.escape(fence_char)}{{{fence_size},}}\s*$", line):
                fence_char, fence_size = "", 0
            continue
        output.append(line)
    return INLINE_CODE.sub("", "\n".join(output))


def markdown_destinations(text: str):
    """Yield inline Markdown destinations, including simple nested-parenthesis URLs."""
    text = _remove_fenced_code(text)
    for match in MARKDOWN_LINK_START.finditer(text):
        index = match.end()
        while index < len(text) and text[index].isspace():
            index += 1
        if index >= len(text):
            continue
        if text[index] == "<":
            end = text.find(">", index + 1)
            if end >= 0:
                yield text[index + 1:end]
            continue
        chars: list[str] = []
        depth = 0
        escaped = False
        while index < len(text):
            char = text[index]
            if escaped:
                chars.append(char)
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == "(" and depth >= 0:
                depth += 1
                chars.append(char)
            elif char == ")":
                if depth == 0:
                    break
                depth -= 1
                chars.append(char)
            elif char.isspace() and depth == 0:
                break
            else:
                chars.append(char)
            index += 1
        destination = "".join(chars).strip()
        if destination:
            yield destination


def markdown_link_errors(path: Path, root: Path) -> list[str]:
    errors: list[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return [f"{path}: cannot read Markdown ({type(exc).__name__})"]
    for destination in markdown_destinations(text):
        if destination.startswith(("http://", "https://", "mailto:", "tel:", "data:", "//")):
            continue
        url = urlsplit(destination)
        raw_path = unquote(url.path)
        if not raw_path:
            continue
        target = (root / raw_path.lstrip("/")) if raw_path.startswith("/") else (path.parent / raw_path)
        target = target.resolve()
        try:
            target.relative_to(root.resolve())
        except ValueError:
            errors.append(f"{path}: link escapes repository root: {destination}")
            continue
        if not target.exists():
            errors.append(f"{path}: missing local link target: {destination}")
    return errors


def _json_config_paths(root: Path) -> list[Path]:
    paths = [root / name for name in (".mcp.json", ".opencode.json", "opencode.json", ".gemini/settings.json.bak")]
    for dirname in JSON_CONFIG_ROOTS:
        directory = root / dirname
        if directory.is_dir():
            paths.extend(p for p in directory.rglob("*.json") if "node_modules" not in p.parts)
    return sorted({p for p in paths if p.is_file()})


def validate_repo(root: Path = ROOT) -> int:
    """Validate the central contributor surface without network or external packages."""
    errors: list[str] = []
    checked_links = 0
    for relative in CANONICAL_MARKDOWN:
        path = root / relative
        if not path.is_file():
            errors.append(f"Missing canonical document: {relative}")
            continue
        destinations = list(markdown_destinations(path.read_text(encoding="utf-8")))
        checked_links += sum(not d.startswith(("http://", "https://", "mailto:", "tel:", "data:", "//"))
                             and bool(urlsplit(d).path) for d in destinations)
        errors.extend(markdown_link_errors(path, root))

    config_paths = _json_config_paths(root)
    for path in config_paths:
        try:
            config_text = path.read_text(encoding="utf-8")
            json.loads(config_text)
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            errors.append(f"Invalid JSON configuration {path.relative_to(root)}: {exc}")
            continue
        if MACHINE_SPECIFIC_REPO_PATH.search(config_text):
            errors.append(f"Machine-specific absolute repository path in {path.relative_to(root)}")

    workflow_refs = 0
    workflow_dir = root / ".github" / "workflows"
    if workflow_dir.is_dir():
        for path in sorted(workflow_dir.glob("*.yml")):
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeError) as exc:
                errors.append(f"Cannot read workflow {path.relative_to(root)} ({type(exc).__name__})")
                continue
            for line in lines:
                match = GITHUB_ACTION_REF.match(line)
                if not match or match.group(1).startswith("./"):
                    continue
                workflow_refs += 1
                action_ref = match.group(1).rsplit("@", 1)
                if len(action_ref) != 2 or not re.fullmatch(r"[0-9a-fA-F]{40}", action_ref[1]):
                    errors.append(f"GitHub Action must be pinned to a full commit SHA: {path.relative_to(root)}")

    for relative in AGENT_ADAPTERS:
        path = root / relative
        if path.is_file() and "AGENTS.md" not in path.read_text(encoding="utf-8", errors="replace"):
            errors.append(f"Agent adapter does not reference central AGENTS.md: {relative}")

    for relative in ("force_push.sh", "push.sh"):
        path = root / relative
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        executable_lines = [line.strip() for line in text.splitlines()
                            if line.strip() and not line.lstrip().startswith("#")]
        dangerous = re.compile(r"\b(?:git\s+(?:push|reset|clean|update-ref)|rm\s+-rf)\b")
        if "exit 2" not in text or "disabled" not in text.lower() or any(dangerous.search(line) for line in executable_lines):
            errors.append(f"Historical Git helper must remain disabled and fail-closed: {relative}")

    print(f"Repository validation: {len(CANONICAL_MARKDOWN)} canonical Markdown files, "
          f"{checked_links} relative links, {len(config_paths)} JSON configs, "
          f"{workflow_refs} pinned GitHub Action references.")
    if errors:
        for error in errors:
            print("ERROR:", error, file=sys.stderr)
        print(f"Validation failed with {len(errors)} issue(s).", file=sys.stderr)
        return 1
    print("Repository policy checks passed (no network, install, or Git mutation).")
    return 0


def roadmap_task_cards(root: Path = ROOT) -> list[dict[str, str]]:
    """Read stable batch IDs from the current roadmap files; do not infer assignment state."""
    plan_dir = root / "agent_plans" / "roadmap_2026-12-07" / "files"
    cards: list[dict[str, str]] = []
    pattern = re.compile(r"^\s*[-*]\s+\*\*(\d{2}[A-Z]):\*\*\s*(.*)$")
    for path in sorted(plan_dir.glob("Plan_*.md")):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError):
            continue
        title_match = re.match(r"^# Plan (\d{2})\s+—\s+(.+)$", lines[0]) if lines else None
        plan_id = title_match.group(1) if title_match else path.stem.split("_")[1]
        title = title_match.group(2) if title_match else path.stem
        for line in lines:
            match = pattern.match(line)
            if match:
                cards.append({"id": match.group(1), "plan_id": plan_id, "plan_title": title,
                              "path": str(path.relative_to(root)), "description": match.group(2).strip()})
    return cards


def task_readiness(root: Path = ROOT, card: str | None = None, prompt: str | None = None) -> int:
    """Read the canonical task registry; delegate only when a checkout provides its own dispatcher."""
    dispatcher = root / "agent_plans" / "75-day-plan" / "dispatch.py"
    if dispatcher.is_file():
        argv = [sys.executable, str(dispatcher)]
        if card:
            argv += ["--card", card]
        if prompt:
            argv += ["--prompt", prompt]
        try:
            return subprocess.run(argv, cwd=root).returncode
        except OSError as exc:
            print(f"Cannot run the repository task dispatcher: {exc}", file=sys.stderr)
            return 1

    cards = roadmap_task_cards(root)
    requested = card or prompt
    if requested:
        match = next((item for item in cards if item["id"].casefold() == requested.casefold()), None)
        if not match:
            print(f"Unknown roadmap batch ID: {requested}", file=sys.stderr)
            print("Use `python3 scripts/forge_dev.py tasks` to list IDs on this checkout.", file=sys.stderr)
            return 2
        print(f"Roadmap batch {match['id']} — Plan {match['plan_id']}: {match['plan_title']}")
        print(f"Source: {match['path']}")
        print(f"Scope: {match['description']}")
        print("Read AGENTS.md, the plan, EXECUTION.md, and BASELINE_AND_GATES.md before claiming it.")
        print("This registry records planned scope only; it does not establish an owner, open slot, readiness, or approval.")
        if prompt:
            print("\nSafe task prompt:\n")
            print(f"Work only on roadmap batch {match['id']} from {match['path']}. Confirm an explicit owner, exact approved base SHA, dependencies, and non-overlapping write paths before editing. Preserve existing work. Implement the smallest real increment, run scoped checks, report exact evidence and blockers, then submit a draft PR to the approved integration target. Never force-push, delete branches, expose credentials, or merge main.")
        return 0

    print("Current roadmap batches (planned scope only; assignment state is not inferred):")
    if not cards:
        print("  No batch IDs found in the current roadmap files.")
    for item in cards:
        first_sentence = item["description"].split(". ", 1)[0].rstrip(".")
        print(f"  {item['id']}\tPlan {item['plan_id']}\t{first_sentence}\t{item['path']}")
    print("\nSource of product scope: agent_plans/roadmap_2026-12-07/plan.md")
    print("Dependencies and write ownership: agent_plans/roadmap_2026-12-07/EXECUTION.md")
    print("Active ownership/readiness must be agreed and evidenced in the assigned issue/PR; this listing is not a reservation.")
    return 0


def github_slug_from_remote(remote: str) -> str | None:
    """Return owner/repo from GitHub remotes without retaining embedded credentials."""
    value = remote.strip()
    if value.startswith("git@github.com:"):
        path = value.split(":", 1)[1]
    elif value.startswith("ssh://git@github.com/"):
        path = urlsplit(value).path
    else:
        parsed = urlsplit(value)
        if parsed.hostname != "github.com":
            return None
        path = parsed.path
    path = path.strip("/")
    if path.endswith(".git"):
        path = path[:-4]
    parts = path.split("/")
    if len(parts) != 2 or any(not part or part in (".", "..") for part in parts):
        return None
    return "/".join(parts)


def _gh_json_lines(root: Path, endpoint: str, projection: str) -> list[dict]:
    command = ["gh", "api", "--paginate", "--jq", f".[] | {projection} | @json", endpoint]
    result = subprocess.run(command, cwd=root, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError("GitHub API query failed; verify gh authentication and repository access.")
    try:
        return [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    except json.JSONDecodeError as exc:
        raise RuntimeError("GitHub API returned invalid JSON.") from exc


def _github_object(root: Path, endpoint: str) -> dict | None:
    result = subprocess.run(["gh", "api", endpoint], cwd=root, text=True, capture_output=True)
    if result.returncode:
        return None
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def _github_pr_review_checks(root: Path, slug: str) -> dict[int, dict] | None:
    command = ["gh", "pr", "list", "--repo", slug, "--state", "all", "--limit", "1000",
               "--json", "number,reviewDecision,latestReviews,statusCheckRollup"]
    result = subprocess.run(command, cwd=root, text=True, capture_output=True)
    if result.returncode:
        return None
    try:
        rows = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    summary: dict[int, dict] = {}
    for row in rows:
        checks = row.get("statusCheckRollup") or []
        normalized = []
        counts = {"success": 0, "failure": 0, "pending": 0, "other": 0}
        for check in checks:
            conclusion = (check.get("conclusion") or check.get("state") or check.get("status") or "UNKNOWN").upper()
            if conclusion in ("SUCCESS", "NEUTRAL", "SKIPPED"):
                counts["success"] += 1
            elif conclusion in ("FAILURE", "ERROR", "TIMED_OUT", "ACTION_REQUIRED", "STALE"):
                counts["failure"] += 1
            elif conclusion in ("PENDING", "QUEUED", "IN_PROGRESS", "REQUESTED", "EXPECTED"):
                counts["pending"] += 1
            else:
                counts["other"] += 1
            normalized.append({
                "name": check.get("name") or check.get("context") or "unnamed check",
                "workflow": check.get("workflowName"),
                "status": check.get("status") or check.get("state"),
                "conclusion": check.get("conclusion"),
                "url": check.get("detailsUrl") or check.get("targetUrl"),
            })
        latest_reviews = [{
            "author": (review.get("author") or {}).get("login"),
            "state": review.get("state"),
            "submitted_at": review.get("submittedAt"),
        } for review in row.get("latestReviews", [])]
        summary[row["number"]] = {
            "review_decision": row.get("reviewDecision") or "not reported",
            "latest_reviews": latest_reviews,
            "check_counts": counts,
            "checks": normalized,
            "check_result": "reported failures" if counts["failure"] else
                            "pending checks" if counts["pending"] else
                            "incomplete or unrecognized results" if counts["other"] else
                            "visible checks report success/neutral/skipped; requiredness unknown" if checks else
                            "no checks reported",
        }
    return summary


def _github_compare(root: Path, slug: str, base: str, branch: str) -> dict:
    endpoint = f"repos/{slug}/compare/{quote(base, safe='/')}...{quote(branch, safe='/')}"
    result = subprocess.run(["gh", "api", endpoint], cwd=root, text=True, capture_output=True)
    if result.returncode:
        return {"status": "unknown", "error": "compare request unavailable"}
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"status": "unknown", "error": "compare response was not JSON"}
    files = data.get("files") or []
    return {
        "status": data.get("status"),
        "merge_base_sha": (data.get("merge_base_commit") or {}).get("sha"),
        "ahead_by": data.get("ahead_by"),
        "behind_by": data.get("behind_by"),
        "commits_reported": data.get("total_commits"),
        "changed_files_reported": len(files),
        "changed_file_count_may_be_capped": len(files) >= 300,
    }


def _branch_classification(branch: dict, prs: list[dict], compare: dict | None, default_branch: str) -> tuple[str, str]:
    if branch["name"] == default_branch:
        protection = "protected" if branch.get("protected") is True else (
            "reported unprotected" if branch.get("protected") is False else "protection not reported")
        return "permanent baseline", f"Keep as the authority; verify branch rules separately ({protection})."

    ahead = compare.get("ahead_by") if compare else None
    behind = compare.get("behind_by") if compare else None
    open_prs = [pr for pr in prs if pr.get("state") == "open"]
    merged_prs = [pr for pr in prs if pr.get("merged_at")]
    closed_prs = [pr for pr in prs if pr.get("state") == "closed" and not pr.get("merged_at")]

    if open_prs:
        if any(pr.get("mergeable_state") in ("unstable", "dirty", "blocked") for pr in open_prs):
            return "blocked by checks or conflict", "Preserve; inspect required checks, approvals, conflicts, and base dependencies."
        if any((pr.get("check_review") or {}).get("check_counts", {}).get("failure", 0) for pr in open_prs):
            return "blocked by failing checks", "Preserve; diagnose failures on the exact head, then rerun relevant checks."
        if any((pr.get("check_review") or {}).get("check_counts", {}).get("pending", 0) for pr in open_prs):
            return "active development (checks pending)", "Preserve; wait for required checks and verify approvals/dependencies before promotion."
        if any(pr.get("base", {}).get("ref") != default_branch for pr in open_prs):
            return "active development (stacked PR)", "Preserve the stack; verify exact ancestry and dependency order before promotion."
        if ahead == 0 and behind is not None:
            return "open PR with no unique commits vs default", "Keep for owner review; confirm PR base/scope and checks before changing or closing."
        return "active development", "Preserve; review exact diff, checks, approvals, and dependencies; do not auto-merge or delete."

    if merged_prs:
        if ahead is not None and ahead > 0:
            return "post-merge unique work / owner review", "Preserve; inspect commits added after integration and all recovery references."
        return "already integrated", "Preserve history; cleanup only after ancestry, recovery references, and owner approval review."

    if closed_prs:
        if ahead is not None and ahead > 0:
            return "closed PR with unique work / owner review", "Preserve; review unique commits and recovery value; do not delete automatically."
        return "closed without merge / owner review", "Preserve until unique changes and recovery value are assessed."

    if ahead == 0 and behind == 0:
        return "identical to default", "No unique commits detected; preserve until references and owner intent are checked."
    if ahead == 0 and behind is not None and behind > 0:
        return "no unique commits vs default", "Potential cleanup candidate only after ancestry, recovery, and owner approval review."
    if ahead is not None and ahead > 0:
        return "unassociated unique changes", "Preserve; identify an owner and a PR/next action before any cleanup."
    return "unknown / owner review", "Preserve; inspect unique commits, identify an owner, and record the next action."


def inventory(root: Path = ROOT, *, github: bool = False, compare: bool = False,
              output_format: str = "text", output_path: Path | None = None) -> int:
    """Read-only local or GitHub branch/PR inventory. GitHub comparison is opt-in."""
    if not github:
        refs = subprocess.run(
            ["git", "for-each-ref", "--format=%(refname:short)%09%(objectname)", "refs/heads", "refs/remotes/origin"],
            cwd=root, text=True, capture_output=True,
        )
        if refs.returncode:
            print("Cannot enumerate Git refs; run inside a repository.", file=sys.stderr)
            return 1
        branches = []
        for line in refs.stdout.splitlines():
            name, sha = line.split("\t", 1)
            if name != "origin/HEAD":
                branches.append({"name": name, "head_sha": sha, "protected": None})
        shallow = _run(["git", "rev-parse", "--is-shallow-repository"], root, capture=True)
        document = {
            "schema_version": 1,
            "captured_at_utc": datetime.now(timezone.utc).isoformat(),
            "mode": "local",
            "repository": str(root),
            "shallow_clone": shallow.returncode == 0 and shallow.stdout.strip() == "true",
            "branches": branches,
            "pull_requests": [],
            "note": "No GitHub query was made. Use --github --compare for a read-only remote snapshot.",
        }
    else:
        remote = subprocess.run(["git", "remote", "get-url", "origin"], cwd=root, text=True, capture_output=True)
        slug = github_slug_from_remote(remote.stdout) if remote.returncode == 0 else None
        if not slug:
            print("Origin is not a supported github.com owner/repository remote.", file=sys.stderr)
            return 2
        try:
            repository = subprocess.run(["gh", "api", f"repos/{slug}", "--jq", ".default_branch"],
                                        cwd=root, text=True, capture_output=True)
            if repository.returncode:
                raise RuntimeError("GitHub repository metadata is unavailable.")
            default_branch = repository.stdout.strip().strip('"')
            branch_rows = _gh_json_lines(root, f"repos/{slug}/branches?per_page=100",
                                         "{name: .name, head_sha: .commit.sha, protected: .protected}")
            pr_rows = _gh_json_lines(
                root, f"repos/{slug}/pulls?state=all&per_page=100",
                "{number: .number, title: .title, state: .state, draft: .draft, head: {ref: .head.ref, sha: .head.sha}, base: {ref: .base.ref, sha: .base.sha}, author: .user.login, updated_at: .updated_at, merged_at: .merged_at, html_url: .html_url, mergeable_state: .mergeable_state, changed_files: .changed_files, additions: .additions, deletions: .deletions}",
            )
        except (OSError, RuntimeError) as exc:
            print(str(exc), file=sys.stderr)
            return 2
        with ThreadPoolExecutor(max_workers=4) as pool:
            detail_futures = {
                pool.submit(_github_object, root, f"repos/{slug}/pulls/{pr['number']}"): pr
                for pr in pr_rows
            }
            for future, pr in detail_futures.items():
                try:
                    detail = future.result()
                except Exception:
                    detail = None
                pr["detail_endpoint_available"] = detail is not None
                if detail:
                    for key in ("changed_files", "additions", "deletions", "mergeable_state"):
                        if detail.get(key) is not None:
                            pr[key] = detail[key]
        check_review_rows = _github_pr_review_checks(root, slug)
        if check_review_rows is not None:
            for pr in pr_rows:
                pr["check_review"] = check_review_rows.get(pr["number"])
        prs_by_head: dict[str, list[dict]] = {}
        for pr in pr_rows:
            prs_by_head.setdefault(pr["head"]["ref"], []).append(pr)
        comparisons: dict[str, dict] = {}
        pr_comparisons: dict[int, dict] = {}
        if compare:
            with ThreadPoolExecutor(max_workers=4) as pool:
                future_map = {
                    pool.submit(_github_compare, root, slug, default_branch, branch["name"]):
                        ("branch", branch["name"])
                    for branch in branch_rows
                }
                future_map.update({
                    pool.submit(_github_compare, root, slug, pr["base"]["sha"], pr["head"]["sha"]):
                        ("pr", pr["number"])
                    for pr in pr_rows
                })
                for future, (kind, key) in future_map.items():
                    try:
                        result = future.result()
                    except Exception:
                        result = {"status": "unknown", "error": "compare request failed"}
                    if kind == "branch":
                        comparisons[key] = result
                    else:
                        pr_comparisons[key] = result
        pr_number_by_head: dict[str, list[int]] = {}
        pr_numbers_by_base: dict[str, list[int]] = {}
        for candidate in pr_rows:
            if candidate.get("state") == "open":
                pr_number_by_head.setdefault(candidate["head"]["ref"], []).append(candidate["number"])
                pr_numbers_by_base.setdefault(candidate["base"]["ref"], []).append(candidate["number"])
        branches = []
        for row in sorted(branch_rows, key=lambda b: b["name"]):
            name = row["name"]
            related = prs_by_head.get(name, [])
            comparison = comparisons.get(name)
            classification, recommendation = _branch_classification(row, related, comparison, default_branch)
            dependent_pr_numbers = sorted(pr_numbers_by_base.get(name, []))
            if name != default_branch and not related and dependent_pr_numbers:
                classification = "active stack base (open PR dependents)"
                recommendation = "Preserve until dependent PRs are reviewed and their exact target ancestry is resolved."
            purpose = related[0]["title"] if related else "No PR title; purpose and owner need review."
            dependencies = sorted({pr["base"]["ref"] for pr in related if pr.get("base", {}).get("ref")})
            dependency_pr_numbers = sorted({number for base_ref in dependencies
                                            for number in pr_number_by_head.get(base_ref, [])})
            status = "; ".join(f"PR #{pr['number']} {pr['state']}" + (" draft" if pr.get("draft") else "")
                               for pr in related)
            if not status and dependent_pr_numbers:
                status = "base for open PRs " + ", ".join(f"#{number}" for number in dependent_pr_numbers)
            if not status:
                status = "no associated PR found"
            branches.append({
                "name": name,
                "head_sha": row["head_sha"],
                "protected": row.get("protected"),
                "purpose": purpose,
                "purpose_source": "associated PR title" if related else "not established; commit messages omitted",
                "dependencies": dependencies,
                "dependency_pr_numbers": dependency_pr_numbers,
                "dependent_pr_numbers": dependent_pr_numbers,
                "owner": related[0].get("author", "not recorded") if related else "not recorded",
                "status": status,
                "classification": classification,
                "evidence": {"compare_to_default": comparison,
                             "associated_pr_numbers": [pr["number"] for pr in related]},
                "recommended_action": recommendation,
            })
        prs = []
        for pr in sorted(pr_rows, key=lambda item: item["number"]):
            check_review = pr.get("check_review") or {}
            check_counts = check_review.get("check_counts", {})
            if pr.get("merged_at"):
                classification = "already integrated"
                recommendation = "Preserve history; consider head-branch cleanup only after stacked-reference review and owner approval."
            elif pr["state"] == "closed":
                classification = "closed without merge / owner review"
                recommendation = "Do not delete the branch until unique changes and recovery value are documented."
            elif pr.get("mergeable_state") in ("unstable", "dirty", "blocked") or check_counts.get("failure", 0):
                classification = "blocked by checks or conflict"
                recommendation = "Keep open; inspect required checks, approvals, conflicts, and base dependencies."
            elif check_counts.get("pending", 0):
                classification = "active development / checks pending"
                recommendation = "Wait for checks; verify approvals, acceptance evidence, and dependencies before promotion."
            elif pr.get("draft"):
                classification = "active development / draft review"
                recommendation = "Keep as draft until exact acceptance evidence, dependencies, and next owner are recorded."
            else:
                classification = "review required; no merge authorization"
                recommendation = "Review the combined tree, required checks, approvals, and dependencies; only the release owner promotes to main."
            base_ref = pr["base"]["ref"]
            dependency_pr_numbers = sorted(number for number in pr_number_by_head.get(base_ref, [])
                                            if number != pr["number"])
            prs.append({
                "number": pr["number"],
                "title": pr["title"],
                "state": pr["state"],
                "draft": pr.get("draft"),
                "head": pr["head"],
                "base": pr["base"],
                "owner": pr.get("author", "not recorded"),
                "status": pr.get("mergeable_state"),
                "changed_files": pr.get("changed_files"),
                "additions": pr.get("additions"),
                "deletions": pr.get("deletions"),
                "updated_at": pr.get("updated_at"),
                "url": pr.get("html_url"),
                "dependencies": [base_ref],
                "dependency_pr_numbers": dependency_pr_numbers,
                "classification": classification,
                "review_decision": check_review.get("review_decision", "unavailable"),
                "latest_reviews": check_review.get("latest_reviews", []),
                "check_counts": check_counts or None,
                "check_result": check_review.get("check_result", "unavailable"),
                "checks": check_review.get("checks", []),
                "evidence": {"mergeable_state": pr.get("mergeable_state"),
                             "details_endpoint_available": pr.get("detail_endpoint_available", False),
                             "check_review_query_available": bool(check_review),
                             "compare_to_base": pr_comparisons.get(pr["number"]),
                             "base_sha": pr["base"]["sha"], "head_sha": pr["head"]["sha"]},
                "recommended_action": recommendation,
            })
        document = {
            "schema_version": 1,
            "captured_at_utc": datetime.now(timezone.utc).isoformat(),
            "mode": "github-read-only",
            "repository": slug,
            "default_branch": default_branch,
            "branch_count": len(branches),
            "pull_request_count": len(prs),
            "open_pull_request_count": sum(pr["state"] == "open" for pr in prs),
            "dependency_edges": sorted(
                [{"dependent_pr": pr["number"], "depends_on_pr": dependency,
                  "base_ref": pr["base"]["ref"]}
                 for pr in prs for dependency in pr["dependency_pr_numbers"]],
                key=lambda edge: (edge["dependent_pr"], edge["depends_on_pr"]),
            ),
            "analysis_notes": [
                "Branch and PR lists are paginated; PR detail endpoints provide changed-file counts.",
                "GitHub compare ahead/behind counts compare the exact base/head commits; a PR's changed-file count is the separate review scope.",
                "Dependency edges are inferred from an open PR whose head branch is another open PR's base branch; semantic task prerequisites still need review.",
                "Check rollups and latest reviews are reported for visible PRs; repository rules determine which checks/reviews are required.",
                "A point-in-time inventory is not authorization to merge, close, delete, or release.",
            ],
            "branches": branches,
            "pull_requests": prs,
            "destructive_actions_performed": False,
        }
    serialized = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
    if output_path:
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(serialized, encoding="utf-8")
        except OSError as exc:
            print(f"Cannot write inventory output: {exc}", file=sys.stderr)
            return 1
        print(f"Inventory written to {output_path}")
    elif output_format == "json":
        print(serialized, end="")
    else:
        print(f"Repository inventory ({document['mode']})")
        print(f"Branches: {len(document['branches'])}; PRs: {len(document['pull_requests'])}")
        print("Branch\tHead SHA\tClassification\tPRs\tPurpose")
        for branch in document["branches"]:
            prs = ",".join(f"#{n}" for n in branch.get("evidence", {}).get("associated_pr_numbers", [])) or "—"
            print(f"{branch['name']}\t{branch['head_sha'][:12]}\t{branch.get('classification','local only')}\t{prs}\t{branch.get('purpose','')}")
        if not github:
            print(document["note"])
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Read-only local worktree and tool diagnostics")
    checks = sub.add_parser("check", help="Preview or execute one scoped validation profile")
    checks.add_argument("profile", choices=PROFILES)
    checks.add_argument("--run", action="store_true", help="Execute commands instead of printing them")
    checks.add_argument("--jobs", type=int, default=2, help="Native/physics parallelism (default: 2)")
    sub.add_parser("validate", help="Validate canonical docs, agent JSON/adapters and disabled Git helpers")
    tasks = sub.add_parser("tasks", help="List current roadmap batch IDs without claiming assignment readiness")
    task_group = tasks.add_mutually_exclusive_group()
    task_group.add_argument("--card", help="Inspect one current roadmap batch ID")
    task_group.add_argument("--prompt", help="Print a safe assignment prompt for a current batch ID")
    inv = sub.add_parser("inventory", help="Read-only local or GitHub branches/PR inventory")
    inv.add_argument("--github", action="store_true", help="Query paginated GitHub branch/PR metadata (read-only; requires gh and origin)")
    inv.add_argument("--compare", action="store_true", help="Compare branches to default and PR heads to their exact base SHAs (requires --github)")
    inv.add_argument("--format", choices=("text", "json"), default="text")
    inv.add_argument("--output", type=Path, help="Write JSON to this explicit path; otherwise print to stdout")
    args = parser.parse_args()
    if args.command == "doctor":
        return doctor()
    if args.command == "validate":
        return validate_repo()
    if args.command == "tasks":
        return task_readiness(card=args.card, prompt=args.prompt)
    if args.command == "inventory":
        if args.compare and not args.github:
            parser.error("--compare requires --github")
        if args.output and args.format != "json":
            parser.error("--output requires --format json")
        return inventory(github=args.github, compare=args.compare, output_format=args.format, output_path=args.output)
    if not 1 <= args.jobs <= 64:
        parser.error("--jobs must be between 1 and 64")
    return check(args.profile, args.jobs, args.run)


if __name__ == "__main__":
    raise SystemExit(main())
