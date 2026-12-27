# Administrative setup checklist (owner-only)

Everything here requires repository/owner authority. This workstream **did not**
change organisation administration, protections, integrations or credentials.

Legend: **[implemented]** in this branch · **[proposed]** prepared and validated
as JSON/scripts, needs the owner to apply.

## 1. Branch and tag protection — [proposed]

Files: `security/branch-protection/main-ruleset.json` (preferred) and
`main-branch-protection.json` (classic).

```bash
# dry run: validates JSON, prints current state, changes nothing
scripts/security/apply_repository_protection.sh

# apply (owner, after reading the dry-run output)
scripts/security/apply_repository_protection.sh --apply
```

Then confirm:

- [ ] `main` requires a pull request and the checks `Repository security policy`
      and `Security regression tests`.
- [ ] Force pushes and branch deletion are blocked.
- [ ] Conversation resolution is required.
- [ ] `v*` tags are protected.
- [ ] A break-glass path exists (admin bypass) and is documented here.

Rollback: `gh api --method DELETE repos/{owner}/{repo}/rulesets/{id}`
(or `--method DELETE .../branches/main/protection`), then re-apply the previous
settings captured from the dry run.

## 2. Release environment — [proposed]

- [ ] Create environment `release`.
- [ ] Add required reviewers (the owner, plus an independent reviewer when one is
      available).
- [ ] Restrict deployment branches/tags to `main` and `v*`.
- [ ] Do not add a bypass for the build job.

Rollback: delete the environment; the workflow then runs unprotected (and the
gate will flag it).

## 3. Secret scanning and push protection — [proposed: enable in settings]

- [ ] Enable secret scanning (public repository: push protection is the important
      part).
- [ ] Enable push protection so a credential cannot be pushed at all.
- [ ] Enable Dependabot alerts and security updates for Actions, npm and pip
      (already configured in `.github/dependabot.yml`).
- [ ] Review the first week of alerts; tune allowlists only through
      `security/secret-allowlist.json`.

## 4. Actions policy — [proposed]

- [ ] Set "Allow select actions" with `actions/*`, `github/*`,
      `softprops/action-gh-release` only, or require full-SHA pinning repository
      wide ("Require actions to be pinned to a full-length commit SHA").
- [ ] Disallow self-hosted runners for this repository (the gate already treats
      them as an error).

## 5. Required reviewers that can actually be provided

Rule of thumb for a solo-founder organisation:

- ordinary PRs: gate + owner self-review is acceptable;
- security-sensitive paths (`security/`, `.github/workflows/`,
  `scripts/security/`, `SECURITY.md`, `.agents/`, `.claude/`, `CMakeLists.txt`,
  `.gitmodules`): owner review **and**, when available, an independent reviewer;
- release/credential changes: independent reviewer mandatory before production
  signing is enrolled.

Never configure a rule that no one can satisfy — that deadlocks the repository.

## 6. Authentication policy — [proposed]

- [ ] Require 2FA for all collaborators (organisation level).
- [ ] Review GitHub App installations and their permissions; least privilege.
- [ ] Review organisation members and remove dormant accounts (owner action).
- [ ] Prefer fine-grained PATs with expiry ≤ 30 days for agents.

## 7. Record the result

After applying, update `docs/security/SECURITY_DASHBOARD.md` with the date and
which items are live. Anything not applied stays marked **[proposed]** — we do not
claim protections we did not apply.
