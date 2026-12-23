# SZM Forge continuation · 23 December 2026

Continuation of [PR #152](https://github.com/Enigmaticzain/szm_forge/pull/152)
(`arena/84603e4b-szm-forge`, head `18238c075`, base
`d460619d3b59452c34334a6e7846a3cb313b80fb`). That work was merged
into this branch unchanged (merge commit `7876453b1`) and preserved
with attribution; everything below is additional repair on top.

## 1. Previous repository condition

- 168 branches, 65 open PRs (52 drafts) — re-verified by API on
  23 Dec 2026, matching the historical figures exactly.
- `main` had no branch protection; Set 11 active; PR #152 was a
  draft containing fixes F29–F34, none merged.
- No claim/lease system: duplicate PRs existed for 11.004,
  11.005, 11.006, 11.010 and 10B.001.

## 2. Problems discovered (beyond PR #152)

1. **Independent review bypass:** `finish.py::approval()` accepted
   any distinct GitHub APPROVED review on the exact head, and the
   post-merge path did the same. A return with C2 `not-run` — or
   worse, self-filled `pass` — could reach ELIGIBLE/DONE with no
   evidence covering the mandatory reviewer measurement.
2. **Asset rights:** invalid dependency hashes, missing dependency
   owners, and explicit `null` dependency collections left assets
   bundleable; SPDX/attribution/owner changes did not invalidate a
   cached approval.
3. **Dev server:** `StartDevServer` slept 5 s and reported success
   if the child had not exited — a live-but-wrong server counted.
4. **Concurrency:** 50 simultaneous dispatchers all returned the
   same 24 assignments (no ownership mechanism existed).
5. **Maintenance gaps:** no health dashboard, no reviewer routing,
   no duplicate/abandoned detection outside manual audits; 25–26
   broken Markdown links, 265 tracked binaries, vendored
   `codes/` (182,420 files) unscanned.

## 3. Repairs implemented

| Area | Change |
|---|---|
| Review enforcement | `returns.review_tags()` covers *every* reviewer row (pass or not-run); `validate_independent_record()` requires structured per-criterion evidence (assignment, head, distinct reviewer, procedure, expected, observed, verdict) whenever mandatory criteria exist; `finish.approval()` rejects generic approvals for such tasks both before and after merge; drafts return `REVIEW` (review may begin) but never integrate. Legacy flat records still work only when no mandatory criteria exist. |
| Asset rights | Mandatory root/dependency metadata (path, valid hash, owner, revision, evidence, kind, rights, valid SPDX) forces `unknown` for every action; explicit `null`/non-list dependency collections are unreadable and block; `approval_fingerprint()` now covers canonical full metadata (SPDX, custom terms, attribution, ownership, content, dependencies, order-insensitively) so any such change invalidates the cache; `read_packaging_manifest` rejects explicit nulls; SimReady `redistribute` now also requires a valid SPDX licence via the shared validator. |
| Dev server | Bounded polling (default 30 s, `SZM_UI_DEV_TIMEOUT_SECONDS`) against HTTP 200 **plus** `<title>SZM Forge</title>` + `<div id="root">`; pre-start busy-port refusal; early-exit detection; missing Vite binary fails before fork; timeout kills only the owned PID. Process-specific shutdown preserved. |
| Ownership | New `scripts/claims.py`: session+token identity (not GitHub login), atomic claims, heartbeat, TTL expiry, stale-owner rejection, transfer, overlapping-file detection, reconcile (releases published, flags orphans). File store (flock, re-entrant) and Git store (`refs/claims/*`, non-force push create, `--force-with-lease` updates). `dispatch.next_work(..., claims=)` no longer re-issues claimed work. Production git backend needs owner approval of the ref namespace. |
| Maintenance | `scripts/health_dashboard.py`: returns, duplicate PRs, broken links, secret patterns (placeholder defaults excluded), binaries, dependency pin conflicts, claims summary, deterministic `suggest_reviewer()`. |
| Transferability | `docs/engineering/TRANSFERABLE_ASSIGNMENTS.md`: lifecycle, CLOUD/LAPTOP only, 16 required assignment fields, claim/review/recovery procedures. |
| Laptop | `docs/reports/ops-readiness-2027-continuation/LAPTOP_PROMPT.md` (self-contained; supersedes the #152 version). |

## 4. Recovered work

- All 15 PR #152 commits, merged verbatim (`7876453b1`).
- Duplicate pairs classified, not merged/closed/deleted: canonical
  (newer) #149/#147/#146/#148/#142 kept; older blocked checkpoints
  #121/#122/#123/#126/#141 retained as evidence. No branch, PR or
  return was deleted or merged in this session — that needs the
  maintainer's authorization (see §12).

## 5. Tests performed and actual results

```
python3 -m pytest scripts/test_returns.py scripts/test_finish.py \
  scripts/test_dispatch.py scripts/test_set_cycle.py \
  scripts/test_claims.py scripts/test_health_dashboard.py \
  tests/test_asset_permissions.py tests/test_simready_manifest.py \
  tests/test_dev_server_readiness.py -q
136 passed
```

New regressions cover: generic-approval rejection (pre- and
post-merge), self-filled C2, structured-record validation, draft
review; invalid/missing dependency metadata, null collections,
nested dependencies, SPDX/attribution invalidation; dev-server
slow/wrong/early-exit/busy/missing/decoy fixtures (real compiled
`ReactUIManager.cpp`); 50-worker claim races (file + git bare);
health-dashboard link/secret/binary/dependency detection.

## 6. Concurrency verification

`docs/reports/ops-readiness-2027-continuation/bench_concurrency.py`:

- File store, 50 workers, one assignment: **1 winner, 49 conflicts, 0.018 s**
- Git store (local bare remote), 50 workers: **1 winner, 49 conflicts, 0.861 s**
- Two agents sharing one GitHub login are distinguished by
  `session_id`; stale-owner heartbeat/transfer is rejected.

## 7. Scalability benchmark results

- Index of 10,479 synthetic assignments: lookup pass 0.0003 s.
- PR #152's dispatch benchmark (preserved): 10,400 assignments,
  140.8 s → 12.5 s for published-return checks.
- Live GitHub rate limits and `check_jobs` cost are **not**
  measured (stubbed in the previous benchmark, unchanged here).

## 8. PR and branch reconciliation status

Live recheck 23 Dec 2026: 168 branches, 65 open PRs, 52 drafts.
Named PRs revalidated against live checks and returns:

| PR | Assignment | Verified status |
|---|---|---|
| #135 | 11.014 | **Needs repair** — ready return contains a `skip` row (fails `coverage`). CI itself is green except the expected `Publish verified tag release` skip. |
| #140 | 11.020 | **Needs repair** — return has no `[C1]`/`[C2]`/criteria rows at all. |
| #148 | 11.010 | **Needs repair + independent replay** — `tooling` fails on its head (pre-F29); C2 row is self-filled `pass`. |
| #146 | 11.006 | **Blocked** — `verify-stack` fails; C2 `not-run`; status `blocked`. |
| #150 | 11.002 | **In progress** — status `working`; C2 `not-run`. |
| #152 | ops-readiness-2027 | Draft, merged here for continuation; awaits maintainer review. |

Duplicate pairs: see §4. Nothing was merged, closed or deleted.

## 9. Exact implementation and tested SHAs

- Base: `d460619d3b59452c34334a6e7846a3cb313b80fb` (main)
- PR #152 head incorporated: `18238c07532b87296e519ebcf402972b77d9ade1`
- Continuation merge commit: `7876453b1d0105de0d32319cdbf918ea867e0049`
- Tested head: see the PR opened from this branch (commit hash in
  its description / `git log -1` on `arena/1a5f736f-szm-forge`).

## 10. Actual main integration status

**Not integrated.** No merge to `main` was performed. This
continuation is a draft PR for maintainer review; PR #152 remains
open and unmerged. `finish.py` would route `ops-` work to a
maintainer in any case.

## 11. Remaining external blockers

- Independent (human/other-agent) review of PR #152 and this
  continuation — cannot be self-approved.
- Set 11 test package expires **17 January 2027, 20:43 UTC**
  (laptop prompt, step 2).
- `main` still has no branch protection (owner action).

## 12. Remaining owner-only decisions

1. Merge #152, this continuation, or drop specific commits.
2. Protect `main`; require the existing checks.
3. Approve the #152 cleanup proposal (42 archive tags, 33 PR
   closures) — none executed here.
4. Decide #22, #118, #151 (rights / conflicts).
5. Allow pushes to `refs/claims/*` for production claim storage.
6. Keep the full build on every `arena/**` push? Move `codes/`
   and root clutter (22 MB pitch deck) out of Git?

## 13. Laptop prompt

[docs/reports/ops-readiness-2027-continuation/LAPTOP_PROMPT.md](LAPTOP_PROMPT.md)

## 14. Cloud readiness verdict

**IMPLEMENTED, AWAITING REVIEW.** All cloud-compatible repairs in
§3 are implemented and tested (136 tests). They are not on `main`
until a maintainer merges after independent review.

## 15. Overall 2027 readiness verdict

**IN PROGRESS — not ready to scale yet.** The enforcement,
rights, readiness and ownership mechanisms now exist and are
tested at 50-worker concurrency, but: #152 is unmerged, `main`
is unprotected, 10B/11B integration still runs strictly serially,
and live GitHub API behaviour at 200 assignments/week is
unmeasured. Do not dispatch 20–50 agents until review and
owner decisions above are done.

## Requirement classifications

| Requirement | Status | Evidence |
|---|---|---|
| Preserve PR #152 work | VERIFIED | Merge `7876453b1`, 15 commits unchanged |
| Review enforcement (§3) | IMPLEMENTED, AWAITING REVIEW | `returns.validate_independent_record`, `finish.approval`; tests in `scripts/test_finish.py` |
| Asset rights (§4) | IMPLEMENTED, AWAITING REVIEW | `permissions.py`, SimReady gate; `tests/test_asset_permissions.py` 49 passed |
| Dev-server readiness (§5) | IMPLEMENTED, AWAITING REVIEW | `ReactUIManager.cpp`; 6 headless fixtures passed |
| Concurrent ownership (§6) | IMPLEMENTED, AWAITING REVIEW | `scripts/claims.py`; 50-worker races 1/49 both backends |
| GitHub reconciliation (§7) | IN PROGRESS | Live counts re-verified; no merges/closes (owner authorization required) |
| Permanent maintenance (§8) | IMPLEMENTED, AWAITING REVIEW | `health_dashboard.py` + tests; reviewer routing |
| 2027 scale (§9) | IN PROGRESS | Concurrency + index benches done; live API/serial-batch limits unmeasured |
| Transferable assignments (§10) | IMPLEMENTED, AWAITING REVIEW | `docs/engineering/TRANSFERABLE_ASSIGNMENTS.md` |
| Completion policy (§11) | IMPLEMENTED, AWAITING REVIEW | Enforced in `finish.py`/`returns.py` (see §3) |
| Laptop-only work (§12) | LAPTOP REQUIRED | `LAPTOP_PROMPT.md` in this folder |
| Production `refs/claims/*` | OWNER AUTHORIZATION REQUIRED | Owner must allow the ref namespace |
| Physical desktop verification | LAPTOP REQUIRED | Laptop prompt step 4–6 |
