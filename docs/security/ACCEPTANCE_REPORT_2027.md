# Security workstream — final acceptance report

| Item | Value |
| --- | --- |
| Repository | `Enigmaticzain/szm_forge` (public) |
| Audited base revision | `87d74bdfa2f33cd3582ba32a1b3a93b7569efb97` (`main`) |
| Work branch | `arena/a51a5a04-szm-forge` |
| Pull request | #227 |
| Tested SHA (final code state; gate, 93 tests and workflow parse verified locally; CI green on the equivalent security code at `f56f412d`) | `051d57358` (includes a merge of `origin/main` @ `5cc2c222d`) |
| Report commit | the commit that adds this file (documentation only; no code change) |
| CI status at hand-over | `f56f412d`: `Repository security policy` ✅, `Security regression tests` ✅, `Dependency diff (pull requests)` ✅, scheduled audit/CodeQL correctly skipped; `Security gate (release)` ✅ in the push run. Runs for the final merge commit were still queued on hosted runners. |
| Dates | inventory + implementation + verification on 2026-12-27 |
| Scope | SZM Forge, with read-only compatibility analysis of SZM_AI |

## 1. Verified security baseline

| Control | State | Evidence |
| --- | --- | --- |
| Repository gate | implemented, clean | `security_check.py scan` → 0 errors / 19 warnings / 59 info; 55 checks |
| Workflow security policy | implemented on all 15 workflows | all `uses:` SHA-pinned and registered; permissions declared; `persist-credentials: false` |
| Defensive regression tests | implemented | `python3 -m unittest discover -s tests/security` → **93 passed, 0 failed** (also green in CI) |
| Existing repository tests touched by this change | passing | `scripts.test_ci_coverage`, `scripts.test_health_dashboard`, `scripts.test_repository_governance_check` → 35 passed |
| Dependency provenance (npm) | verified | 7 active lockfiles, `lockfileVersion` 3, registry-only resolutions, install scripts limited to `esbuild`/`fsevents`/`puppeteer` |
| Dependency provenance (Python) | partially pinned | no index overrides, no URL/VCS deps; 26 unpinned entries remain (warning) |
| Native downloads | verified by hash | `nlohmann/json` v3.11.3, `cpp-httplib` v0.14.3 with `URL_HASH SHA256=…` |
| Local service boundary | hardened | loopback defaults, origin allowlists, wildcard only by explicit opt-in |
| Untrusted input handling | implemented for DXF import + shared inspectors | `cad_service/input_guard.py`, `szm_security.py` |
| Release integrity | staging implemented | manifest + inventory + detached signature; tamper rejection proven by test |
| Agent configuration | reviewed and enforced | hook/MCP allowlists, portable skill present |
| Supply-chain intel | current | sources verified 2026-12-27; indicators encoded and compared |

Branch hygiene: `origin/main` advanced during this workstream (mate-reference work,
PRs #217/#224). It was merged into this branch on top of the security changes; the
gate and the 93 tests were re-run after the merge and stay green, so no concurrent
workstream was reverted or overwritten.

## 2. Confirmed findings by severity

**High (all owner-only settings, none exploitable by a merged PR alone):**

1. Branch protection and rulesets were not verifiable/applied; `main` could be
   pushed to by an account with write access without a required check.
2. Release publishes without a protected environment or independent signing
   boundary (now expressed in the workflow; protection rules still owner-only).
3. Secret scanning / push protection status unconfirmed.

**Medium (fixed in this branch):**

4. Wildcard CORS (`allow_origins=["*"]`, one service also with
   `allow_credentials=True`) on privileged local services — a malicious web page
   in the user's browser could call the AI/CAD APIs.
5. Local services bound `0.0.0.0` by default — reachable from the LAN.
6. 14 workflows with mutable action tags, several without explicit permissions,
   and checkouts persisting the repository token.
7. `FetchContent` downloads without integrity hashes.
8. No automated detection for compromised dependency versions, credential-shaped
   strings, unregistered agent hooks, or expired security exceptions.
9. DXF import parsed unbounded, potentially executable content.

**Medium (open):**

10. 26 Python requirement entries not exactly pinned; reproducible lock/hash files
    not yet generated per platform.
11. SBOM generation not enabled in CI (inventory + hashes shipped instead).
12. Only the DXF route is wired to the input guard; STEP/mesh/project importers
    still rely on their own validation.
13. SZM_AI Electron/IPC configuration unverified (repository not available here).

**Low / informational:** 46 floating dependency ranges in `package.json` files
(lockfile pins the actual version), 6 allowlisted synthetic credential fixtures.

## 3. Supply-chain exposure assessment

Indicators: Shai-Hulud (CISA 2025-09-23), Shai-Hulud 2.0 (Microsoft), Mini
Shai-Hulud/TanStack (Snyk 2026-05-11), CHAINDROP (CSA AD-2026-009). Verification
date **2026-12-27**. Full intel and refresh procedure:
[DEPENDENCY_INTEL_2027.md](DEPENDENCY_INTEL_2027.md).

| Area | Classification |
| --- | --- |
| 7 active `package-lock.json` files | **No matching evidence in inspected material** |
| Compromised namespaces (`@tanstack/`, `@mistralai/`, …) | none present |
| git/codeload-resolved npm dependencies | none present |
| Persistence artefacts (`setup_bun.js`, `.claude/setup.mjs`, `router_runtime.js`, …) | none present |
| Campaign network indicators in automation | none present |
| Vendored `codes/` snapshots | historical versions present, **never installed or executed** (excluded by policy) |
| Local laptops, CI history before this audit, SZM_AI | **Insufficient evidence** — not inspected from this environment |

Absence of indicators is not proof of safety. The automated comparison now runs on
every pull request, on `main`, and weekly.

## 4. Protections implemented in this branch

See [SECURITY_ARCHITECTURE.md](SECURITY_ARCHITECTURE.md) for the control map.

- Gate + policy + expiring exception registers + synthetic-fixture allowlist.
- 93 defensive regression tests (workflow rules, npm/python/cmake provenance,
  dependency diff, agent hooks, secrets, supply-chain intel,
  archive/project/model inspection, release integrity, service boundaries, DXF
  guard).
- Workflow hardening across all existing workflows; new reusable security gate
  (PR scan, regression tests, dependency review, weekly pip-audit/npm audit/CodeQL).
- Release path: gate dependency, `release` environment, sealed manifest, publish
  verification.
- `URL_HASH` on native downloads; immutable tag archives.
- Loopback + origin allowlists for CAD/AI/bridge services; DXF boundary guard.
- Model/dataset registry (revision pinning, hash sealing, format/pickle rejection,
  `trust_remote_code=False`).
- Portable agent skill and agent/MCP hook enforcement.
- Documentation set incl. threat model, incident response, OS architecture.

## 5. Proposed administrative settings (owner-only, not applied)

Exactly as listed in [ADMIN_SETUP_CHECKLIST.md](ADMIN_SETUP_CHECKLIST.md):

1. Apply `security/branch-protection/main-ruleset.json` (or the classic variant)
   via `scripts/security/apply_repository_protection.sh --apply`.
2. Create/verify the `release` environment with required reviewers and
   main/`v*` deployment restriction.
3. Enable secret scanning and push protection; set the Actions policy to pinned
   SHAs and a restricted allowlist.
4. Confirm 2FA at organisation level and review GitHub App permissions.

Nothing in this branch changed repository protections, credentials, integrations,
organisation administration or existing resources.

## 6. Tests executed

| Command | Result |
| --- | --- |
| `python3 scripts/security/security_check.py scan --fail-on error` | pass (0 errors) |
| `python3 scripts/security/security_check.py shai-hulud` | pass (no matching evidence) |
| `python3 -m unittest discover -s tests/security -p 'test_*.py'` | 93 passed (local + CI) |
| `python3 -m unittest scripts.test_ci_coverage scripts.test_health_dashboard scripts.test_repository_governance_check` | 35 passed |
| YAML parse of all 15 workflows | pass |
| `py_compile` of all new/changed Python modules | pass |
| Staging release seal/verify + tamper rejection (in tests) | pass |

Tests **failed**: none.
Tests **not run** (environment limits): CMake configure, full C++ build, the
optional-solver suite, the AI service test suite (heavy dependencies), the
scheduled audit/CodeQL jobs (not yet executed in CI).

CI notes (all resolved):
- The first push produced a `startup_failure` in `full-build-release.yml` because a
  job called the reusable security-gate workflow with permissions the callee did
  not declare. The release gate is now an inline read-only job
  (`Security gate (release)`), verified green in the push run.
- `actions/dependency-review-action` failed on this repository. Rather than widen
  permissions for a PR comment, it was replaced by the first-party
  `scripts/security/dependency_diff.py` job, which is green on the PR.

## 7. Remaining risks

1. Owner settings above are unapplied, so enforcement depends on the gate job being
   required on `main`.
2. Python pins incomplete → builds are not fully reproducible yet.
3. No SBOM in CI; no production signing enrolment.
4. Input-guard wiring is partial (DXF only).
5. SZM_AI side unverified; its Electron baseline may need the same treatment.
6. Any compromise before this baseline (laptops, earlier CI) is unknown.
7. A determined attacker with owner credentials can still bypass every control;
   detection is the mitigation, not prevention.
8. Human review capacity is one person; CODEOWNERS cannot substitute for an
   independent reviewer on release/credential changes.

## 8. Unverified environments

- SZM_AI repository (Electron `main.cjs`/`preload.cjs`, model service, IPC).
- GitHub branch protection/ruleset state (API returned 403/empty for this token).
- Organisation administration (members, 2FA, App permissions).
- Developer laptops and pre-audit CI history.
- CMake/native build with the new `URL_HASH` values (no CMake in this sandbox; the
  hashes were computed from the exact upstream archive bytes).
- Windows/macOS packaging paths.

## 9. Required laptop checks (owner)

Run [LAPTOP_SECURITY_CHECKLIST.md](LAPTOP_SECURITY_CHECKLIST.md) on every machine
that holds repository credentials, then the Shai-Hulud host checks in
[INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md) §6 (persistence files, unexpected
runners/repos, credential-use anomalies), and rebuild any host that installed a
dependency during an unverified window.

## 10. Rollback procedure

No destructive operation was performed, so rollback is a revert.

```bash
# Full revert of this workstream (inspect the log first; CI-fix commits follow the
# feature commits and may also need reverting)
git log --oneline 87d74bd..HEAD
git checkout main
git revert --no-commit <docs commit> ee3862c05 2f33af980 3a1996bc9 69509b0bc \
    dfb43507a ccd812837 75514f5f1 e048c8c39
git commit -m "revert: security baseline (see docs/security/ACCEPTANCE_REPORT_2027.md)"

# Revert only the workflow hardening
git revert 75514f5f1

# Revert only the service boundary change (restores wildcard CORS)
git revert ccd812837
```

Notes:

- Reverting the `ci(security)` commit also reverts the CMake `URL_HASH` change and
  the release-workflow additions; nothing in the build environment is destroyed.
- Reverting the `feat(security)` commit removes the gate, so `security-gate.yml`
  must be reverted in the same change or CI will fail (by design).
- No branch protection was applied, so there is nothing to un-protect.
- Do not revert the service boundary or the action pinning without a replacement
  control; record the decision in `security/exceptions.json`.

## 11. Continuation instructions

1. Read [HANDOVER.md](HANDOVER.md) and the portable skill.
2. Apply the owner settings in [ADMIN_SETUP_CHECKLIST.md](ADMIN_SETUP_CHECKLIST.md).
3. Verify the first CI run of `Security gate`, then the weekly scheduled run.
4. Pin the Python requirement sets per platform and add hashed locks.
5. Add a pinned SBOM generator and make release fail without it.
6. Wire the input guard into the remaining importers.
7. Inspect SZM_AI and record its Electron/IPC baseline.
8. Refresh supply-chain intel monthly and update
   `security/security-policy.json` → `shai_hulud` with a new `verified_on`.

## 12. Readiness classification

| Classification | Applies? | Why |
| --- | --- | --- |
| **DEFENSIVE BASELINE IMPLEMENTED** | yes | gate, tests, workflow hardening, service boundaries, release integrity staging, docs |
| **AWAITING OWNER CONFIGURATION** | yes | branch protection/ruleset, release environment, secret scanning/push protection, Actions policy |
| **AWAITING INCIDENT INVESTIGATION** | yes | laptops, pre-audit CI history, SZM_AI: no evidence either way |
| **AWAITING INDEPENDENT REVIEW** | yes | this change set, and the CMake hash change that could not be configured here |
| **READY FOR CONTROLLED DEVELOPMENT** | yes, conditional | once the security gate is a required check on `main` |
| **READY FOR RELEASE SECURITY REVIEW** | no | SBOM, production signing enrolment and owner settings outstanding |

This report documents measurable risk reduction and named residual risk. It does
not claim the system is secure or that compromise is impossible.
