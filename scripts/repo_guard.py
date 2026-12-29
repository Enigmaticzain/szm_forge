#!/usr/bin/env python3
"""Read-only repository hygiene check. No Git writes, network, or source-content logging."""
from __future__ import annotations
import argparse
from pathlib import PurePosixPath
import subprocess
import sys

APPROVED_NEW_ROOTS = frozenset({"apps", "engine", "services", "resources", "development", "third-party", "desktop-ui", "artifacts", "cad_kernel", "cmake", "CLAUDE.md", "GEMINI.md"})
ADAPTERS = ("AGENTS.md", "CONTRIBUTING.md", "CLAUDE.md", "GEMINI.md", ".github/copilot-instructions.md", ".cursor/rules/00-szm-forge.mdc", ".kiro/steering/code-review-graph.md", ".continue/rules/szm-forge.md", ".windsurfrules", ".cursorrules", ".agent-skills.md",
            "docs/reports/CLAUDE.md", "docs/reports/GEMINI.md")
CACHE_DIRS = frozenset({"node_modules", "__pycache__", ".venv", ".pytest_cache", ".mypy_cache", ".ruff_cache", "playwright-report", "test-results"})
SECRET_NAMES = frozenset({".env", "id_rsa", "id_ed25519", "credentials.json", "service-account.json", "kaggle.json"})
# Provider stubs that exist in identical pairs for tooling that only reads one
# filename. They must not diverge: divergence is how contradictory agent
# instructions accumulate. Canonical policy still lives only in AGENTS.md.
ADAPTER_PAIRS = (("CLAUDE.md", "GEMINI.md"), (".cursorrules", ".windsurfrules"),
                 ("docs/reports/CLAUDE.md", "docs/reports/GEMINI.md"))

def adapter_pair_problems(contents: dict[str, bytes]) -> list[str]:
    """Flag mirrored provider adapters whose contents have diverged."""
    problems = []
    for first, second in ADAPTER_PAIRS:
        if first in contents and second in contents and contents[first] != contents[second]:
            problems.append(
                f"mirrored agent adapters diverged: {first!r} vs {second!r} "
                "(keep provider stubs identical; canonical policy lives in AGENTS.md)")
    return problems

EXCEPTIONS_PATH = ".github/governance-file-exceptions.txt"
MIN_JUSTIFICATION_CHARS = 20

def parse_exceptions(text: str) -> tuple[dict[str, str], list[str]]:
    """Parse large-file exception entries: ``path  # justification`` per line.

    Canonical format validation shared by the guard and the governance
    workflow check. Every active entry must carry a real justification
    (why the file must live in git and why LFS/external storage does not
    work); a bare path is a silent bypass and is flagged. The whole
    repository (``*``), absolute paths and ``..`` traversal are rejected,
    as are duplicate entries for the same path.
    Returns (entries, problems) where entries maps path -> justification.
    """
    entries: dict[str, str] = {}
    problems: list[str] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if " #" not in line:
            problems.append(
                f"{EXCEPTIONS_PATH}:{lineno}: exception {line!r} lacks a justification "
                f"(required form: '<path>  # <why git, why not LFS/external storage>')")
            continue
        path_part, _, justification = line.partition(" #")
        path_part = path_part.strip().rstrip("/")
        justification = justification.strip()
        if len(justification) < MIN_JUSTIFICATION_CHARS:
            problems.append(
                f"{EXCEPTIONS_PATH}:{lineno}: exception {path_part!r} justification is "
                f"missing or too short (minimum {MIN_JUSTIFICATION_CHARS} characters)")
        if (not path_part or path_part == "*" or path_part.startswith("/")
                or ".." in PurePosixPath(path_part).parts or "*" in path_part):
            problems.append(
                f"{EXCEPTIONS_PATH}:{lineno}: invalid exception path {path_part!r} "
                "(must be a specific repository-relative path or prefix; '*', absolute "
                "and '..' paths cannot exempt files)")
            continue
        if path_part in entries:
            problems.append(f"{EXCEPTIONS_PATH}:{lineno}: duplicate exception for {path_part!r}")
            continue
        entries[path_part] = justification
    return entries, problems

def exception_problems(content: bytes) -> list[str]:
    """Validate the exceptions file content found at the candidate head."""
    _, problems = parse_exceptions(content.decode("utf-8", errors="surrogateescape"))
    return problems

def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout

def resolve(ref: str) -> str:
    return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()

def paths(raw: bytes) -> list[str]:
    return [p.decode("utf-8", errors="surrogateescape") for p in raw.split(b"\0") if p]

def within(path: str, scope: str) -> bool:
    return path == scope or path.startswith(scope + "/")

def violations(added: list[str], changed: list[str], roots: set[str], scopes: list[str]) -> list[str]:
    problems = []
    for path in added:
        p = PurePosixPath(path)
        if any(part in CACHE_DIRS for part in p.parts):
            problems.append(f"generated dependency/cache path: {path!r}")
        name = p.name.lower()
        if name in SECRET_NAMES or name.endswith((".p12", ".pfx", ".key")) or (name.startswith(".env.") and name not in {".env.example", ".env.sample", ".env.template"}):
            problems.append(f"potential credential path (review and use a safe external store): {path!r}")
        if p.parts[0] not in roots and p.parts[0] not in APPROVED_NEW_ROOTS:
            problems.append(f"unreviewed new top-level path: {path!r}")
    if scopes:
        problems.extend(f"outside declared write scope: {p!r}" for p in changed if not any(within(p, s) for s in scopes))
    return problems

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="Exact comparison base commit")
    parser.add_argument("--head", default="HEAD", help="Exact candidate commit")
    parser.add_argument("--scope", action="append", default=[], help="Optional permitted path, repeat for each path")
    parser.add_argument("--scope-only", action="store_true", help="Local issued-product comparison; CI always checks policy entries")
    args = parser.parse_args()
    if args.scope_only and not args.scope:
        parser.error("--scope-only requires at least one explicit --scope")
    scopes = [s.rstrip("/") for s in args.scope]
    if any(not s or s.startswith("/") or ".." in PurePosixPath(s).parts or s == "." for s in scopes):
        parser.error("scope must be a specific repository-relative path")
    try:
        base, head = resolve(args.base), resolve(args.head)
        roots = set(paths(git("ls-tree", "-z", "--name-only", base)))
        added = paths(git("diff", "--no-renames", "--diff-filter=A", "--name-only", "-z", base, head, "--"))
        changed = paths(git("diff", "--no-renames", "--name-only", "-z", base, head, "--"))
        problems = violations(added, changed, roots, scopes)
        # A pinned historical product may predate control-branch agent adapters.
        # Local scope-only still checks additions, roots, credentials and every changed path.
        # CI invokes the default full-policy mode, never this local mode.
        adapter_contents: dict[str, bytes] = {}
        for path in (() if args.scope_only else ADAPTERS):
            try:
                content = git("show", f"{head}:{path}")
            except subprocess.CalledProcessError:
                problems.append(f"missing required agent policy entry: {path}")
                continue
            adapter_contents[path] = content
            if path != "AGENTS.md" and b"AGENTS.md" not in content:
                problems.append(f"agent policy entry lacks canonical AGENTS.md reference: {path}")
        if not args.scope_only:
            # Previously dead code: unit-tested but never called by the guard.
            problems.extend(adapter_pair_problems(adapter_contents))
            try:
                problems.extend(exception_problems(git("show", f"{head}:{EXCEPTIONS_PATH}")))
            except subprocess.CalledProcessError:
                pass  # Absent exceptions file means no exceptions; not a guard failure.
    except (OSError, subprocess.CalledProcessError):
        print("Repository guard could not resolve or inspect the exact commits; no pass recorded.", file=sys.stderr)
        return 2
    for issue in problems:
        print(issue, file=sys.stderr)
    print(f"Repository guard: {base[:12]}..{head[:12]}, {len(changed)} changed paths, {len(added)} additions, {len(problems)} findings")
    return int(bool(problems))

if __name__ == "__main__":
    sys.exit(main())
