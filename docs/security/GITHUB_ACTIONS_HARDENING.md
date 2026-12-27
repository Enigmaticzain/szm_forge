# GitHub Actions hardening

All workflows under `.github/workflows/` are reviewed by the security gate on
every pull request (rules WF001–WF016).

## Implemented controls

1. **Least privilege.** Every workflow either declares a top-level `permissions`
   block or receives a gate warning. `write-all` and top-level
   `contents/packages/id-token/actions` writes are errors (WF006). Write scopes are
   granted per job (`publish-release` in `full-build-release.yml`).
2. **Full-SHA pinning with a maintenance reference.** Every `uses:` is pinned to a
   40-character commit SHA with the human-readable version in a trailing comment,
   and the SHA must match `security/security-policy.json` → `approved_actions`
   (WF002/WF003/WF004). An unregistered action fails the gate, so a new action
   cannot slip in without a policy change.
3. **No credentials in the checkout.** `actions/checkout` steps set
   `persist-credentials: false` unless a job genuinely needs to push (none do).
4. **No untrusted code with privileges.** `pull_request_target` combined with a
   checkout of the PR head while secrets are present is an error (WF001).
   Self-hosted runners are an error (WF008) — untrusted builds never run on them.
5. **No shell injection.** Secrets interpolated into `run:` are errors (WF009);
   untrusted expressions (`github.event.*`, `head_ref`) in `run:` are warnings
   (WF010). Use `env:` and quote `"$VAR"` instead.
6. **Release separation.** `publish-release` runs in the protected `release`
   environment, needs the read-only `Security gate (release)` job (the same policy
   scan and regression tests, run inline so the push-triggered workflow needs no
   reusable-workflow permissions), downloads the sealed manifest and verifies
   artefacts before publishing (WF015 flags a publishing job without an
   environment).
7. **Cache discipline.** Jobs that use secrets alongside a dependency cache are
   flagged (WF016) so cache keys are scoped per trust boundary; a pull-request job
   must never restore a cache written by a release job.

## Dependency changes in pull requests

`Dependency diff (pull requests)` runs `scripts/security/dependency_diff.py`
against the PR base. It reports newly added packages that resolve outside the
trusted registry, run unreviewed install scripts, come from a namespace under
active supply-chain watch, drop integrity metadata, or add an untrusted Python
index/URL. It runs offline against git objects with a read-only token, so a pull
request cannot influence the inspection and no third-party action is needed.

## Updating a pinned action

```bash
# 1. Resolve the release tag to its commit SHA yourself
gh api repos/actions/checkout/git/ref/tags/v4 --jq '.object.sha'
# 2. Update both the workflow line and the policy registry entry in one commit
# 3. Run the gate: drift between the two is an error (WF004)
python3 scripts/security/security_check.py scan
```

Record *why* the upgrade was needed (CVE, deprecation, feature) in the PR body.
Never pin to a tag or branch, even temporarily.

## Rules for pull requests from forks or untrusted contributors

- The security gate runs read-only; it never needs a secret.
- Do not add a `secrets:` reference to a `pull_request` workflow.
- Do not use `workflow_run` to hand fork-controlled artefacts to a privileged
  workflow without an explicit integrity check (the repo's `verify-delivery.yml`
  reads only `contents/checks/statuses`).
- Prefer `pull_request` with explicit `permissions` over any privileged trigger.

## Artifact and cache safety

- Uploaded artefacts are trusted only after the sealed manifest is verified
  (`scripts/security/release_integrity.py verify`).
- Artefact names must be unique per job; `full-build-release.yml` verifies the
  exact artefact id + digest before installing it.
- Dependency caches are keyed by lockfile hash; never by branch name alone.

## Guardrails that remain owner-only

- Setting required checks, environment protection rules and rulesets.
- Approving release-environment deployments.
- Approving a new third-party action organisation (requires a policy review and a
  registry entry in the same PR).
