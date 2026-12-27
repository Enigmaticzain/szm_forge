# Branch protection and ruleset proposals

These files are **proposals validated as JSON**, not applied settings. Applying
repository protection requires the repository owner (the automation token used by
agent sessions cannot and must not modify protections).

| File | Purpose |
| --- | --- |
| `main-branch-protection.json` | Classic branch protection with the security-gate checks required. |
| `main-ruleset.json` | Preferred modern ruleset: blocks deletion/force-push, requires a PR, requires the security checks, requires conversation resolution, and protects `v*` tags. |

Why the settings look like this:

- `required_approving_review_count: 0` — a solo founder cannot self-approve, and a
  non-zero requirement would deadlock the repository. Review is enforced where it
  can actually be provided: CODEOWNERS on security-sensitive paths plus an
  independent reviewer for release and credential changes (see
  `docs/security/ADMIN_SETUP_CHECKLIST.md`).
- `enforce_admins: false` / a repository-admin bypass actor — keeps break-glass
  recovery possible. Every bypass is expected to be recorded in
  `security/exceptions.json`.
- `strict_required_status_checks_policy: true` — the security job must run on the
  latest base, so a green check cannot be reused after new commits.
- Tag protection on `v*` — release tags are what the release workflow trusts.

Owner procedure, validation and rollback steps live in
`docs/security/ADMIN_SETUP_CHECKLIST.md`.
