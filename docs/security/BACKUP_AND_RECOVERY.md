# Backup and recovery

## What must be recoverable

| Asset | Backup | Verified by |
| --- | --- | --- |
| Repository history | GitHub + a local mirror clone (`git clone --mirror`) on a separate disk | `git fsck` on the mirror |
| Active work branches | pushed to `origin` (never only local) | `git status -sb` |
| User projects | user-managed export from the app; documented below | opening an exported project on a clean install |
| Local configuration (`.env.local`, agent configs) | password manager / encrypted volume | restore drill |
| Release artefacts | published release + sealed manifest (`artifact-manifest.json`) | `release_integrity.py verify` |
| Signing material | offline, owner-controlled | documented enrolment |

## Repository recovery

```bash
# Mirror (run weekly or before risky work)
git clone --mirror git@github.com:Enigmaticzain/szm_forge.git /backup/szm_forge.git
git -C /backup/szm_forge.git fsck --full

# Restore a branch that was damaged or deleted
git -C /backup/szm_forge.git push origin refs/heads/<branch>:refs/heads/<branch>
```

A compromised repository is restored from a **known-good commit**, not from a
working copy: verify the commit's gate status, then create a new branch from it and
re-apply only reviewed changes.

## Application / project recovery

- Project writes are atomic; an interrupted import or export must not damage the
  previous file. Keep automatic per-project snapshots (timestamped copies) under
  the user data directory.
- Exported project bundles must be re-openable after clearing the app cache.
- Offline operation: the app must start and open local projects without network
  access, so a compromised network path cannot block recovery.

## Failed update recovery

1. Keep the previous version's artefacts until the new version has passed the
   install smoke test.
2. If a new version fails to start: reinstall the previous sealed artefact (verify
   its manifest first), then report the failure with logs.
3. Never "fix" a failed update by disabling signature verification.

## Restore drill (quarterly)

- [ ] Restore the mirror to a scratch directory and run the test suite there.
- [ ] Open a project exported six months ago.
- [ ] Verify a published release against its manifest.
- [ ] Confirm the recovery steps above still match reality; update this document
      when they do not.
