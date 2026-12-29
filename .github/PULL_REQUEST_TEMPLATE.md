<!-- Before submitting, check live PRs, branches, claims and prior returns by ID and scope.
If this task already has a PR, update that PR instead of submitting this form. -->
## Continuity

- Start the title with `[ID]` or `[ops-name]`. Link the [committed return](https://github.com/Enigmaticzain/szm_forge/blob/main/docs/reports/README.md) at `docs/reports/ID/return.json` on this branch.
- Last tested SHA, branch and exact resume command:
- Working, blocked or ready for independent review:
- Open issues, overlap proposals and next owner:

## Finish on main

- [ ] I checked the [live branch and PR checklist](https://github.com/Enigmaticzain/szm_forge/blob/main/docs/development/REPOSITORY_GOVERNANCE.md#branch-and-pr-checklist) and linked any overlapping work.
- [ ] Match each requirement to its check, including an invalid case and regression evidence. Fix failures and retest here.
- [ ] Name the independent reviewer and link the exact replayed head, results and resolved findings.
- [ ] Follow the [delivery procedure](https://github.com/Enigmaticzain/szm_forge/blob/main/docs/reports/README.md#finish-on-main). Keep this PR with its owner through main verification.

After verification, the authorized integrator records the branch tip, merge or successor, and cleanup result here. For retained work, give the reason, next owner and resume condition.

## Task and scope

- Dotted assignment ID / issue:
- Owner:
- Exact base SHA:
- Target branch (maintainer-approved):
- Related or dependent PRs (`Depends on #NN`):
- Expected write paths / ownership coordination:
- Acceptance criteria:
- Approved product SHA and skill/reuse evidence:

## Implementation and evidence

- User-visible or engineering workflow changed:
- Relevant architecture, data, dependency, and license impact:
- Known limitations / unsupported cases:

| Command or CI run | Result | Evidence / limitation |
|---|---|---|
|  |  |  |

## Review checklist

- [ ] This is a scoped **draft** PR; the task, base/head SHA, target, dependencies, and next owner are explicit.
- [ ] I inspected the exact diff and staged only intended paths; no unrelated/generated outputs, secrets, or private data are included.
- [ ] The repository guard and declared scope check passed; any approved exception is explained in a separate maintainer-reviewed change.
- [ ] Tests are reported as passed, failed, skipped, blocked, or not run; no result is inferred from a green mergeability state.
- [ ] Documentation, compatibility, migration/rollback, and security implications are recorded where relevant.
- [ ] No force-push, branch deletion, direct `main` change, or stable release was performed.

A draft PR or passing check is not approval to merge or release. Use delegated integration for reviewed numbered work. Release decisions stay with the release owner.
