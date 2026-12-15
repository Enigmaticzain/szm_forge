#!/usr/bin/env python3
"""Reproducible verification harness for SZM Forge 1.003 (scripts/agent_handoff.py).

Exercises scripts/agent_handoff.py in isolated throwaway clean and dirty Git
worktrees (including linked `git worktree add` trees, absent upstream states,
paths with spaces, subdirectory invocation, negative failure controls, and an
isolated sparse-index checkout of pinned SZM Forge commits).

Read-only with respect to the host repository: all throwaway repositories and
worktrees live inside `tempfile.TemporaryDirectory()` and are cleaned up on exit.

Exit codes:
  0  All controls and contract assertions passed on every requested target.
  1  One or more contract assertions or controls failed (discrepancies found).
  2  Harness invocation or environment error (missing git, unfetched commit, etc.).
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

PINNED_PR50_SHA = "e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d"
PINNED_PR48_SHA = "86967f4b900bfefca1635a841a4810d6dd13e23f"
SCRIPT_REL_PATH = "scripts/agent_handoff.py"
ENV_SECRET_SENTINEL = "TOPSECRET_ENV_1003_DO_NOT_LEAK"
FILE_SECRET_SENTINEL = "TOPSECRET_FILE_BODY_1003_DO_NOT_LEAK"


@dataclass
class CheckResult:
    check_id: str
    category: str  # control | contract | real-checkout | unavailable
    title: str
    status: str  # PASS | FAIL | UNAVAILABLE
    command: str
    exit_code: int | None
    duration_ms: float
    expected: str
    measured: str
    detail: str = ""


@dataclass
class TargetSummary:
    label: str
    revision: str | None
    script_source: str
    blob_sha: str | None
    script_sha256: str
    script_bytes: int
    script_lines: int
    checks: list[CheckResult]

    def counts(self) -> dict[str, int]:
        out = {"PASS": 0, "FAIL": 0, "UNAVAILABLE": 0}
        for chk in self.checks:
            out[chk.status] = out.get(chk.status, 0) + 1
        return out


def clean_git_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env.update({
        "GIT_AUTHOR_NAME": "SZM Harness",
        "GIT_AUTHOR_EMAIL": "harness@example.invalid",
        "GIT_AUTHOR_DATE": "2026-12-15T00:00:00Z",
        "GIT_COMMITTER_NAME": "SZM Harness",
        "GIT_COMMITTER_EMAIL": "harness@example.invalid",
        "GIT_COMMITTER_DATE": "2026-12-15T00:00:00Z",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "LC_ALL": "C.UTF-8",
    })
    if extra:
        env.update(extra)
    return env


def run_cmd(
    argv: list[str],
    cwd: Path,
    env: dict[str, str] | None = None,
    check: bool = False,
) -> tuple[subprocess.CompletedProcess[str], float]:
    t0 = time.perf_counter()
    proc = subprocess.run(
        argv,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        check=check,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return proc, elapsed_ms


def run_git(cwd: Path, *args: str, check: bool = True, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    proc, _ = run_cmd(["git", *args], cwd=cwd, env=clean_git_env(extra_env), check=check)
    return proc


def snapshot_tree(root: Path) -> set[tuple[str, int, int]]:
    """Return relative paths, sizes, and mtime_ns for all non-.git entries."""
    entries: set[tuple[str, int, int]] = set()
    for path in root.rglob("*"):
        rel = path.relative_to(root)
        if rel.parts and rel.parts[0] == ".git":
            continue
        stat = path.lstat()
        entries.add((rel.as_posix(), stat.st_size, stat.st_mtime_ns))
    return entries


def normalize_excluding_branch(stdout: str) -> str:
    return "\n".join(line for line in stdout.splitlines() if not line.startswith("Branch:"))


def extract_section_after_changed_paths(stdout: str) -> str:
    lines = stdout.splitlines()
    for idx, line in enumerate(lines):
        if line.startswith("## "):
            return "\n".join(lines[idx:])
    return ""


def build_throwaway_fixture(base_dir: Path) -> dict[str, Any]:
    """Create a bare remote, primary repo, and linked clean/dirty throwaway worktrees."""
    bare = base_dir / "remote.git"
    bare.mkdir()
    run_git(bare, "init", "--bare", "-b", "main")

    primary = base_dir / "primary"
    run_git(base_dir, "clone", str(bare), str(primary))
    run_git(primary, "checkout", "-B", "main")

    (primary / "README.md").write_text("# Throwaway SZM fixture\n", encoding="utf-8")
    (primary / "new ui").mkdir()
    (primary / "new ui" / "app config.json").write_text('{"unit": "mm"}\n', encoding="utf-8")
    (primary / "dir with spaces").mkdir()
    (primary / "dir with spaces" / "old name.txt").write_text("original\n", encoding="utf-8")
    (primary / "dir with spaces" / "staged doc.md").write_text("# doc\n", encoding="utf-8")

    run_git(primary, "add", ".")
    run_git(primary, "commit", "-m", "initial fixture commit")
    run_git(primary, "push", "-u", "origin", "main")
    base_sha = run_git(primary, "rev-parse", "HEAD").stdout.strip()

    # 1. Clean linked worktree with configured upstream (origin/main)
    wt_clean_up = base_dir / "wt_clean_upstream"
    run_git(primary, "worktree", "add", "-b", "feat/clean-upstream", "--track", str(wt_clean_up), "origin/main")

    # 2. Clean linked worktree with absent upstream (--no-track)
    wt_no_up = base_dir / "wt_no_upstream"
    run_git(primary, "worktree", "add", "-b", "feat/no-upstream", "--no-track", str(wt_no_up), base_sha)

    # 3. Clean linked worktree in detached HEAD state (absent upstream)
    wt_detached = base_dir / "wt_detached"
    run_git(primary, "worktree", "add", "--detach", str(wt_detached), base_sha)

    # 4. Clean linked worktree with dangling upstream config (missing remote ref)
    wt_dangling = base_dir / "wt_dangling_upstream"
    run_git(primary, "worktree", "add", "-b", "feat/dangling-up", "--no-track", str(wt_dangling), base_sha)
    run_git(wt_dangling, "config", "branch.feat/dangling-up.remote", "origin")
    run_git(wt_dangling, "config", "branch.feat/dangling-up.merge", "refs/heads/deleted-remote-branch")

    # 5. Clean linked worktree 1 commit ahead of origin/main (committed spaced path)
    wt_ahead = base_dir / "wt_ahead_clean"
    run_git(primary, "worktree", "add", "-b", "feat/ahead-clean", "--track", str(wt_ahead), "origin/main")
    (wt_ahead / "new ui" / "committed spaced file.txt").write_text("committed change\n", encoding="utf-8")
    run_git(wt_ahead, "add", "new ui/committed spaced file.txt")
    run_git(wt_ahead, "commit", "-m", "add committed spaced file")
    ahead_sha = run_git(wt_ahead, "rev-parse", "HEAD").stdout.strip()

    # 6. Dirty linked worktree (absent upstream + rich set of spaced paths)
    wt_dirty = base_dir / "wt_dirty_spaces"
    run_git(primary, "worktree", "add", "-b", "feat/dirty-spaces", "--no-track", str(wt_dirty), base_sha)
    (wt_dirty / "new ui" / "app config.json").write_text(
        f'{{"unit": "mm", "secret": "{FILE_SECRET_SENTINEL}"}}\n', encoding="utf-8"
    )
    (wt_dirty / "dir with spaces" / "staged doc.md").write_text("# modified staged doc\n", encoding="utf-8")
    run_git(wt_dirty, "add", "dir with spaces/staged doc.md")
    run_git(wt_dirty, "mv", "dir with spaces/old name.txt", "dir with spaces/new name.txt")
    (wt_dirty / "new ui" / "untracked with spaces.txt").write_text("untracked\n", encoding="utf-8")
    (wt_dirty / "untracked dir with spaces").mkdir()
    (wt_dirty / "untracked dir with spaces" / "nested file with spaces.txt").write_text(
        "nested untracked\n", encoding="utf-8"
    )
    (wt_dirty / "new ui" / "café spec.txt").write_text("non-ascii\n", encoding="utf-8")

    # 7. Dirty linked worktree with ONLY one unstaged modified spaced file (tests leading space preservation)
    wt_dirty_single = base_dir / "wt_dirty_single_unstaged"
    run_git(primary, "worktree", "add", "-b", "feat/dirty-single", "--no-track", str(wt_dirty_single), base_sha)
    (wt_dirty_single / "new ui" / "app config.json").write_text('{"unit": "m"}\n', encoding="utf-8")

    # 8. Non-Git directory
    non_git = base_dir / "not_a_git_repo"
    non_git.mkdir()

    # 9. Unborn HEAD repository (git init with 0 commits)
    unborn = base_dir / "unborn_repo"
    unborn.mkdir()
    run_git(unborn, "init", "-b", "main")

    return {
        "base_sha": base_sha,
        "ahead_sha": ahead_sha,
        "primary": primary,
        "wt_clean_up": wt_clean_up,
        "wt_no_up": wt_no_up,
        "wt_detached": wt_detached,
        "wt_dangling": wt_dangling,
        "wt_ahead": wt_ahead,
        "wt_dirty": wt_dirty,
        "wt_dirty_single": wt_dirty_single,
        "non_git": non_git,
        "unborn": unborn,
    }


def exercise_script(
    label: str,
    script_path: Path,
    script_bytes_data: bytes,
    script_source: str,
    revision: str | None,
    blob_sha: str | None,
    repo_root: Path | None,
    skip_real_checkout: bool,
) -> TargetSummary:
    checks: list[CheckResult] = []
    sha256 = hashlib.sha256(script_bytes_data).hexdigest()

    with tempfile.TemporaryDirectory(prefix="szm_1003_harness_") as tmp:
        tmp_path = Path(tmp)
        fx = build_throwaway_fixture(tmp_path)
        base_sha: str = fx["base_sha"]
        ahead_sha: str = fx["ahead_sha"]
        py = sys.executable

        def invoke(cwd: Path, cli_args: list[str], extra_env: dict[str, str] | None = None):
            return run_cmd([py, str(script_path), *cli_args], cwd=cwd, env=clean_git_env(extra_env))

        # Verify fixture upstream preconditions once
        up_check = run_git(fx["wt_clean_up"], "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
        assert up_check.stdout.strip() == "origin/main", f"fixture precondition failed: {up_check.stdout}"
        for absent_key in ("wt_no_up", "wt_detached", "wt_dangling"):
            rc_absent = run_git(
                fx[absent_key], "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}", check=False
            ).returncode
            assert rc_absent != 0, f"expected absent upstream in {absent_key}"

        # --- C01: Clean worktree baseline ---
        proc_clean, ms_clean = invoke(fx["wt_clean_up"], ["--task", "1.003"])
        c01_ok = (
            proc_clean.returncode == 0
            and proc_clean.stderr == ""
            and "# Agent handoff" in proc_clean.stdout
            and 'Task: "1.003"' in proc_clean.stdout
            and 'Branch: "feat/clean-upstream"' in proc_clean.stdout
            and f"HEAD: {base_sha}" in proc_clean.stdout
            and "    (clean)" in proc_clean.stdout
        )
        checks.append(CheckResult(
            check_id="C01",
            category="control",
            title="Clean linked worktree emits valid header, branch, HEAD SHA, and (clean)",
            status="PASS" if c01_ok else "FAIL",
            command="python3 scripts/agent_handoff.py --task 1.003  [cwd=wt_clean_upstream]",
            exit_code=proc_clean.returncode,
            duration_ms=round(ms_clean, 2),
            expected=f"exit 0; stderr 0 B; Task/Branch/HEAD={base_sha[:12]}... and '(clean)' present",
            measured=(
                f"exit {proc_clean.returncode}; {ms_clean:.2f} ms; "
                f"stdout {len(proc_clean.stdout.encode())} B ({len(proc_clean.stdout.splitlines())} lines); "
                f"stderr {len(proc_clean.stderr.encode())} B"
            ),
        ))

        # --- C02: Read-only & zero env-secret leakage ---
        before_snap = snapshot_tree(fx["wt_clean_up"])
        before_status = run_git(fx["wt_clean_up"], "status", "--porcelain=v2").stdout
        proc_sec, ms_sec = invoke(
            fx["wt_clean_up"], ["--task", "1.003"], extra_env={"SZM_TEST_SECRET_TOKEN": ENV_SECRET_SENTINEL}
        )
        after_snap = snapshot_tree(fx["wt_clean_up"])
        after_status = run_git(fx["wt_clean_up"], "status", "--porcelain=v2").stdout
        fs_delta = len(before_snap.symmetric_difference(after_snap))
        leaked_env = (proc_sec.stdout + proc_sec.stderr).count(ENV_SECRET_SENTINEL)
        c02_ok = proc_sec.returncode == 0 and fs_delta == 0 and before_status == after_status and leaked_env == 0
        checks.append(CheckResult(
            check_id="C02",
            category="control",
            title="Read-only execution with zero filesystem writes and zero env-secret leakage",
            status="PASS" if c02_ok else "FAIL",
            command="SZM_TEST_SECRET_TOKEN=<sentinel> python3 scripts/agent_handoff.py --task 1.003",
            exit_code=proc_sec.returncode,
            duration_ms=round(ms_sec, 2),
            expected="exit 0; 0 filesystem entries changed; 0 secret sentinel matches",
            measured=f"exit {proc_sec.returncode}; {ms_sec:.2f} ms; {fs_delta} fs diffs; {leaked_env} env sentinel matches",
        ))

        # --- A01: Base template prompt present ---
        has_base_prompt = bool(re.search(r"\bbase\s*(sha|commit|:)", proc_clean.stdout, re.I))
        checks.append(CheckResult(
            check_id="A01",
            category="contract",
            title="Template includes an explicit base SHA field/prompt",
            status="PASS" if has_base_prompt else "FAIL",
            command="inspect stdout of clean run for base SHA field",
            exit_code=proc_clean.returncode,
            duration_ms=0.0,
            expected=">= 1 base SHA / base commit label in stdout",
            measured=f"{1 if has_base_prompt else 0} matching base field(s) in {len(proc_clean.stdout.splitlines())} lines",
        ))

        # --- A02: Actual base SHA reported dynamically or accepted via --base ---
        proc_ahead, ms_ahead = invoke(fx["wt_ahead"], ["--task", "1.003"])
        proc_base_flag, ms_base_flag = invoke(fx["wt_ahead"], ["--task", "1.003", "--base", base_sha])
        dynamic_base_reported = proc_ahead.returncode == 0 and base_sha in proc_ahead.stdout
        cli_base_accepted = proc_base_flag.returncode == 0 and base_sha in proc_base_flag.stdout
        a02_ok = dynamic_base_reported or cli_base_accepted
        checks.append(CheckResult(
            check_id="A02",
            category="contract",
            title="Actual base SHA reported dynamically (merge-base) or accepted via --base",
            status="PASS" if a02_ok else "FAIL",
            command="python3 scripts/agent_handoff.py --task 1.003 [--base <sha>]  [cwd=wt_ahead_clean]",
            exit_code=proc_base_flag.returncode,
            duration_ms=round(ms_ahead + ms_base_flag, 2),
            expected=f"base SHA {base_sha[:12]}... reported (distinct from HEAD {ahead_sha[:12]}...) or --base exit 0",
            measured=(
                f"default run exit {proc_ahead.returncode} (base SHA present: {dynamic_base_reported}); "
                f"--base run exit {proc_base_flag.returncode} ({ms_ahead + ms_base_flag:.2f} ms)"
            ),
            detail=proc_base_flag.stderr.strip().splitlines()[-1] if proc_base_flag.stderr.strip() else "",
        ))

        # --- A03: Target template prompt present ---
        has_target_prompt = bool(re.search(r"\btarget\b", proc_clean.stdout, re.I))
        checks.append(CheckResult(
            check_id="A03",
            category="contract",
            title="Template includes an explicit target branch/ref field",
            status="PASS" if has_target_prompt else "FAIL",
            command="inspect stdout of clean run for target field",
            exit_code=proc_clean.returncode,
            duration_ms=0.0,
            expected=">= 1 target branch/ref label in stdout",
            measured=f"{len(re.findall(r'target', proc_clean.stdout, re.I))} 'target' occurrences in stdout",
        ))

        # --- A04: Actual target / configured upstream ref reported dynamically or accepted via --target ---
        proc_target_flag, ms_target_flag = invoke(fx["wt_clean_up"], ["--task", "1.003", "--target", "origin/main"])
        dynamic_target_reported = "origin/main" in proc_clean.stdout
        cli_target_accepted = proc_target_flag.returncode == 0 and "origin/main" in proc_target_flag.stdout
        a04_ok = dynamic_target_reported or cli_target_accepted
        checks.append(CheckResult(
            check_id="A04",
            category="contract",
            title="Configured upstream/target ref ('origin/main') reported dynamically or accepted via --target",
            status="PASS" if a04_ok else "FAIL",
            command="python3 scripts/agent_handoff.py --task 1.003 [--target origin/main]  [cwd=wt_clean_upstream]",
            exit_code=proc_target_flag.returncode,
            duration_ms=round(ms_target_flag, 2),
            expected="'origin/main' reported in default run or --target exit 0",
            measured=(
                f"default run 'origin/main' present: {dynamic_target_reported}; "
                f"--target run exit {proc_target_flag.returncode} ({ms_target_flag:.2f} ms)"
            ),
            detail=proc_target_flag.stderr.strip().splitlines()[-1] if proc_target_flag.stderr.strip() else "",
        ))

        # --- C03: Absent upstream non-crash control (3 variants) ---
        proc_no_up, ms_no_up = invoke(fx["wt_no_up"], ["--task", "1.003"])
        proc_det, ms_det = invoke(fx["wt_detached"], ["--task", "1.003"])
        proc_dang, ms_dang = invoke(fx["wt_dangling"], ["--task", "1.003"])
        absent_runs = [proc_no_up, proc_det, proc_dang]
        passed_absent = sum(1 for p in absent_runs if p.returncode == 0 and p.stderr == "" and f"HEAD: {base_sha}" in p.stdout)
        checks.append(CheckResult(
            check_id="C03",
            category="control",
            title="Absent upstream does not crash (local --no-track, detached HEAD, dangling upstream)",
            status="PASS" if passed_absent == 3 else "FAIL",
            command="python3 scripts/agent_handoff.py --task 1.003  [3 absent-upstream worktrees]",
            exit_code=max(p.returncode for p in absent_runs),
            duration_ms=round(ms_no_up + ms_det + ms_dang, 2),
            expected="3/3 exit 0, 0 B stderr, exact HEAD SHA emitted",
            measured=(
                f"{passed_absent}/3 passed; exits={[p.returncode for p in absent_runs]}; "
                f"total {ms_no_up + ms_det + ms_dang:.2f} ms"
            ),
        ))

        # --- A05: Absent upstream explicitly reported & distinguished from configured upstream ---
        norm_up = normalize_excluding_branch(proc_clean.stdout).splitlines()
        norm_no = normalize_excluding_branch(proc_no_up.stdout).splitlines()
        norm_dang = normalize_excluding_branch(proc_dang.stdout).splitlines()
        diff_lines_no = sum(1 for a, b in zip(norm_up, norm_no) if a != b) + abs(len(norm_up) - len(norm_no))
        diff_lines_dang = sum(1 for a, b in zip(norm_up, norm_dang) if a != b) + abs(len(norm_up) - len(norm_dang))
        explicit_absent_marker = bool(
            re.search(r"upstream.*(absent|none|not configured|unconfigured|missing)", proc_no_up.stdout, re.I)
        )
        a05_ok = diff_lines_no > 0 and diff_lines_dang > 0 and explicit_absent_marker
        checks.append(CheckResult(
            check_id="A05",
            category="contract",
            title="Absent upstream is explicitly reported and distinguished from configured upstream",
            status="PASS" if a05_ok else "FAIL",
            command="compare stdout (excluding Branch line): wt_clean_upstream vs wt_no_upstream & wt_dangling_upstream",
            exit_code=proc_no_up.returncode,
            duration_ms=0.0,
            expected="> 0 differing lines and explicit absent-upstream indicator",
            measured=(
                f"{diff_lines_no} differing lines (no-track vs upstream); "
                f"{diff_lines_dang} differing lines (dangling vs upstream); "
                f"explicit absent marker: {explicit_absent_marker}"
            ),
        ))

        # --- A06: Detached HEAD explicitly labeled ---
        branch_line_det = next((l for l in proc_det.stdout.splitlines() if l.startswith("Branch:")), "")
        detached_labeled = bool(re.search(r"detached", proc_det.stdout, re.I))
        checks.append(CheckResult(
            check_id="A06",
            category="contract",
            title="Detached HEAD worktree is labeled as detached (not bare Branch: \"HEAD\")",
            status="PASS" if detached_labeled else "FAIL",
            command="python3 scripts/agent_handoff.py --task 1.003  [cwd=wt_detached]",
            exit_code=proc_det.returncode,
            duration_ms=round(ms_det, 2),
            expected="explicit detached-HEAD indicator in stdout",
            measured=f"{branch_line_det!r}; 'detached' matches: {len(re.findall(r'detached', proc_det.stdout, re.I))}",
        ))

        # --- C04: Dirty paths with spaces (modified, staged, renamed, tracked-dir untracked, non-ASCII, single unstaged) ---
        proc_dirty, ms_dirty = invoke(fx["wt_dirty"], ["--task", "1.003"])
        proc_single, ms_single = invoke(fx["wt_dirty_single"], ["--task", "1.003"])
        expected_dirty_lines = [
            '     M "new ui/app config.json"',
            '    M  "dir with spaces/staged doc.md"',
            '    R  "dir with spaces/old name.txt" -> "dir with spaces/new name.txt"',
            '    ?? "new ui/untracked with spaces.txt"',
            '    ?? "new ui/caf\\303\\251 spec.txt"',
        ]
        found_dirty = [line for line in expected_dirty_lines if line in proc_dirty.stdout.splitlines()]
        single_leading_ok = '     M "new ui/app config.json"' in proc_single.stdout.splitlines()
        leaked_file = (proc_dirty.stdout + proc_dirty.stderr).count(FILE_SECRET_SENTINEL)
        c04_ok = (
            proc_dirty.returncode == 0
            and proc_single.returncode == 0
            and len(found_dirty) == len(expected_dirty_lines)
            and single_leading_ok
            and "(clean)" not in proc_dirty.stdout
            and leaked_file == 0
        )
        checks.append(CheckResult(
            check_id="C04",
            category="control",
            title="Dirty worktree reports modified, staged, renamed, untracked, non-ASCII spaced paths without leaking contents",
            status="PASS" if c04_ok else "FAIL",
            command="python3 scripts/agent_handoff.py --task 1.003  [cwd=wt_dirty_spaces & wt_dirty_single_unstaged]",
            exit_code=max(proc_dirty.returncode, proc_single.returncode),
            duration_ms=round(ms_dirty + ms_single, 2),
            expected="5/5 spaced status lines matched; single-file leading space preserved; 0 file-body sentinel leaks",
            measured=(
                f"{len(found_dirty)}/{len(expected_dirty_lines)} matched; "
                f"single-file leading space ok={single_leading_ok}; "
                f"{leaked_file} file-body sentinel matches ({ms_dirty + ms_single:.2f} ms)"
            ),
        ))

        # --- A07: Nested untracked file inside new untracked directory with spaces ---
        nested_reported = "nested file with spaces.txt" in proc_dirty.stdout
        dir_collapsed = '    ?? "untracked dir with spaces/"' in proc_dirty.stdout.splitlines()
        checks.append(CheckResult(
            check_id="A07",
            category="contract",
            title="Nested untracked file inside new untracked spaced directory is listed individually",
            status="PASS" if nested_reported else "FAIL",
            command="inspect wt_dirty_spaces output for 'untracked dir with spaces/nested file with spaces.txt'",
            exit_code=proc_dirty.returncode,
            duration_ms=0.0,
            expected="path containing 'nested file with spaces.txt' listed",
            measured=f"nested file listed={nested_reported}; directory collapsed to '?? \"untracked dir with spaces/\"'={dir_collapsed}",
        ))

        # --- A08: Committed changed paths with spaces ahead of base reported in clean worktree ---
        committed_spaced_reported = "committed spaced file.txt" in proc_ahead.stdout
        ahead_says_clean_only = "    (clean)" in proc_ahead.stdout and not committed_spaced_reported
        checks.append(CheckResult(
            check_id="A08",
            category="contract",
            title="Clean worktree ahead of base reports committed changed path with spaces",
            status="PASS" if committed_spaced_reported else "FAIL",
            command="python3 scripts/agent_handoff.py --task 1.003  [cwd=wt_ahead_clean; 1 commit ahead of origin/main]",
            exit_code=proc_ahead.returncode,
            duration_ms=round(ms_ahead, 2),
            expected="'new ui/committed spaced file.txt' reported in output",
            measured=f"committed spaced path present={committed_spaced_reported}; reported '(clean)' only={ahead_says_clean_only}",
        ))

        # --- A09: Subdirectory invocation emits canonical repo-root-relative paths with spaces ---
        proc_sub, ms_sub = invoke(fx["wt_dirty"] / "new ui", ["--task", "1.003"])
        canonical_ui = '     M "new ui/app config.json"' in proc_sub.stdout.splitlines()
        canonical_dir = '    M  "dir with spaces/staged doc.md"' in proc_sub.stdout.splitlines()
        has_dotdot = "../dir with spaces/" in proc_sub.stdout
        a09_ok = proc_sub.returncode == 0 and canonical_ui and canonical_dir and not has_dotdot
        checks.append(CheckResult(
            check_id="A09",
            category="contract",
            title="Subdirectory invocation reports canonical repo-root-relative paths with spaces",
            status="PASS" if a09_ok else "FAIL",
            command='python3 scripts/agent_handoff.py --task 1.003  [cwd=wt_dirty_spaces/"new ui"]',
            exit_code=proc_sub.returncode,
            duration_ms=round(ms_sub, 2),
            expected='canonical "new ui/app config.json" and "dir with spaces/staged doc.md" with 0 "../" prefixes',
            measured=(
                f"exit {proc_sub.returncode}; canonical 'new ui/' prefix={canonical_ui}; "
                f"canonical 'dir with spaces/'={canonical_dir}; '../' drift present={has_dotdot} ({ms_sub:.2f} ms)"
            ),
        ))

        # --- A10: Distinct Failed and Skipped/Blocked/Not-run template fields present ---
        has_failed_field = bool(re.search(r"^\s*-\s*Failed\b", proc_clean.stdout, re.I | re.M))
        has_skipped_field = bool(
            re.search(r"^\s*-\s*(Skipped|Blocked|Not run|Unresolved)\b", proc_clean.stdout, re.I | re.M)
        )
        a10_ok = has_failed_field and has_skipped_field
        checks.append(CheckResult(
            check_id="A10",
            category="contract",
            title="Template separates Failed and Skipped/Blocked/Not-run/Unresolved checks from Passed",
            status="PASS" if a10_ok else "FAIL",
            command="inspect stdout of clean run for distinct Failed and Skipped/Blocked/Unresolved bullets",
            exit_code=proc_clean.returncode,
            duration_ms=0.0,
            expected="both Failed and Skipped/Blocked/Not-run/Unresolved bullets present",
            measured=f"Failed bullet present={has_failed_field}; Skipped/Blocked/Unresolved bullet present={has_skipped_field}",
        ))

        # --- A11: Dynamic unresolved-check state reported (dirty warning or --unresolved CLI) ---
        clean_sections = extract_section_after_changed_paths(proc_clean.stdout)
        dirty_sections = extract_section_after_changed_paths(proc_dirty.stdout)
        dirty_flags_unresolved = clean_sections != dirty_sections and bool(
            re.search(r"(uncommitted|dirty|unresolved|unverified)", dirty_sections, re.I)
        )
        proc_unres, ms_unres = invoke(fx["wt_clean_up"], ["--task", "1.003", "--unresolved", "cmake unavailable"])
        cli_unresolved_accepted = proc_unres.returncode == 0 and "cmake unavailable" in proc_unres.stdout
        a11_ok = dirty_flags_unresolved or cli_unresolved_accepted
        checks.append(CheckResult(
            check_id="A11",
            category="contract",
            title="Unresolved checks reported dynamically (dirty-tree warning or --unresolved CLI flag)",
            status="PASS" if a11_ok else "FAIL",
            command='python3 scripts/agent_handoff.py --task 1.003 [--unresolved "cmake unavailable"]',
            exit_code=proc_unres.returncode,
            duration_ms=round(ms_unres, 2),
            expected="dirty worktree flags unverified local changes or --unresolved exits 0 and prints item",
            measured=(
                f"clean vs dirty section diff bytes={abs(len(clean_sections) - len(dirty_sections))} "
                f"(identical={clean_sections == dirty_sections}); "
                f"--unresolved exit {proc_unres.returncode} ({ms_unres:.2f} ms)"
            ),
            detail=proc_unres.stderr.strip().splitlines()[-1] if proc_unres.stderr.strip() else "",
        ))

        # --- C05: Non-Git directory meaningful failure ---
        proc_ng, ms_ng = invoke(
            fx["non_git"], ["--task", "1.003"], extra_env={"GIT_CEILING_DIRECTORIES": str(tmp_path)}
        )
        c05_ok = (
            proc_ng.returncode == 1
            and proc_ng.stdout == ""
            and "Cannot inspect Git worktree; run inside a Git repository." in proc_ng.stderr
        )
        checks.append(CheckResult(
            check_id="C05",
            category="control",
            title="Meaningful failure: non-Git directory exits 1 with clean error message",
            status="PASS" if c05_ok else "FAIL",
            command="GIT_CEILING_DIRECTORIES=<tmp> python3 scripts/agent_handoff.py --task 1.003  [cwd=not_a_git_repo]",
            exit_code=proc_ng.returncode,
            duration_ms=round(ms_ng, 2),
            expected="exit 1; stdout 0 B; stderr explains Git worktree inspection failure",
            measured=(
                f"exit {proc_ng.returncode}; {ms_ng:.2f} ms; "
                f"stdout {len(proc_ng.stdout.encode())} B; stderr={proc_ng.stderr.strip()!r}"
            ),
        ))

        # --- C06: Missing --task meaningful failure ---
        proc_noarg, ms_noarg = invoke(fx["wt_clean_up"], [])
        c06_ok = proc_noarg.returncode == 2 and proc_noarg.stdout == "" and "--task" in proc_noarg.stderr
        checks.append(CheckResult(
            check_id="C06",
            category="control",
            title="Meaningful failure: missing required --task exits 2",
            status="PASS" if c06_ok else "FAIL",
            command="python3 scripts/agent_handoff.py  [no arguments]",
            exit_code=proc_noarg.returncode,
            duration_ms=round(ms_noarg, 2),
            expected="exit 2; stdout 0 B; stderr requires --task",
            measured=(
                f"exit {proc_noarg.returncode}; {ms_noarg:.2f} ms; "
                f"stdout {len(proc_noarg.stdout.encode())} B; stderr={proc_noarg.stderr.strip().splitlines()[-1]!r}"
            ),
        ))

        # --- C07: Task newline/quote injection control ---
        injected = "1.003\nHEAD: 0000000000000000000000000000000000000000"
        proc_inj, ms_inj = invoke(fx["wt_clean_up"], ["--task", injected])
        head_lines = [l for l in proc_inj.stdout.splitlines() if l.startswith("HEAD:")]
        c07_ok = (
            proc_inj.returncode == 0
            and 'Task: "1.003\\nHEAD: 0000000000000000000000000000000000000000"' in proc_inj.stdout
            and head_lines == [f"HEAD: {base_sha}"]
        )
        checks.append(CheckResult(
            check_id="C07",
            category="control",
            title="Newline injection in --task is JSON-escaped onto a single line without spoofing HEAD",
            status="PASS" if c07_ok else "FAIL",
            command="python3 scripts/agent_handoff.py --task '1.003\\nHEAD: 0000...'",
            exit_code=proc_inj.returncode,
            duration_ms=round(ms_inj, 2),
            expected="exit 0; single JSON-escaped Task line; exactly 1 HEAD line matching real commit",
            measured=f"exit {proc_inj.returncode}; {ms_inj:.2f} ms; {len(head_lines)} HEAD line(s): {head_lines}",
        ))

        # --- A12: Blank / whitespace-only --task rejected ---
        proc_empty, ms_empty = invoke(fx["wt_clean_up"], ["--task", ""])
        proc_ws, ms_ws = invoke(fx["wt_clean_up"], ["--task", "   "])
        a12_ok = proc_empty.returncode != 0 and proc_ws.returncode != 0
        checks.append(CheckResult(
            check_id="A12",
            category="contract",
            title="Empty or whitespace-only --task identifier is rejected with nonzero exit code",
            status="PASS" if a12_ok else "FAIL",
            command='python3 scripts/agent_handoff.py --task ""  &  --task "   "',
            exit_code=proc_empty.returncode,
            duration_ms=round(ms_empty + ms_ws, 2),
            expected="nonzero exit code for both empty and whitespace-only --task",
            measured=f"empty exit {proc_empty.returncode}; whitespace exit {proc_ws.returncode} ({ms_empty + ms_ws:.2f} ms)",
        ))

        # --- A13: Unborn HEAD distinguished from non-Git directory ---
        proc_ub, ms_ub = invoke(fx["unborn"], ["--task", "1.003"])
        misleading_non_git = "run inside a Git repository" in proc_ub.stderr
        a13_ok = not misleading_non_git
        checks.append(CheckResult(
            check_id="A13",
            category="contract",
            title="Unborn HEAD (git init, 0 commits) is distinguished from non-Git directory",
            status="PASS" if a13_ok else "FAIL",
            command="python3 scripts/agent_handoff.py --task 1.003  [cwd=unborn_repo]",
            exit_code=proc_ub.returncode,
            duration_ms=round(ms_ub, 2),
            expected="reports unborn HEAD / no commits instead of 'run inside a Git repository'",
            measured=(
                f"exit {proc_ub.returncode}; {ms_ub:.2f} ms; "
                f"misleading non-Git stderr={misleading_non_git}; stderr={proc_ub.stderr.strip()!r}"
            ),
        ))

        # --- A14: Template aligns with consolidated single-plan job IDs ---
        has_retired_batch = "Roadmap plan and stable batch ID" in proc_clean.stdout
        has_single_plan_id = bool(re.search(r"single plan|job id|dotted id|N\.XXX", proc_clean.stdout, re.I))
        a14_ok = (not has_retired_batch) and has_single_plan_id
        checks.append(CheckResult(
            check_id="A14",
            category="contract",
            title="Template aligns with single-plan job IDs rather than retired roadmap batch IDs",
            status="PASS" if a14_ok else "FAIL",
            command="inspect stdout of clean run for plan/job ID terminology",
            exit_code=proc_clean.returncode,
            duration_ms=0.0,
            expected="references single-plan job ID (N.XXX) and omits retired 'Roadmap plan and stable batch ID'",
            measured=f"retired batch label present={has_retired_batch}; single-plan job ID prompt present={has_single_plan_id}",
        ))

        # --- R01 & R02: Real isolated sparse-index checkout of pinned SZM Forge commit ---
        if skip_real_checkout or repo_root is None or revision is None:
            reason = "skipped by --skip-real-checkout" if skip_real_checkout else "no Git commit revision supplied"
            checks.append(CheckResult(
                check_id="R01",
                category="real-checkout",
                title="Isolated sparse-index checkout of pinned SZM Forge commit (clean + dirty 'new ui/' path)",
                status="UNAVAILABLE",
                command="isolated git sparse-checkout of pinned revision",
                exit_code=None,
                duration_ms=0.0,
                expected="clean + dirty run against real repo commit",
                measured=f"UNAVAILABLE ({reason})",
            ))
            checks.append(CheckResult(
                check_id="R02",
                category="real-checkout",
                title="Automated unittest / workflow coverage of scripts/agent_handoff.py on pinned commit",
                status="UNAVAILABLE",
                command="python3 -m unittest scripts.test_forge_dev -q",
                exit_code=None,
                duration_ms=0.0,
                expected="unittest suite passes and covers agent_handoff.py",
                measured=f"UNAVAILABLE ({reason})",
            ))
        else:
            r01, r02 = run_real_checkout_checks(repo_root, revision, tmp_path)
            checks.extend([r01, r02])

    return TargetSummary(
        label=label,
        revision=revision,
        script_source=script_source,
        blob_sha=blob_sha,
        script_sha256=sha256,
        script_bytes=len(script_bytes_data),
        script_lines=len(script_bytes_data.splitlines()),
        checks=checks,
    )


def run_real_checkout_checks(repo_root: Path, revision: str, tmp_path: Path) -> tuple[CheckResult, CheckResult]:
    t0 = time.perf_counter()
    clone = tmp_path / f"real_{revision[:10]}"
    run_git(tmp_path, "init", "-q", str(clone))
    alt_file = clone / ".git" / "objects" / "info" / "alternates"
    git_common_dir = Path(run_git(repo_root, "rev-parse", "--git-common-dir").stdout.strip())
    if not git_common_dir.is_absolute():
        git_common_dir = (repo_root / git_common_dir).resolve()
    alt_file.write_text(str(git_common_dir / "objects") + "\n", encoding="utf-8")

    run_git(clone, "sparse-checkout", "init", "--cone", "--sparse-index")
    run_git(clone, "sparse-checkout", "set", "scripts", "new ui", "docs", "tests", "agent_plans", ".github")
    run_git(clone, "checkout", "--detach", revision)

    # Clean run inside real SZM Forge commit
    proc_c, ms_c = run_cmd([sys.executable, SCRIPT_REL_PATH, "--task", "1.003"], cwd=clone, env=clean_git_env())

    # Dirty real spaced directory "new ui/"
    pkg = clone / "new ui" / "package.json"
    orig_pkg = pkg.read_text(encoding="utf-8")
    pkg.write_text(orig_pkg + "\n", encoding="utf-8")
    untracked_ui = clone / "new ui" / "1003 throwaway dirty.txt"
    untracked_ui.write_text("throwaway\n", encoding="utf-8")
    proc_d, ms_d = run_cmd([sys.executable, SCRIPT_REL_PATH, "--task", "1.003"], cwd=clone, env=clean_git_env())

    # Restore clean state for unittest
    pkg.write_text(orig_pkg, encoding="utf-8")
    untracked_ui.unlink()

    r01_ms = (time.perf_counter() - t0) * 1000.0
    r01_ok = (
        proc_c.returncode == 0
        and f"HEAD: {revision}" in proc_c.stdout
        and "    (clean)" in proc_c.stdout
        and proc_d.returncode == 0
        and '     M "new ui/package.json"' in proc_d.stdout.splitlines()
        and '    ?? "new ui/1003 throwaway dirty.txt"' in proc_d.stdout.splitlines()
    )
    r01 = CheckResult(
        check_id="R01",
        category="real-checkout",
        title="Isolated sparse-index checkout of pinned SZM Forge commit (clean + dirty 'new ui/' path)",
        status="PASS" if r01_ok else "FAIL",
        command=f"sparse-checkout --detach {revision[:12]} && python3 scripts/agent_handoff.py --task 1.003 (clean & dirty)",
        exit_code=max(proc_c.returncode, proc_d.returncode),
        duration_ms=round(r01_ms, 2),
        expected=f"clean HEAD={revision[:12]}... + '(clean)'; dirty reports 'new ui/package.json' & 'new ui/1003 throwaway dirty.txt'",
        measured=(
            f"clean exit {proc_c.returncode} ({ms_c:.2f} ms, {len(proc_c.stdout.encode())} B); "
            f"dirty exit {proc_d.returncode} ({ms_d:.2f} ms); total checkout+runs {r01_ms:.2f} ms"
        ),
    )

    # R02: Run scripts.test_forge_dev and verify whether agent_handoff.py is covered by tests or workflow steps
    proc_ut, ms_ut = run_cmd(
        [sys.executable, "-m", "unittest", "scripts.test_forge_dev", "-q"], cwd=clone, env=clean_git_env()
    )
    test_text = (clone / "scripts" / "test_forge_dev.py").read_text(encoding="utf-8") if (clone / "scripts" / "test_forge_dev.py").is_file() else ""
    wf_path = clone / ".github" / "workflows" / "developer-tooling.yml"
    wf_text = wf_path.read_text(encoding="utf-8") if wf_path.is_file() else ""
    test_refs = len(re.findall(r"agent_handoff", test_text))
    wf_trigger_refs = len(re.findall(r"scripts/agent_handoff\.py", wf_text))
    wf_jobs_text = wf_text.split("\njobs:", 1)[1] if "\njobs:" in wf_text else ""
    wf_job_refs = len(re.findall(r"agent_handoff", wf_jobs_text))
    ran_match = re.search(r"Ran (\d+) tests?", proc_ut.stderr)
    ran_count = int(ran_match.group(1)) if ran_match else 0
    r02_ok = proc_ut.returncode == 0 and (test_refs > 0 or wf_job_refs > 0)
    r02 = CheckResult(
        check_id="R02",
        category="real-checkout",
        title="Automated unittest / workflow coverage exercises scripts/agent_handoff.py on pinned commit",
        status="PASS" if r02_ok else "FAIL",
        command="python3 -m unittest scripts.test_forge_dev -q  + inspect test_forge_dev.py & developer-tooling.yml",
        exit_code=proc_ut.returncode,
        duration_ms=round(ms_ut, 2),
        expected="unittest passes AND >= 1 test or CI step executes scripts/agent_handoff.py",
        measured=(
            f"unittest exit {proc_ut.returncode} ({ran_count} tests in {ms_ut:.2f} ms); "
            f"test_forge_dev refs={test_refs}; workflow path-filter refs={wf_trigger_refs}; "
            f"workflow job-step refs={wf_job_refs}"
        ),
    )
    return r01, r02


def unavailable_environment_checks() -> list[CheckResult]:
    return [
        CheckResult(
            check_id="U01",
            category="unavailable",
            title="Live remote GitHub Actions workflow execution / dispatch on PR #50 or PR #48",
            status="UNAVAILABLE",
            command="not executed (read-only offline verification harness)",
            exit_code=None,
            duration_ms=0.0,
            expected="hosted CI execution on candidate revision",
            measured="UNAVAILABLE locally; inspect recorded GitHub statusCheckRollup on exact tested SHA separately",
        ),
        CheckResult(
            check_id="U02",
            category="unavailable",
            title="Non-Linux filesystem quoting (Windows CRLF/backslashes, macOS NFD paths) & 184k-file non-sparse checkout",
            status="UNAVAILABLE",
            command="platform-specific filesystem checks",
            exit_code=None,
            duration_ms=0.0,
            expected="cross-OS quoting and full-tree timing",
            measured="UNAVAILABLE on Linux sandbox host; sparse-index cone checkout avoids 182,421 tracked files under codes/",
        ),
    ]


def resolve_git_target(repo_root: Path, rev: str) -> tuple[str, str, bytes]:
    commit_proc = run_git(repo_root, "rev-parse", "--verify", f"{rev}^{{commit}}", check=False)
    if commit_proc.returncode != 0:
        raise ValueError(
            f"Commit {rev!r} is not present in {repo_root}. Fetch it first, e.g.: "
            "git fetch origin refs/pull/50/head:refs/remotes/origin/pr-50 "
            "refs/pull/48/head:refs/remotes/origin/pr-48"
        )
    full_sha = commit_proc.stdout.strip()
    blob_proc = run_git(repo_root, "rev-parse", "--verify", f"{full_sha}:{SCRIPT_REL_PATH}", check=False)
    if blob_proc.returncode != 0:
        raise ValueError(f"{SCRIPT_REL_PATH} does not exist at commit {full_sha}")
    blob_sha = blob_proc.stdout.strip()
    raw = subprocess.run(
        ["git", "show", f"{full_sha}:{SCRIPT_REL_PATH}"],
        cwd=repo_root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    ).stdout
    return full_sha, blob_sha, raw


def print_summary(summaries: list[TargetSummary], unavailable: list[CheckResult]) -> None:
    print("# SZM Forge 1.003 · Agent Handoff Verification Harness")
    print(f"Python: {sys.version.split()[0]}  |  Git: {run_git(Path.cwd(), '--version').stdout.strip()}")
    for target in summaries:
        counts = target.counts()
        print("\n" + "=" * 78)
        print(f"Target: {target.label}")
        print(f"  Source:   {target.script_source}")
        if target.revision:
            print(f"  Commit:   {target.revision}")
        if target.blob_sha:
            print(f"  Blob SHA: {target.blob_sha}")
        print(f"  SHA-256:  {target.script_sha256} ({target.script_bytes} bytes, {target.script_lines} lines)")
        print(
            f"  Summary:  PASS={counts['PASS']}  FAIL={counts['FAIL']}  UNAVAILABLE={counts['UNAVAILABLE']}"
        )
        print("-" * 78)
        for chk in target.checks:
            rc_str = "n/a" if chk.exit_code is None else str(chk.exit_code)
            print(f"[{chk.status:11s}] {chk.check_id} ({chk.category}) {chk.title}")
            print(f"              cmd:      {chk.command}")
            print(f"              expected: {chk.expected}")
            print(f"              measured: {chk.measured}  [exit={rc_str}, {chk.duration_ms:.2f} ms]")
            if chk.detail:
                print(f"              detail:   {chk.detail}")
    print("\n" + "=" * 78)
    print("Unavailable / out-of-scope environment checks:")
    for chk in unavailable:
        print(f"[{chk.status:11s}] {chk.check_id} {chk.title}")
        print(f"              note:     {chk.measured}")


def parse_args(argv: list[str]) -> argparse.Namespace:
    default_repo = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo",
        type=Path,
        default=default_repo,
        help="Path to the SZM Forge Git repository (default: inferred repo root)",
    )
    parser.add_argument(
        "--rev",
        action="append",
        dest="revs",
        help=(
            "Git commit/ref to test (repeatable). Defaults to pinned PR #50 "
            f"({PINNED_PR50_SHA[:12]}) and comparison PR #48 ({PINNED_PR48_SHA[:12]})."
        ),
    )
    parser.add_argument(
        "--script",
        type=Path,
        help="Direct path to an agent_handoff.py file to test instead of extracting from --rev",
    )
    parser.add_argument(
        "--skip-real-checkout",
        action="store_true",
        help="Skip isolated sparse-index checkout checks against the host repository",
    )
    parser.add_argument(
        "--json",
        type=Path,
        dest="json_out",
        help="Optional output path to write machine-readable JSON results (default: stdout only)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if not shutil.which("git"):
        print("Error: 'git' executable not found on PATH.", file=sys.stderr)
        return 2

    summaries: list[TargetSummary] = []
    try:
        if args.script is not None:
            script_path = args.script.resolve()
            if not script_path.is_file():
                print(f"Error: script not found: {script_path}", file=sys.stderr)
                return 2
            raw = script_path.read_bytes()
            summaries.append(
                exercise_script(
                    label=f"local-script ({script_path.name})",
                    script_path=script_path,
                    script_bytes_data=raw,
                    script_source=str(script_path),
                    revision=None,
                    blob_sha=None,
                    repo_root=None,
                    skip_real_checkout=args.skip_real_checkout,
                )
            )
        else:
            repo_root = args.repo.resolve()
            if args.revs:
                targets = [(rev, rev) for rev in args.revs]
            else:
                targets = [
                    ("PR #50 review input (pinned)", PINNED_PR50_SHA),
                    ("PR #48 comparison product (pinned)", PINNED_PR48_SHA),
                ]
            with tempfile.TemporaryDirectory(prefix="szm_1003_scripts_") as sdir:
                sdir_path = Path(sdir)
                for idx, (label, rev) in enumerate(targets):
                    full_sha, blob_sha, raw = resolve_git_target(repo_root, rev)
                    extracted = sdir_path / f"agent_handoff_{idx}_{full_sha[:10]}.py"
                    extracted.write_bytes(raw)
                    summaries.append(
                        exercise_script(
                            label=label,
                            script_path=extracted,
                            script_bytes_data=raw,
                            script_source=f"git:{full_sha}:{SCRIPT_REL_PATH}",
                            revision=full_sha,
                            blob_sha=blob_sha,
                            repo_root=repo_root,
                            skip_real_checkout=args.skip_real_checkout,
                        )
                    )
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Harness error: {exc}", file=sys.stderr)
        return 2

    unavailable = unavailable_environment_checks()
    print_summary(summaries, unavailable)

    if args.json_out is not None:
        payload = {
            "task": "1.003",
            "python": sys.version.split()[0],
            "git": run_git(Path.cwd(), "--version").stdout.strip(),
            "targets": [
                {
                    **{k: v for k, v in asdict(s).items() if k != "checks"},
                    "counts": s.counts(),
                    "checks": [asdict(c) for c in s.checks],
                }
                for s in summaries
            ],
            "unavailable_environment_checks": [asdict(u) for u in unavailable],
        }
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    total_fails = sum(s.counts()["FAIL"] for s in summaries)
    return 1 if total_fails > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
