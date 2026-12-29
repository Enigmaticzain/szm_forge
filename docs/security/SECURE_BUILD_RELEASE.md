# Secure build and release

Goal: a delivered artefact can be traced to a reviewed commit, a reviewed
dependency set, a clean build and an unmodified artefact — and a modification is
detected before publication.

## Chain

| Step | Control | Where |
| --- | --- | --- |
| 1. Source | reviewed commit, security gate green, security-sensitive paths owner-reviewed | `.github/workflows/security-gate.yml`, `.github/CODEOWNERS` |
| 2. Dependencies | committed lockfiles, pinned actions, `URL_HASH` for native deps | `security/security-policy.json` |
| 3. Build | GitHub-hosted clean runner, read-only token, no secrets in the build job | `full-build-release.yml` `build-full-app` |
| 4. Artefact integrity | `release_integrity.py seal` → manifest + inventory with hashes | build job |
| 5. SBOM | not yet generated in CI; CycloneDX status is recorded in the sealed output and required for a production release | `release_integrity.py` |
| 6. Signing | staging: disposable key. Production: protected environment + owner-held or keyless authority | `release` environment |
| 7. Publication | `publish-release` needs the read-only release gate job, re-verifies artefacts, publishes manifest + inventory alongside binaries | `full-build-release.yml` |
| 8. Verification | `release_integrity.py verify` by any consumer, plus install/rollback smoke test | `scripts/smoke_downloaded_release.sh` |
| 9. Update safety | users verify the published hashes/signature before installing | release notes + [BACKUP_AND_RECOVERY.md](BACKUP_AND_RECOVERY.md) |

## Staging demonstration (disposable credentials only)

```bash
# 1. Build or collect artefacts
mkdir -p /tmp/demo/dist && printf 'binary' > /tmp/demo/dist/szm-forge.bin

# 2. Create a disposable key pair (never reuse, never commit)
python3 scripts/security/release_integrity.py keygen /tmp/demo/keys

# 3. Seal: manifest + inventory + detached signature
python3 scripts/security/release_integrity.py seal /tmp/demo/dist /tmp/demo/sealed \
  --private-key /tmp/demo/keys/release-signing.key \
  --build-id "$(git rev-parse --short HEAD)" --commit "$(git rev-parse HEAD)"

# 4. Verify the honest artefact
python3 scripts/security/release_integrity.py verify /tmp/demo/dist /tmp/demo/sealed \
  --public-key /tmp/demo/keys/release-signing.pub

# 5. Prove tampering is rejected
printf 'implant' >> /tmp/demo/dist/szm-forge.bin
python3 scripts/security/release_integrity.py verify /tmp/demo/dist /tmp/demo/sealed \
  --public-key /tmp/demo/keys/release-signing.pub || echo "REJECTED as expected"
```

This exact flow is automated in `tests/security/test_acquisition_and_release.py`
(honest release accepted, modified artefact rejected, replaced manifest breaks the
signature, extra file rejected).

## Production enrolment (owner-only, not performed here)

1. Create the `release` environment and add: required reviewers, deployment branch
   restriction to `main`/`v*` tags, and no bypass for the build job.
2. Choose the signing authority:
   - keyless/OIDC (Sigstore `cosign sign-blob` with `id-token: write`), or
   - a hardware-backed key held by the owner, injected only into the release job.
3. Publish the public key or certificate with the release.
4. Add the SBOM step (`syft`/`cyclonedx-py` pinned by SHA/version) and fail the
   release when SBOM generation fails.
5. Record the release process in `docs/security/SECURITY_DASHBOARD.md`.

## Release checklist

- [ ] Commit and tag reviewed; tag matches the commit that passed the gate.
- [ ] Security gate green on that commit; no expired exceptions.
- [ ] `release_integrity.py seal` + `verify` passed.
- [ ] SBOM generated (or release explicitly marked as not having one).
- [ ] Signature verified with the published public key.
- [ ] Install + rollback smoke test passed on a clean machine.
- [ ] Rollback instructions included in the release notes.

## Rollback

An artefact is never re-signed after modification; a bad release is withdrawn and
a new build is produced from the corrected commit. See
[BACKUP_AND_RECOVERY.md](BACKUP_AND_RECOVERY.md) for the user-facing procedure and
`docs/security/ACCEPTANCE_REPORT_2027.md` for the rollback of *this* change set.
