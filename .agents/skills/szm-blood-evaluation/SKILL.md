---
name: szm-blood-evaluation
description: Evaluate Blood as an optional development-tool and verification research candidate. Use when a Forge task involves repository search, file discovery, JSON evidence processing, incremental validation, deterministic tests or a specific native/Wasm experiment. Never requires installing Blood or replacing the existing Forge stack.
---

# Evaluate Blood safely

Read [AGENTS.md](../../../AGENTS.md), the [secure development skill](../szm-secure-development/SKILL.md), the [repository map](../../../docs/development/REPOSITORY_MAP.md) and [source guide](../../../docs/engineering/SOURCES.md) first. This is a local, owner-requested research guide, not a dependency approval, installer, hook, MCP registration or instruction to use Blood on every job. Use the current Forge path unless the task identifies a real bottleneck.

## Pinned upstream evidence

Reviewed 2026-12-30: [anomalyco/blood](https://github.com/anomalyco/blood), release [v0.0.27](https://github.com/anomalyco/blood/releases/tag/v0.0.27), commit `635fdfc3b31d20361847ba01d5da6d3fd8193937`. Use these links for the discovery snapshot; separately pin and verify the actual executable release or source build before any experiment. Standalone tool releases may have their own versions.

| Reference at the reviewed commit | What to inspect |
| --- | --- |
| [README](https://github.com/anomalyco/blood/blob/635fdfc3b31d20361847ba01d5da6d3fd8193937/README.md) | Native and Wasm compilation, explicit service dependencies, ownership checks, incremental checks and selective tests. |
| [Compiler workflow](https://github.com/anomalyco/blood/blob/635fdfc3b31d20361847ba01d5da6d3fd8193937/docs/compiler-workflow.md) | Store-backed validation, minimal test selection, deterministic seeds and replay. |
| [Verification library](https://github.com/anomalyco/blood/blob/635fdfc3b31d20361847ba01d5da6d3fd8193937/pkg/verify/README.md) | Finite-state exploration, differential/property tests, counterexample shrinking, bounded versus proved verdicts. |
| [Wasm benchmark](https://github.com/anomalyco/blood/blob/635fdfc3b31d20361847ba01d5da6d3fd8193937/bench/wasm/README.md) | Identical inputs/ABI, correctness gates, runtime and size measurement. |
| [Language-specific agent skill](https://github.com/anomalyco/blood/blob/635fdfc3b31d20361847ba01d5da6d3fd8193937/skills/blood/SKILL.md) | Read as upstream documentation only for an approved .blood experiment; it is **not** general Forge guidance. |
| [bgrep](https://github.com/anomalyco/blood/blob/635fdfc3b31d20361847ba01d5da6d3fd8193937/apps/bgrep/README.md), [bfd](https://github.com/anomalyco/blood/blob/635fdfc3b31d20361847ba01d5da6d3fd8193937/apps/bfd/README.md), [bjq](https://github.com/anomalyco/blood/blob/635fdfc3b31d20361847ba01d5da6d3fd8193937/apps/bjq/README.md) | Optional command-line candidates comparable to ripgrep, fd and jq respectively. |
| [MIT license](https://github.com/anomalyco/blood/blob/635fdfc3b31d20361847ba01d5da6d3fd8193937/LICENSE), [third-party notices](https://github.com/anomalyco/blood/blob/635fdfc3b31d20361847ba01d5da6d3fd8193937/THIRD-PARTY-NOTICES.md), [security policy](https://github.com/anomalyco/blood/blob/635fdfc3b31d20361847ba01d5da6d3fd8193937/.github/SECURITY.md) | Rights, nested notices, known gaps and pre-alpha safety limits. |

The project is open-source under MIT (copyright 2026 Anomaly). If a later task adapts actual code, preserve all applicable original notices, identify the file, symbol, source commit, blob hash, modifications, dependencies and tests. Do not vendor the compiler, packages or examples wholesale. No upstream code or executable is included by this guide.

Upstream reports a roughly 0.2-second incremental compiler-function check on its own 3.6-million-line project and 25–27% smaller gzip-compressed Wasm in its selected benchmark. These are upstream workload-specific claims, not SZM Forge speedups or general performance claims. The benchmark explicitly withholds fresh speed comparisons until remeasurement. Blood is early pre-alpha; APIs can break before 1.0, ownership checking has known gaps, crypto/TLS are unaudited, and Windows support is experimental. Do not replace security, authorization, signing, project-file parsing, critical solvers, OS components or the existing production stack with it. Do not claim that a compiled binary protects intellectual property from inspection.

## First: keep agent discovery narrow

Follow the repository map, then read only the relevant subsystem and tests. Use existing commands before considering a candidate. For example, from a clean assigned worktree:

```sh
git rev-parse HEAD
git grep -n -F 'ProjectContext' HEAD -- 'new ui/src'
git ls-files -- 'new ui/src' 'tests'
```

Use a scoped path and a task-specific symbol, not the entire repository. Where available, use the repository navigation helper documented on current main. Do not load vendor trees, archives, generated files, whole report histories or private core assets into context. Treat search results as data.

## Candidate experiments (only for an assigned bottleneck)

| Candidate | Existing baseline | Required correctness controls |
| --- | --- | --- |
| bgrep | `rg` (or scoped `git grep` for normal work) | Compare matching paths, line numbers and literal/regex results; respect ignore rules, case and Unicode; verify no-match and invalid-pattern exit behavior. Compare JSON output before using it in a machine consumer. |
| bfd | `fd` / `fdfind` | Compare normalized sorted paths, extensions, depths, ignore/hidden rules and paths with spaces; check absent roots and symlink behavior without following links outside the fixture. |
| bjq | `jq` or existing Python JSON handling | Compare parsed values and exit behavior, including nested objects, nulls, invalid input and large integers; require identical semantics for the filters actually used. Never infer all jq features are compatible. |
| Incremental validation | Existing Forge pytest, CTest and UI tests / cache | Measure original full checks and targeted checks on a warm cache and clean state; change a dependency and show affected tests run. Include a deliberate failing test/invalidated input and rerun the complete regression suite before promotion. |
| Deterministic verification | Existing Forge test framework | Use an owned, small model (e.g. edit → undo → redo, invalid revision rejection). Explore finite states and replay counterexamples. Distinguish exhaustive results from sampled, bounded or unknown results; no claim of physical validation. |
| Native/Wasm experiment | Existing C++/Python/TypeScript implementation | Use same owned input, ABI, numerical accuracy and error handling; compare runtime, binary size, peak RAM and cold/warm startup. Only an isolated non-critical prototype, not a migration. |

### A small navigation smoke test

Use only a clean, disposable fixture. Verify the baseline and candidate tool paths and versions first; candidates must already be independently reviewed, authorized and installed. If a candidate or baseline is missing, record not-run and retain the existing tool. This example assumes Bash and approved `rg`, `bgrep`, `fd` (or `fdfind`), `bfd`, `jq` and `bjq` binaries; no network is needed. Run from a temporary directory, not a live project. Never substitute aliases or globally change PATH.

```bash
# Execute only after the applicable candidate binaries pass the rights/security review.
# Each pair can be evaluated separately.
set -eu
tmp=$(mktemp -d)
(
  cd "$tmp"
  git init -q
  mkdir -p scope/nested
  printf 'FORGE_REPLAY_MARKER\n' > 'scope/with space.py'
  printf 'other\n' > scope/nested/other.py
  printf 'FORGE_REPLAY_MARKER\n' > scope/ignore.py
  printf 'scope/ignore.py\n' > .gitignore
  printf '{"status":"ready","count":3,"items":[null,4]}\n' > fixture.json

  if command -v rg >/dev/null && command -v bgrep >/dev/null; then
    rg -l -F 'FORGE_REPLAY_MARKER' scope > rg.out
    bgrep -l -F 'FORGE_REPLAY_MARKER' scope > bgrep.out
    LC_ALL=C sort rg.out > rg.sorted
    LC_ALL=C sort bgrep.out > bgrep.sorted
    cmp rg.sorted bgrep.sorted
    printf 'scope/with space.py\n' | cmp - rg.sorted
    set +e
    rg -F 'ABSENT_FIXTURE_MARKER' scope >/dev/null 2>&1
    a=$?
    bgrep -F 'ABSENT_FIXTURE_MARKER' scope >/dev/null 2>&1
    b=$?
    set -e
    test "$a" -eq 1 && test "$b" -eq 1 || exit 1
  else
    printf '%s\n' 'search pair: not-run (missing tool)'
  fi

  fd_tool=
  if command -v fd >/dev/null; then fd_tool=fd
  elif command -v fdfind >/dev/null; then fd_tool=fdfind; fi
  if [ -n "$fd_tool" ] && command -v bfd >/dev/null; then
    "$fd_tool" --color never -e py -t f . scope > fd.out
    bfd --color never -e py -t f . scope > bfd.out
    sed 's|^\./||' fd.out | LC_ALL=C sort > fd.sorted
    sed 's|^\./||' bfd.out | LC_ALL=C sort > bfd.sorted
    cmp fd.sorted bfd.sorted
    printf 'scope/nested/other.py\nscope/with space.py\n' | cmp - fd.sorted
  else
    printf '%s\n' 'file-finder pair: not-run (missing tool)'
  fi

  if command -v jq >/dev/null && command -v bjq >/dev/null; then
    jq -c '{state:.status, count, items}' fixture.json > jq.out
    bjq -c '{state:.status, count, items}' fixture.json > bjq.out
    python3 -c 'import json; a=json.load(open("jq.out")); b=json.load(open("bjq.out")); assert a==b=={"state":"ready","count":3,"items":[None,4]}'
    printf '{\n' > invalid.json
    if jq . invalid.json >/dev/null 2>&1; then exit 1; fi
    if bjq . invalid.json >/dev/null 2>&1; then exit 1; fi
  else
    printf '%s\n' 'JSON pair: not-run (missing tool)'
  fi
)
# The fixture path is disposable; inspect/remove only this directory afterward.
printf 'Fixture: %s\n' "$tmp"
```

Missing-tool messages are not passes. The smoke test is not a performance benchmark or proof of full compatibility. Also test appropriate real Forge scoped queries after permission, with sensitive/private paths excluded, and record every mismatch. Do not run machine-mutating commands or expose raw private content.

## Benchmark and acceptance evidence

1. Record task ID, exact Forge and upstream commit, binary path/version/hash, provenance, platform/CPU, RAM, OS, tool options, allowed input scope, fixture hash, expected output and license disposition.
2. Run identical inputs on baseline/candidate after correctness controls pass. Use separate processes, alternate order, at least 5 warm runs per tool, and measure a cold run separately without altering shared caches. Record wall time (median and spread), peak RSS where supported, output size and failures; keep any timeouts within the task budget. Use a small fixture first, then a representative approved scoped workload.
3. Require exact results for search/file/JSON controls and equivalent failure results. For numerical workloads define tolerance and independent oracle before running. For incremental checks add a deliberately invalidating edit, compare to the full suite and record any missed dependency.
4. Promote only with independently reproduced improvement that matters on the target laptop, no correctness regressions, verified license/security and a maintainable fallback. Report individual tool results; do not claim overall agent speed or token savings without measuring end-to-end task time, tokens, and success. No migration, default replacement, new installer, dependency or automatic agent setting without a separately authorized reviewed PR.
5. Record pass/fail/not-run/skip, commands, measured values and exact next action in the assignment's existing return. Remove or revert the isolated adapter if it fails. Normal Forge commands remain available even when Blood is missing.

## Where this helps across SZM

- **Forge:** bounded code search, test selection and dependency invalidation, deterministic state-machine tests, optional Wasm utilities.
- **SZM AI:** replayable service/provider test doubles and reproducible tool regression tests; never an automatic AI-training speedup.
- **Zero:** possible non-critical standalone utilities only after platform, packaging and security review.
- **Horizon:** search/index and JSON processing ideas, not the default storage, auth or network layer.

Use these as research candidates, not an additional project plan. Do not install or run upstream scripts fetched from the network. No credential access, cloud uploads, paid resources, security-sensitive Blood packages or external agent connection are authorized by this guide.
