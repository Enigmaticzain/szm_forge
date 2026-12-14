# Reproducible release and rollback guidance

This is a release-owner procedure, not permission to promote the current branch. SZM Forge remains an engineering prototype; a successful pipeline is not production or safety certification. No stable release is authorized by this guide.

## Candidate verification

1. The release owner names the exact candidate commit SHA, source branch, target, supported platform, and intended version. Fetch and inspect ancestry and the combined diff. Do not promote a stale job, draft PR, `mergeable_state=clean`, or unreviewed `merge_ref` combination.
2. Review the exact current [full build workflow](../../.github/workflows/full-build-release.yml), its dependencies, pinned external revisions, security findings, and the exact workflow ref. For a normal candidate run, `run_tests` and `build_appimage` must remain enabled. Skipped tests or smoke checks are blockers unless the release owner explicitly narrows the artifact scope and documents that limitation.
3. Run or dispatch the full build on that SHA. Record the Actions run URL and artifact ID, workflow inputs, result, and exact built ref. Required evidence includes frontend build and tests, Python/CAD checks, native build and CTest, desktop smoke, package creation, and AppImage smoke when included. A manual test-skipping build can produce an artifact, but it is not a full release validation.
4. Independently review the candidate, release notes, licensing/provenance, artifact contents, and secret-scan results. Never publish raw logs, credentials, local configuration, user data, unverified engineering claims, or test-only assets. Record artifacts' hash, size, and retention location using the approved release process.
5. The authorized release owner alone approves promotion, creates the approved version tag, and verifies that the `publish-release` job succeeds. The workflow publishes only after a `v*` tag push and gives `contents: write` only to that release job. The build job uses read-only contents permission. A repository administrator must configure the `release` environment with required reviewers and allowed tag rules; naming an environment in YAML does not itself enforce approvals. Do not create or move a tag as a convenience, and never force-push a tag.

The optional workflow input `merge_ref` creates a temporary merge in the CI checkout only; it does not update a remote branch and is not a substitute for reviewing a PR's target ancestry. Use it only when the release owner requests an explicitly documented combined-tree test.

## Rollback and recovery

- Preserve the published tag, release, build artifacts, and source commits as immutable evidence. Do not rewrite history, delete a suspect tag, or force-push a rollback.
- If a release is defective, the release owner records affected versions, platform, exact commits/artifacts, observed impact, and mitigation. Disable or mark the affected release according to repository policy without deleting its evidence. Notify users through the approved release channel.
- For source rollback, create a dedicated reviewed revert/fix PR against the current approved integration base. Prefer a scoped revert commit or forward fix; account for dependent PRs and persisted project schemas. Run the same relevant tests and packaged launch checks on the new candidate. Do not reset shared branches or automatically revert user project data.
- For a user's local installation, use a previously verified artifact for that platform and version, retain project backups, and verify open/save/reopen behavior after downgrade. Do not promise schema reversibility unless migration tests prove it. Device/solver state and user data require a separately documented recovery procedure.
- Record the incident, rollback decision, artifact hashes, tests, limitations, and next owner in the issue/PR and release notes. Re-run the full candidate gates before issuing a replacement stable tag.

## Authorization and current blockers

Branch-protection settings, required-review enforcement, and the `release` environment's reviewer/tag rules must be verified by a repository administrator; the audited API returned `main.protected=false` and did not expose detailed rules. `.github/CODEOWNERS` is a review signal, not enforcement without an administrator-configured ruleset. No stable-release, merge, branch deletion, or destructive cleanup authority is inferred from the repository state.
