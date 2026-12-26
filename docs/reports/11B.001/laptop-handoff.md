# Laptop handoff · finish 11B.001 where this sandbox stops

[Return](return.json) · [Progress](progress.md) · [Batch 12 readiness](batch-12-preparation.md) · PR [#181](https://github.com/Enigmaticzain/szm_forge/pull/181)

Everything below is copy-paste. The fenced block is a complete prompt for an AI agent (Claude Code, Cursor, Codex, or a person) working on a normal Linux laptop that has a desktop session, a browser, and unrestricted downloads. It closes the six rows this sandbox could not run, then hands the PR to an independent reviewer.

The reason it cannot be done here: this sandbox's egress list is `github.com`, `api.github.com`, `npm`, `pypi` only. So the built package artifact (served from Azure blob storage), the Playwright/Chromium download host and NVIDIA Hub are all unreachable — the code is fine, the network is not.

````text
You are continuing SZM Forge assignment 11B.001 (execution batch 11 integration) on a Linux laptop.
Read AGENTS.md and docs/reports/README.md first, then docs/reports/11B.001/README.md and progress.md.

REPOSITORY / IDENTITY
  repo:    Enigmaticzain/szm_forge
  branch:  arena/df4fd913-szm-forge  (PR #181, currently draft, title starts "[11B.001]")
  record:  docs/reports/11B.001/return.json  (status "working", tested 074d4221d86760e81a090548dc579f2dd58d30d5)
  state:   the combined batch-11 product is built, merged and measured; 44 of 50 check rows pass on this revision.
           6 rows are "skip" and only your machine can run them. Do not weaken any passing row.

WHAT IS ALREADY PROVEN (do not redo)
  The product commit 074d4221d passed on 2 cores: exact CAD contract 43 passed, mesh-only contract 39 passed/4 skipped,
  registry+permissions 41, scene/document 138, section/contact/starter 89, bench+recovery 34, all 13 worker replay
  harnesses (11.004 26/26, 11.005, 11.007 49/49, 11.009, 11.010, 11.011 21/21, 11.012, 11.015, 11.016 44/44, 11.017,
  11.019 38/38, 11.021 6/6, 11.022 40/40), Workshop 484 passed + tsc + vite build, and 4 negative controls rejected.
  `bash docs/reports/11B.001/replay.sh` reproduces all 37 steps in about 6 minutes and writes evidence/ logs.

SETUP (one time)
  git clone https://github.com/Enigmaticzain/szm_forge.git szm_forge && cd szm_forge
  git fetch --no-tags origin && git switch arena/df4fd913-szm-forge
  bash scripts/bootstrap_agent_env.sh            # .venv-cad (exact OCCT), .venv, .glstub, npm ci in "new ui"
  .venv/bin/pip install 'mujoco>=3,<4'
  bash docs/reports/11B.001/replay.sh            # expect steps_passed=37 steps_failed=0 before you change anything
  # if that does not match, stop and report the first failing step; do not proceed on a different baseline.

TASK A — the frozen Linux package (rows 11.003, 11.022, 11.023, 11.024, 10.002, 10.010, 10.023)
  1. Download the artifact from the Full Build run that already succeeded for this PR head:
       RUN=51720677573
       mkdir -p /tmp/pkg && gh run download $RUN -n szm-forge-linux-x86_64 -D /tmp/pkg
       ls -l /tmp/pkg      # expect szm-forge-linux-x86_64.tar.gz, its .sha256 sidecar, and any AppImage
  2. Pin the identity. TESTED_SHA must be the build's own source commit:
       TESTED_SHA=$(gh api repos/Enigmaticzain/szm_forge/actions/runs/$RUN --jq .head_sha)   # expected 17595262db7adf8ae2a820a47cc30a24401f3873
       cd /tmp/pkg && sha256sum -c ./*.sha256 && sha256sum ./*.tar.gz | tee /tmp/pkg/archive-digest.txt
  3. Isolated install, run, save, reopen, export, rollback, damaged-download refusal:
       ARCHIVE=/tmp/pkg/szm-forge-linux-x86_64.tar.gz
       bash scripts/smoke_downloaded_release.sh "$ARCHIVE" "$TESTED_SHA"
     The script installs into a private prefix with a private HOME/profile, verifies BUILD-IDENTITY contains
     source_git_sha=$TESTED_SHA, corrupts the transferred bytes to prove the last good release survives, and proves a
     second identical install switches nothing. Record its full output.
  4. UI/binary identity, with the expected digest taken from the trusted build notice — never from the package:
       gh api repos/Enigmaticzain/szm_forge/commits/$TESTED_SHA/check-runs -H "Accept: application/vnd.github+json" \
         --jq '.check_runs[].output.annotations_url' | while read u; do [ -n "$u" ] && gh api "${u#https://api.github.com/}" --jq '.[].message'; done | tee /tmp/pkg/trusted-notice.txt
       DECLARED_UI_DIGEST=$(grep -oE 'ui_sha256_tree_v1=[0-9a-f]{64}' /tmp/pkg/trusted-notice.txt | head -1 | cut -d= -f2)
       test -n "$DECLARED_UI_DIGEST" || echo "record the missing notice as a finding instead of guessing"
       python3 -B scripts/verify_workshop_identity.py --candidate-sha "$TESTED_SHA" --build-id "$TESTED_SHA" \
         --declared-ui-digest "$DECLARED_UI_DIGEST" --package "$ARCHIVE" --extract-dir "$(mktemp -d)" --json \
         | tee /tmp/pkg/identity.json
     If the declared digest does not reproduce, that is already logged defect D4 in docs/reports/11B.001/progress.md
     (build_time is not pinned). Reproduce it, attach the two digests, and do not mark the row green on a mismatch
     unless the same-run notice matches the same-run bytes.
  5. Launch the installed executable offline, outside the source tree, with a fresh profile: compare About/build ID to
     the manifest, open the example, edit, save, exit, reopen, export, then roll back to the previous install and
     confirm it still runs. Capture the log paths.
  6. Cold and warm startup, idle and project-open RSS, frame p50/p95, cancellation latency, repeated runs with median
     and worst, on this machine's recorded OS/CPU/RAM/GPU: this is the 11.023/11.024 evidence. A 1 ms cold budget must
     fail the gate (`python3 -B -m pytest scripts/test_bench_profile.py -q` already proves that control).

TASK B — browser and WebViewer flows (rows 11.008, 10.003, 10.004, 10.007, and the DOM half of 11.020)
  1. npx playwright install chromium      # (or `npx playwright install --with-deps chromium`)
  2. 11.008 live inspector + service-off freshness:
       bash docs/reports/11.008/replay/run-replay.sh
     Required observations: only recomputed values become current, a killed service never shows stale values as
     current, a late stale response is visibly discarded, and navigation/reopen still work. Save the screenshots and
     JSON under docs/reports/11B.001/evidence/laptop/11.008/.
  3. 10.003 editable example at the unit boundary: run the two Playwright cases from docs/reports/11.005/replay-11.005.spec.ts
     and the workspace e2e specs (`cd "new ui" && npx playwright test tests/e2e/cad-units-usd.spec.ts`). Confirm 100 mm
     and 10 mm widths, 200 mm separation, and stored +0.150 m after typing +150 mm; cancel and corrupt import leave the
     project unchanged.
  4. 10.004 assistant citation: both 0.01 m and 10 mm at 7800 kg/m3 must produce 7.8 g, an edited 20 mm side 15.6 g,
     unknown units rejected, fabricated box mass rejected for a custom mesh, and a superseded request must disappear.
  5. 10.007 tree selection: select only the second rotated occurrence, compare id/material/mass/world extents against
     the live response, then kill, move and restart the service and deliver a deliberately stale response.
  6. 11.020 DOM proof: (cd "new ui" && node docs/reports/11.020/browser-evidence.mjs) — steel shader on the aluminium
     10 mm cube must stay 2.7 g; removing the engineering material must show mass unknown.
  Put every screenshot and JSON under docs/reports/11B.001/evidence/laptop/<ID>/ and reference those paths in the return.

TASK C — record it honestly
  1. Only flip a row from "skip" to "pass" when you have the measured output in this session. Paste the actual numbers
     (mm, g, kg/m3, seconds, digests) and the evidence path into that row's "observed".
  2. If a case fails: keep the row "fail", add it to "defects" with expected vs observed, the fixture, severity, owner
     and the retest command. Do not delete or reword another worker's evidence.
  3. Re-run the offline baseline after any product change: bash docs/reports/11B.001/replay.sh (37/37) and
     python3 -B -m unittest scripts.test_plan scripts.test_set_cycle scripts.test_agent_handoff scripts.test_repo_guard scripts.test_forge_dev.
  4. When no "skip", "fail" or "not-run" row remains:
       python3 -B scripts/returns.py check 11B.001
       python3 -B scripts/returns.py stamp 11B.001     # records tested = current commit
       git add docs/reports/11B.001 && git commit -m "Record the 11B.001 laptop replay of the frozen package and browser flows"
       git push                                         # report-only commit after the tested one
     Then flip "status" from "working" to "ready", re-run `returns.py check 11B.001`, commit only the return, push.
  5. Mark PR #181 ready for review: gh pr ready 181
  6. Request independent review — you must NOT approve your own work:
       python3 -B scripts/finish.py 181                 # must not say REPAIR for reasons you can fix
     A different reviewer replays it; the delegated integrator then runs
       python3 -B scripts/finish.py 181 --integrate <reviewed head> --watch
     For a shared GitHub login, the reviewer's JSON record goes to the integrator through a trusted channel and is
     passed with --replay; never generate your own approval and never merge this PR yourself.

RULES
  Never mark a check pass without a measurement from your own run. Never edit or re-stamp another worker's report
  (11.001 and 11.023 were already repaired in this PR; leave them). Never upload private projects, secrets or caches.
  Do not delete branches, close worker PRs or push to main. If a dependency is unavailable, leave the row unrun with
  the exact blocker and the named next owner — a visible gap is acceptable, an invented pass is not.
  When you finish, batch 12 becomes dispatchable: python3 -B scripts/plan.py --next --live on clean main issues
  12.001-12.005; see docs/reports/11B.001/batch-12-preparation.md for what each of them inherits.
````
