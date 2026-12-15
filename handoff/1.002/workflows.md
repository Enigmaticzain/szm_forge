# 1.002 · Workflow comparison and reproduction

## Revisions and comparison

Inputs were #48 `86967f4b900bfefca1635a841a4810d6dd13e23f`, #50 `e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d`, and control main `3d753bb174c902f7de9cc3dc02c317d8dab2e944`. Both PR heads matched their pins when checked. Commands below are local; **do not dispatch or create a tag**. `git fetch origin main refs/pull/48/head refs/pull/50/head`, both `gh pr view N --json headRefOid,state`, and `python3 -B scripts/plan.py --prompt 1.002` exited 0. Git version 2.39.5 and Node 22.22.3 were used. We installed only the standalone `cmake==3.31.6` wheel (27.8 MB) in `/tmp` for identity generation and `@actions/expressions@0.3.62` for expression evaluation; no C++ toolchain or large build was installed. No CI run was started.

To inspect in a fresh clone (pick unused worktree paths):

```sh
git worktree add --detach /tmp/szm-1002-product 86967f4b900bfefca1635a841a4810d6dd13e23f
git worktree add --detach /tmp/szm-1002-combined e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d
git diff 86967f4b900bfefca1635a841a4810d6dd13e23f e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d -- .github/workflows/full-build-release.yml
```

Both worktree commands and diff exited 0. Compared as raw heads, the workflow diff is 71 additions and 117 deletions: #50 changes the security gate and action pins but lacks #48's pinned gitlink checks, isolated exact/mesh CAD verification, build-tree UI/dashboard, build identity, package smoke and downloaded-package replay. `git cat-file -e 'e9a6a575ef1d11b1c674527ba3d6591b2ad0df1d:new ui/build-identity.ts'` and the same check for `cmake/szm_build_info.cmake` each exited 128, missing. These are #50-only observations, not conclusions about an eventual combined result.

Actual two-input merge reproduced in the detached #50 worktree. The first ref input was the #50 SHA, the second input was the live #48 head branch (whose SHA was checked before and after):

```sh
cd /tmp/szm-1002-combined
MERGE_REF=fix/sketch-profile-closure-2026-12-13
if [[ "$MERGE_REF" == refs/* ]] || ! git check-ref-format "refs/heads/$MERGE_REF"; then exit 1; fi
git fetch --no-tags origin "refs/heads/$MERGE_REF:refs/remotes/origin/forge-build-input"
git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' merge --no-edit refs/remotes/origin/forge-build-input
git diff --name-only --diff-filter=U
```

Fetch exited 0; merge exited 1, conflicts `README.md` and `agent_plans/README.md`. The last command exited 0. No conflict resolution or commit was made. The auto-merged workflow's index blob was `46c3210c52bb25ddb2092f3f10951027cdf472f9`; `git diff --cached 86967f4b900bfefca1635a841a4810d6dd13e23f -- .github/workflows/full-build-release.yml` exited 0 and showed 33 additions/13 deletions. It has #50's string-valued depth, branch-only merge, permissions and publication job, and #48's product build/package checks. A workflow blob in a conflicted index is not a combined commit or proof that the full workflow will work.

## Checkout expression: measured with GitHub's expression implementation

#48 line 50 has `inputs.merge_ref != '' && 0 || 1`; numeric zero is falsy. #50 and the auto-merged blob use `'0'` and `'1'`, where the nonempty string `0` is truthy. In a temporary directory with internet access to the npm registry:

```sh
mkdir -p /tmp/szm-1002-expr && cd /tmp/szm-1002-expr
npm install --no-audit --no-fund --ignore-scripts @actions/expressions@0.3.62
cat > check.mjs <<'EOF'
import {Lexer,Parser,Evaluator,data} from '@actions/expressions';
for (const expr of ["inputs.merge_ref != '' && 0 || 1", "inputs.merge_ref != '' && '0' || '1'"]) {
  for (const m of ['', 'fixture-secondary']) {
    const lr = new Lexer(expr).lex();
    const ast = new Parser(lr.tokens, ['inputs'], []).parse();
    const ctx = new data.Dictionary({key:'inputs', value:new data.Dictionary({key:'merge_ref', value:new data.StringData(m)})});
    const r = new Evaluator(ast, ctx).evaluate();
    console.log(`${expr} | merge_ref=${JSON.stringify(m)} => ${r.coerceString()} (type=${r.constructor.name})`);
  }
}
EOF
node check.mjs
```

Install and `node` exited 0. Outputs in order: numeric `1`, numeric `1`, string `1`, string `0`. Expected empty = 1 commit, nonempty = 0 (unlimited). This is an independently executed expression library, not a hosted runner/action checkout. A minimal proposal for #48, **not applied**, is:

```diff
--- a/.github/workflows/full-build-release.yml
+++ b/.github/workflows/full-build-release.yml
@@ -47,7 +47,7 @@
         with:
           ref: ${{ inputs.ref || github.ref }}
-          fetch-depth: ${{ inputs.merge_ref != '' && 0 || 1 }}
+          fetch-depth: ${{ inputs.merge_ref != '' && '0' || '1' }}
           submodules: false
```

#50 also restricts the merge step to manual dispatch, validates a short branch name with `git check-ref-format`, passes it through an environment variable instead of shell interpolation, and fetches an explicit `refs/heads/...` refspec. Tests using `fixture-secondary`, `refs/heads/main`, `foo;touch injected`, `main~1` yielded accepted/exit 0, rejected/exit 1, rejected/exit 1, rejected/exit 1. This validates the guard locally, not arbitrary runner contexts or repository authorization. The branch remains mutable; the workflow does not pin the second input to an immutable SHA. A clean real merge commit is newly created with Git's merge behavior when histories diverge, so capture both parents and resulting SHA; reruns need not reproduce the same commit SHA.

## Small divergent-history control

The following is the exact fixture script used. It creates an independent local Git repository with two branches and distinct nonconflicting files, using the **actual #48 UI and native identity generator files**. It does not create or change a branch in the product repository. The shallow merge models #48's bad depth; the full merge models the #50 Git fetch/merge step. It does not simulate Actions checkout internally or build the app. Save to `/tmp/szm-1002-fixture.sh` and run `bash /tmp/szm-1002-fixture.sh` from any directory; output SHAs will vary.

```bash
#!/usr/bin/env bash
set -eu
root=$(mktemp -d /tmp/szm-1002-fixture.XXXXXX)
repo=/home/user/szm_forge
mkdir "$root/seed"; cd "$root/seed"
git init -q --initial-branch=fixture-main
git config user.name Fixture; git config user.email fixture@example.invalid
mkdir -p 'new ui' cmake
 git -C "$repo" show '86967f4b900bfefca1635a841a4810d6dd13e23f:new ui/build-identity.ts' > 'new ui/build-identity.ts'
git -C "$repo" show '86967f4b900bfefca1635a841a4810d6dd13e23f:cmake/szm_build_info.cmake' > cmake/szm_build_info.cmake
printf base > shared.txt
git add .; git commit -qm base; base=$(git rev-parse HEAD)
printf primary > primary.txt; git add primary.txt; git commit -qm primary; primary=$(git rev-parse HEAD)
git update-ref refs/heads/primary "$primary"
git checkout -q --detach "$base"
printf secondary > secondary.txt; git add secondary.txt; git commit -qm secondary; secondary=$(git rev-parse HEAD)
git update-ref refs/heads/secondary "$secondary"
git clone -q --bare "$root/seed" "$root/remote.git"
printf 'fixture primary=%s secondary=%s base=%s\n' "$primary" "$secondary" "$base"
git clone -q --depth 1 --branch primary "file://$root/remote.git" "$root/plain"
cd "$root/plain"; git checkout -q --detach
printf 'plain depth=1 shallow=%s head=%s\n' "$(git rev-parse --is-shallow-repository)" "$(git rev-parse HEAD)"
node --experimental-strip-types --input-type=module -e 'import {computeBuildIdentity} from "./new ui/build-identity.ts"; let x=computeBuildIdentity(process.cwd()+"/new ui"); console.log(`plain ui_sha=${x.gitSha} dirty=${x.dirty} ui_tree=${x.sourceTree}`)'
# A shallow primary plus a later full secondary fetch exposes a disconnected history.
git fetch -q --no-tags origin refs/heads/secondary:refs/remotes/origin/forge-build-input
set +e
git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' merge --no-edit refs/remotes/origin/forge-build-input
rc=$?
set -e
printf 'shallow_two_input_merge_exit=%s\n' "$rc"
git clone -q --no-single-branch "file://$root/remote.git" "$root/full"
cd "$root/full"; git checkout -q --detach "$primary"
printf 'two-input depth=0 shallow=%s\n' "$(git rev-parse --is-shallow-repository)"
MERGE_REF=secondary
if [[ "$MERGE_REF" == refs/* ]] || ! git check-ref-format "refs/heads/$MERGE_REF"; then exit 1; fi
git fetch -q --no-tags origin "refs/heads/$MERGE_REF:refs/remotes/origin/forge-build-input"
git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' merge --no-edit refs/remotes/origin/forge-build-input
printf 'full_two_input_merge_exit=0 head=%s parents=%s\n' "$(git rev-parse HEAD)" "$(git show -s --format=%P HEAD)"
node --experimental-strip-types --input-type=module -e 'import {computeBuildIdentity} from "./new ui/build-identity.ts"; let x=computeBuildIdentity(process.cwd()+"/new ui"); console.log(`two-input ui_sha=${x.gitSha} dirty=${x.dirty} ui_tree=${x.sourceTree}`)'
printf 'fixture_dir=%s\n' "$root"
```

Script exited 0 after intentionally capturing the shallow merge failure. Recorded fixture: base `f689f04817546a23c00cb0751844ed384b1305fd`, primary `552cb5e4a19fdb86ecd52bead2cd48e9e09c0bf3`, secondary `a7d9e71c10b3ed87c7a0fc120322b73dbdd03ee7`. Plain checkout reported `shallow=true` and UI SHA = primary, dirty `false`; depth-1 merge exited **128** (`fatal: refusing to merge unrelated histories`). Full checkout reported `shallow=false`; merge exited **0**, merge SHA `6e2e5f075ba46bca588ed57b10b6ec5636c0f457`, parents primary then secondary; UI SHA = merge SHA, dirty `false`. Both UI trees were `220f9cfa4165cbaaa4335106c6ba5f41c6a96267`. This fixture establishes one concrete shallow-history failure, not that every #48 merge fails.

## Build identity and rejection control

#48's `new ui/build-identity.ts` reads `git rev-parse HEAD`, tracks UI/knowledge dirty status and writes a UI index SHA-256 into `build-info.json` during a Vite build. `cmake/szm_build_info.cmake` reads `HEAD` and tracked native source/build-script status to generate a header. `scripts/package_bundle.sh` requires clean Git status, matching UI SHA and index hash, then invokes the staged binary `--verify-bundle` with the source SHA. `scripts/smoke_downloaded_release.sh` compares installed identity to the provided SHA. These are separate layers: invoking the generators does not prove the frontend build, binary, package or installed app.

Actual clean #48 product identity (exit 0):

```sh
cd /tmp/szm-1002-product
node --experimental-strip-types --input-type=module -e 'import {computeBuildIdentity} from "./new ui/build-identity.ts"; console.log(JSON.stringify(computeBuildIdentity(process.cwd()+"/new ui")))'
python3 -m pip install --disable-pip-version-check --no-cache-dir --target /tmp/szm-1002-cmake cmake==3.31.6
/tmp/szm-1002-cmake/cmake/data/bin/cmake -DSZM_SOURCE_DIR="$PWD" -DSZM_OUTPUT=/tmp/szm-1002-product-native.h -P cmake/szm_build_info.cmake
cat /tmp/szm-1002-product-native.h
```

UI printed `gitSha=86967f4b900bfefca1635a841a4810d6dd13e23f`, `dirty=false`, source tree `c9ae142d53ecd3af3087ccc2e20d97eb88b9db33`; native header `SZM_NATIVE_GIT_SHA` was the same SHA, `SZM_NATIVE_DIRTY 0`. Repeat the same CMake command inside the full fixture directory printed by the fixture script, changing the output path to `/tmp/szm-1002-fixture-native.h`: exit 0; native SHA = fixture merge SHA and dirty 0. The fixture's UI generator produced the same SHA as its native generator. Neither generator had build identity override variables set. These are generator-level checks; actual merged #50 + #48 identity is unavailable because the merge failed.

Negative packager check in the clean #48 worktree, with a fake executable and valid index hash but intentionally wrong UI Git SHA (does not reach actual packaging or networking):

```sh
cd /tmp/szm-1002-product
d=$(mktemp -d /tmp/szm-1002-package.XXXX)
mkdir -p "$d/build/ui" "$d/build/webui" "$d/out"
printf '#!/bin/sh\nexit 0\n' > "$d/build/SZM_Forge"
chmod +x "$d/build/SZM_Forge"
printf '<html>fixture</html>\n' > "$d/build/ui/index.html"
printf '<html>dashboard</html>\n' > "$d/build/webui/index.html"
python3 - "$d/build/ui" <<'PY'
import hashlib, json, pathlib, sys
p = pathlib.Path(sys.argv[1])
(p/'build-info.json').write_text(json.dumps({'git_sha':'0'*40, 'dirty':False, 'index_html_sha256':hashlib.sha256((p/'index.html').read_bytes()).hexdigest()}))
PY
bash scripts/package_bundle.sh --build-dir "$d/build" --output-dir "$d/out"
```

Expected rejection, measured exit 1 with `Desktop UI commit '0000000000000000000000000000000000000000' != source '86967f4b900bfefca1635a841a4810d6dd13e23f'`. Passing full-history/clean identity controls above are not a successful package.

## Publication trace, static only

- Both workflows trigger on `workflow_dispatch`, branch pushes (`main`, `arena/**`, `integration/**`), and `v*` tag pushes. The input `ref` chooses source checkout, while the publication guard tests `github.ref` (the event ref), not `inputs.ref`.
- #48 has workflow-wide `contents: write`; its release **step** checks only `startsWith(github.ref, 'refs/tags/v')`. On a branch push or branch dispatch it is false; on a `v` tag push it is true if prior steps reach it. A manually dispatched run whose event ref is a `v` tag also satisfies that expression: the workflow does not explicitly require a push. No actual dispatch was attempted.
- #50 and the auto-merged workflow start with `contents: read`; a separate job uses `github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')`, `needs: build-full-app`, `environment: release`, and job-scoped `contents: write`. Branch push: false. Manual dispatch on a branch or tag: false. `v` tag push: true, subject to build success, environment rules and available authorization. It downloads the named build artifact then invokes the pinned release action on `dist/*`. No checks establish configured environment reviewers, that the environment exists with protections, effective token policy, or what the third-party action does at runtime. Artifact upload is not itself a GitHub release.
- #48's downloaded-artifact replay is conditional on tests and is present in the partial auto-merge; #50 alone does not have it. Neither a green synthetic control nor a release job name proves that artifacts were independently verified or signed. `BUILD-IDENTITY.txt` and checksums alone are not signatures.

The review is not a release acceptance; see `report.md` for gaps and next-owner actions.
